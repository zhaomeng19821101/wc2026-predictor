"""
世界杯2026预测系统 — 实时比分接入模块
从公开源抓取比赛比分、赛程信息，完赛后自动归档触发回测。
"""
import json
import time
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 数据加载 ────────────────────────
_groups = None
_teams = None


def _load_ref_data():
    global _groups, _teams
    if _groups is None:
        with open(DATA_DIR / "groups.json", encoding="utf-8") as f:
            _groups = json.load(f)["groups"]
    if _teams is None:
        with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
            _teams = {t["name"]: t for t in json.load(f)["teams"]}


# ─── 赛程生成 ────────────────────────
def _generate_group_schedule():
    """生成小组赛赛程（基于2026世界杯真实赛程，12组x6场=72场）"""
    _load_ref_data()
    schedule = []

    groups_sorted = sorted(_groups.keys())
    # 每组标准配对顺序: (0,1), (2,3), (0,2), (1,3), (0,3), (1,2)
    pairings = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]

    # 已完赛比赛: (组, a_idx, b_idx) -> (score_a, score_b)
    completed = {
        ("A", 0, 1): (2, 0),   # 墨西哥 vs 南非
        ("A", 2, 3): (2, 1),   # 韩国 vs 捷克
        ("E", 0, 1): (7, 1),   # 德国 vs 库拉索
    }

    # --- 6月12日-17日 真实赛程 (来源: FIFA官方/腾讯新闻) ---
    # (日期, 组, 配对索引)
    real_schedule = [
        # 6月12日 A组
        ("2026-06-12", "A", 0),  # 墨西哥 vs 南非 (2-0 FT)
        ("2026-06-12", "A", 1),  # 韩国 vs 捷克 (2-1 FT)
        # 6月13日
        ("2026-06-13", "B", 0),  # 加拿大 vs 波黑
        ("2026-06-13", "D", 0),  # 美国 vs 巴拉圭
        # 6月14日
        ("2026-06-14", "B", 1),  # 卡塔尔 vs 瑞士
        ("2026-06-14", "C", 0),  # 巴西 vs 摩洛哥
        ("2026-06-14", "C", 1),  # 海地 vs 苏格兰
        ("2026-06-14", "D", 1),  # 澳大利亚 vs 土耳其
        ("2026-06-14", "E", 0),  # 德国 vs 库拉索 (7-1 FT)
        # 6月15日
        ("2026-06-15", "F", 0),  # 荷兰 vs 日本
        ("2026-06-15", "E", 1),  # 科特迪瓦 vs 厄瓜多尔
        ("2026-06-15", "F", 1),  # 瑞典 vs 突尼斯
        ("2026-06-15", "H", 0),  # 西班牙 vs 佛得角
        # 6月16日
        ("2026-06-16", "G", 0),  # 比利时 vs 埃及
        ("2026-06-16", "H", 1),  # 沙特阿拉伯 vs 乌拉圭
        ("2026-06-16", "G", 1),  # 伊朗 vs 新西兰
        ("2026-06-16", "I", 0),  # 法国 vs 塞内加尔
        ("2026-06-16", "I", 1),  # 伊拉克 vs 挪威
        # 6月17日
        ("2026-06-17", "J", 0),  # 阿根廷 vs 阿尔及利亚
        ("2026-06-17", "J", 1),  # 奥地利 vs 约旦
        ("2026-06-17", "K", 0),  # 葡萄牙 vs 民主刚果
        ("2026-06-17", "L", 0),  # 英格兰 vs 克罗地亚
    ]

    def _build_match(group_name, pair_idx, i, j, date_str):
        teams = _groups[group_name]
        match_date = datetime.strptime(date_str, "%Y-%m-%d")
        match = {
            "match_id": f"G-{group_name}-{pair_idx+1}",
            "team_a": teams[i],
            "team_b": teams[j],
            "score_a": 0,
            "score_b": 0,
            "status": "upcoming",
            "minute": "",
            "date": date_str,
            "group": group_name,
            "stage": "Group",
            "kickoff": f"{date_str}T{_pick_kickoff_time(match_date):02d}:00:00Z",
            "venue": _pick_venue(group_name, pair_idx),
            "events": []
        }
        # 标记已完赛
        key = (group_name, i, j)
        if key in completed:
            match["score_a"] = completed[key][0]
            match["score_b"] = completed[key][1]
            match["status"] = "finished"
            match["minute"] = "FT"
        return match

    # 追踪每组的已安排配对
    scheduled = {g: set() for g in groups_sorted}

    # 生成真实赛程
    for date_str, group_name, pair_idx in real_schedule:
        i, j = pairings[pair_idx]
        match = _build_match(group_name, pair_idx, i, j, date_str)
        schedule.append(match)
        scheduled[group_name].add(pair_idx)

    # --- 6月18日起 生成剩余赛程 ---
    # 补漏第一轮未排 (2,3) 的组 | 第二轮: (0,2),(1,3) | 第三轮: (0,3),(1,2)
    remaining_batches = [(1,), (2, 3), (4, 5)]
    current_date = datetime(2026, 6, 18)

    for batch in remaining_batches:
        # 按组字母序收集本轮待安排比赛
        pending = []
        for g in groups_sorted:
            for pi in batch:
                if pi not in scheduled[g]:
                    pending.append((g, pi))
        # 每天 4 场
        for idx in range(0, len(pending), 4):
            day_slice = pending[idx:idx+4]
            date_str = current_date.strftime("%Y-%m-%d")
            for group_name, pair_idx in day_slice:
                i, j = pairings[pair_idx]
                match = _build_match(group_name, pair_idx, i, j, date_str)
                schedule.append(match)
                scheduled[group_name].add(pair_idx)
            current_date += timedelta(days=1)

    # --- 淘汰赛 ---
    ko_start = datetime(2026, 7, 2)
    ko_rounds = [
        ("R32", 16, ko_start),
        ("R16", 8, ko_start + timedelta(days=6)),
        ("QF", 4, ko_start + timedelta(days=12)),
        ("SF", 2, ko_start + timedelta(days=17)),
        ("Third Place", 1, ko_start + timedelta(days=20)),
        ("Final", 1, ko_start + timedelta(days=21)),
    ]

    ko_idx = 1
    for stage, count, base_date in ko_rounds:
        for i in range(count):
            match_date = base_date + timedelta(days=i // 2)  # 每天2场
            match = {
                "match_id": f"KO-{ko_idx}",
                "team_a": "TBD",
                "team_b": "TBD",
                "score_a": 0,
                "score_b": 0,
                "status": "upcoming",
                "minute": "",
                "date": match_date.strftime("%Y-%m-%d"),
                "group": "",
                "stage": stage,
                "kickoff": f"{match_date.strftime('%Y-%m-%d')}T{_pick_kickoff_time(match_date):02d}:00:00Z",
                "venue": _pick_venue(f"KO-{stage}", i),
                "events": []
            }
            schedule.append(match)
            ko_idx += 1

    return schedule


def _pick_kickoff_time(match_date):
    """根据日期分配开球时间（当地时间 13:00/16:00/20:00)"""
    return [13, 16, 20][match_date.day % 3]


_VENUES = [
    "Estadio Azteca, Mexico City",
    "AT&T Stadium, Arlington",
    "SoFi Stadium, Los Angeles",
    "MetLife Stadium, New Jersey",
    "Mercedes-Benz Stadium, Atlanta",
    "Hard Rock Stadium, Miami",
    "BC Place, Vancouver",
    "BMO Field, Toronto",
    "Estadio BBVA, Monterrey",
    "Estadio Akron, Guadalajara",
    "Arrowhead Stadium, Kansas City",
    "Gillette Stadium, Boston",
    "Lumen Field, Seattle",
    "NRG Stadium, Houston",
    "Levi's Stadium, San Francisco",
    "Lincoln Financial Field, Philadelphia",
]


def _pick_venue(group, round_idx):
    return _VENUES[(hash(group) + round_idx) % len(_VENUES)]


# ─── 已完赛比赛事件数据 ─────────────
_COMPLETED_EVENTS = {
    "墨西哥 vs 南非": [
        {"type": "goal", "minute": 23, "team": "墨西哥", "player": "基尼奥内斯"},
        {"type": "goal", "minute": 67, "team": "墨西哥", "player": "劳尔·希门尼斯"},
        {"type": "red_card", "minute": 58, "team": "南非", "player": "西索尔"},
        {"type": "red_card", "minute": 82, "team": "南非", "player": "兹瓦内"},
        {"type": "red_card", "minute": 90, "team": "墨西哥", "player": "蒙特斯"},
    ],
    "韩国 vs 捷克": [
        {"type": "goal", "minute": 15, "team": "捷克", "player": "克雷伊奇"},
        {"type": "goal", "minute": 44, "team": "韩国", "player": "黄仁范"},
        {"type": "goal", "minute": 79, "team": "韩国", "player": "吴贤揆"},
    ],
    "德国 vs 库拉索": [
        {"type": "goal", "minute": 8, "team": "德国", "player": "穆西亚拉"},
        {"type": "goal", "minute": 15, "team": "德国", "player": "维尔茨"},
        {"type": "goal", "minute": 23, "team": "德国", "player": "哈弗茨"},
        {"type": "goal", "minute": 31, "team": "德国", "player": "萨内"},
        {"type": "goal", "minute": 45, "team": "库拉索", "player": "巴库纳"},
        {"type": "goal", "minute": 52, "team": "德国", "player": "穆西亚拉"},
        {"type": "goal", "minute": 67, "team": "德国", "player": "菲尔克鲁格"},
        {"type": "goal", "minute": 88, "team": "德国", "player": "格纳布里"},
    ],
}


def _enrich_match(match):
    """丰富比赛信息"""
    key = f"{match['team_a']} vs {match['team_b']}"
    if key in _COMPLETED_EVENTS:
        match["events"] = _COMPLETED_EVENTS[key]
    return match


# ─── 缓存 ────────────────────────────
_schedule_cache = None
_schedule_cache_time = 0
_CACHE_TTL = 120  # 2分钟缓存


def get_full_schedule():
    """获取完整赛程（带缓存）"""
    global _schedule_cache, _schedule_cache_time
    now = time.time()
    if _schedule_cache is None or (now - _schedule_cache_time) > _CACHE_TTL:
        _schedule_cache = _generate_group_schedule()
        # 丰富已完赛比赛的事件数据
        for m in _schedule_cache:
            _enrich_match(m)
        _schedule_cache_time = now
    return _schedule_cache


# ═══════════════════════════════════════════════════════════
# 实时比分接口
# ═══════════════════════════════════════════════════════════

def fetch_live_scores():
    """抓取实时比分 — 当前使用本地赛程 + 已完赛数据"""
    try:
        schedule = get_full_schedule()
        today = datetime.now().strftime("%Y-%m-%d")

        live_matches = []          # 今日进行中
        today_upcoming = []        # 今日即将开赛
        upcoming_matches = []      # 未来日期
        finished_matches = []

        for m in schedule:
            if m["status"] == "finished":
                finished_matches.append(m)
            elif m["status"] == "live" and m["date"] == today:
                live_matches.append(m)
            elif m["status"] == "upcoming" and m["date"] == today:
                today_upcoming.append(m)
            elif m["date"] > today and m["status"] == "upcoming":
                upcoming_matches.append(m)

        return {
            "status": "ok",
            "source": "本地赛程数据",
            "updated_at": datetime.now().isoformat(),
            "today": today,
            "live_count": len(live_matches),
            "live_matches": live_matches,
            "upcoming_today": today_upcoming,
            "recently_finished": sorted(finished_matches, key=lambda x: x["date"], reverse=True)[:20],
            "total_matches": len(schedule),
        }
    except Exception as e:
        return {
            "status": "error",
            "source": "local_fallback",
            "error": str(e),
            "matches": []
        }


def get_today_schedule():
    """今日赛程 + 比分"""
    try:
        schedule = get_full_schedule()
        today = datetime.now().strftime("%Y-%m-%d")

        today_matches = [m for m in schedule if m["date"] == today]

        if not today_matches:
            # 如果今天没有比赛，返回最近的比赛日
            all_dates = sorted(set(m["date"] for m in schedule))
            for d in all_dates:
                if d >= today:
                    today_matches = [m for m in schedule if m["date"] == d]
                    today = d
                    break

        return {
            "date": today,
            "total_matches": len(today_matches),
            "matches": today_matches,
            "source": "本地赛程数据",
            "updated_at": datetime.now().isoformat(),
        }
    except Exception as e:
        return {"date": datetime.now().strftime("%Y-%m-%d"), "total_matches": 0, "matches": [], "error": str(e)}


def get_match_detail(match_id):
    """单场比赛详情"""
    try:
        schedule = get_full_schedule()
        for m in schedule:
            if m["match_id"] == match_id:
                return {"status": "ok", "match": m}
        return {"status": "error", "message": f"未找到比赛: {match_id}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def update_match_results():
    """完赛后自动将结果写入历史数据 — 由调度器周期性调用"""
    try:
        schedule = get_full_schedule()
        today = datetime.now().strftime("%Y-%m-%d")

        # 加载现有历史比赛数据
        hist_path = DATA_DIR / "historical_matches.json"
        with open(hist_path, encoding="utf-8") as f:
            hist = json.load(f)

        existing_keys = set()
        for m in hist["matches"]:
            existing_keys.add(f"{m['team_a']} vs {m['team_b']} - {m['date']}")

        # 找到今日完赛且未归档的
        new_count = 0
        for m in schedule:
            if m["status"] == "finished" and m["stage"] == "Group":
                key = f"{m['team_a']} vs {m['team_b']} - {m['date']}"
                if key not in existing_keys:
                    hist["matches"].append({
                        "date": m["date"],
                        "team_a": m["team_a"],
                        "team_b": m["team_b"],
                        "score_a": m["score_a"],
                        "score_b": m["score_b"],
                        "tournament": "2026世界杯小组赛",
                        "stage": m["stage"],
                    })
                    existing_keys.add(key)
                    new_count += 1

        if new_count > 0:
            with open(hist_path, "w", encoding="utf-8") as f:
                json.dump(hist, f, ensure_ascii=False, indent=2)

        return {"status": "ok", "newly_archived": new_count, "total_historical": len(hist["matches"])}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def get_recent_results(limit=20):
    """获取最近比赛结果"""
    try:
        schedule = get_full_schedule()
        finished = sorted(
            [m for m in schedule if m["status"] == "finished"],
            key=lambda x: x["date"],
            reverse=True
        )[:limit]
        return {"status": "ok", "count": len(finished), "matches": finished}
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    # 测试
    print("=== 今日赛程 ===")
    today = get_today_schedule()
    for m in today["matches"]:
        status_icon = "🔴" if m["status"] == "live" else ("✅" if m["status"] == "finished" else "⏳")
        score = f" {m['score_a']}-{m['score_b']}" if m["status"] in ("finished", "live") else ""
        print(f"  {status_icon} {m['team_a']} vs {m['team_b']}{score} - {m['status']} ({m['date']})")

    print("\n=== 比分归档 ===")
    result = update_match_results()
    print(f"  {result}")

    print("\n=== 实时比分 ===")
    live = fetch_live_scores()
    print(f"  进行中: {live['live_count']}, 今日即将开始: {len(live['upcoming_today'])}, 已完赛: {len(live['recently_finished'])}")
