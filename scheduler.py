"""
世界杯2026预测系统 — 统一调度引擎
基于 threading.Timer 实现轻量级定时调度，不依赖外部库（如 APScheduler）。
启动时自动开始调度循环，抓取失败静默降级，不影响 Flask 响应。
"""
import threading
import time
from datetime import datetime

# 调度间隔配置（秒）
DEFAULT_INTERVALS = {
    "odds": 30 * 60,      # 赔率刷新：30分钟
    "news": 15 * 60,      # 新闻刷新：15分钟
    "scores": 2 * 60,     # 实时比分：2分钟（比赛日）
    "scores_off": 30 * 60,  # 非比赛日：30分钟
    "archive": 10 * 60,   # 结果归档：10分钟
}

# 当前间隔配置（运行时可变）
_intervals = dict(DEFAULT_INTERVALS)

# 各模块最后刷新时间
_last_refresh = {
    "odds": None,
    "news": None,
    "scores": None,
    "archive": None,
}

# 刷新状态
_refresh_status = {
    "odds": {"status": "pending", "message": "", "last_success": None},
    "news": {"status": "pending", "message": "", "last_success": None},
    "scores": {"status": "pending", "message": "", "last_success": None},
    "archive": {"status": "pending", "message": "", "last_success": None},
}

# 调度器状态
_scheduler_running = False
_scheduler_thread = None
_timer_handles = {}  # {name: threading.Timer}


def _now():
    return datetime.now().isoformat()


def _safe_run(name, func, *args, **kwargs):
    """安全执行一个任务，失败时静默降级"""
    try:
        result = func(*args, **kwargs)
        _last_refresh[name] = _now()
        _refresh_status[name] = {
            "status": "ok",
            "message": "",
            "last_success": _now(),
            "result": str(result)[:200] if result else "",
        }
        return result
    except Exception as e:
        _last_refresh[name] = _now()
        _refresh_status[name] = {
            "status": "error",
            "message": str(e),
            "last_success": _refresh_status[name].get("last_success"),
        }
        return None


def _schedule_next(name, func, interval):
    """安排下一次执行"""
    if not _scheduler_running:
        return

    def _run():
        _safe_run(name, func)
        # 递归调度下一次
        _schedule_next(name, func, _intervals.get(name, 60))

    # 取消旧定时器
    if name in _timer_handles and _timer_handles[name] is not None:
        try:
            _timer_handles[name].cancel()
        except Exception:
            pass

    timer = threading.Timer(interval, _run)
    timer.daemon = True
    timer.start()
    _timer_handles[name] = timer


def _odds_task():
    """赔率刷新任务"""
    try:
        from odds_fetcher import update_odds_data, record_odds_snapshot
        _safe_run("odds", update_odds_data)
        _safe_run("odds_snapshot", record_odds_snapshot)
    except Exception:
        pass


def _news_task():
    """新闻刷新任务"""
    try:
        from news_feed import fetch_live_news, merge_news
        result = _safe_run("news", fetch_live_news)
        if result and result.get("status") == "ok":
            _safe_run("news_merge", merge_news, result.get("news", []))
    except Exception:
        pass


def _scores_task():
    """实时比分任务"""
    try:
        from live_score import fetch_live_scores
        _safe_run("scores", fetch_live_scores)
    except Exception:
        pass


def _archive_task():
    """比赛结果归档任务"""
    try:
        from live_score import update_match_results
        _safe_run("archive", update_match_results)
    except Exception:
        pass


def _is_matchday():
    """判断今天是否为比赛日"""
    # 2026 世界杯：6月12日 ~ 7月19日
    today = datetime.now()
    wc_start = datetime(2026, 6, 12)
    wc_end = datetime(2026, 7, 20)
    return wc_start <= today <= wc_end


def start_scheduler():
    """启动调度器（非阻塞）"""
    global _scheduler_running, _scheduler_thread

    if _scheduler_running:
        return {"status": "already_running"}

    _scheduler_running = True

    def _run_loop():
        # 初始延迟：让 Flask 先启动
        time.sleep(5)

        # 设置比分刷新间隔（比赛日2分钟，非比赛日30分钟）
        if _is_matchday():
            _intervals["scores"] = DEFAULT_INTERVALS["scores"]
        else:
            _intervals["scores"] = DEFAULT_INTERVALS["scores_off"]

        # 启动各项定时任务
        _schedule_next("odds", _odds_task, _intervals["odds"])
        _schedule_next("news", _news_task, _intervals["news"])
        _schedule_next("scores", _scores_task, _intervals["scores"])
        _schedule_next("archive", _archive_task, _intervals["archive"])

    _scheduler_thread = threading.Thread(target=_run_loop, daemon=True, name="wc-scheduler")
    _scheduler_thread.start()

    return {"status": "started", "intervals": _intervals, "matchday": _is_matchday()}


def stop_scheduler():
    """停止调度器"""
    global _scheduler_running
    _scheduler_running = False

    for name, timer in _timer_handles.items():
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass
    _timer_handles.clear()

    return {"status": "stopped"}


def get_scheduler_status():
    """获取调度器运行状态"""
    return {
        "running": _scheduler_running,
        "matchday": _is_matchday(),
        "intervals": dict(_intervals),
        "last_refresh": dict(_last_refresh),
        "status": dict(_refresh_status),
        "current_time": _now(),
    }


def get_data_status():
    """获取各数据源最后刷新时间和状态（供 /api/data_status 使用）"""
    return {
        "current_time": _now(),
        "matchday": _is_matchday(),
        "sources": {
            "odds": {
                "last_refresh": _last_refresh.get("odds"),
                "status": _refresh_status.get("odds", {}).get("status", "unknown"),
                "last_success": _refresh_status.get("odds", {}).get("last_success"),
            },
            "news": {
                "last_refresh": _last_refresh.get("news"),
                "status": _refresh_status.get("news", {}).get("status", "unknown"),
                "last_success": _refresh_status.get("news", {}).get("last_success"),
            },
            "scores": {
                "last_refresh": _last_refresh.get("scores"),
                "status": _refresh_status.get("scores", {}).get("status", "unknown"),
                "last_success": _refresh_status.get("scores", {}).get("last_success"),
            },
            "archive": {
                "last_refresh": _last_refresh.get("archive"),
                "status": _refresh_status.get("archive", {}).get("status", "unknown"),
                "last_success": _refresh_status.get("archive", {}).get("last_success"),
            },
        },
    }


if __name__ == "__main__":
    print("=== 调度器测试 ===")
    status = start_scheduler()
    print(f"  启动状态: {status}")
    print(f"  比赛日: {_is_matchday()}")

    time.sleep(2)
    ds = get_data_status()
    print(f"\n  数据状态: {ds['current_time']}")
    for name, info in ds["sources"].items():
        print(f"    {name}: {info['status']} (last: {info.get('last_refresh', 'N/A')})")

    stop_scheduler()
    print("\n  调度器已停止")
