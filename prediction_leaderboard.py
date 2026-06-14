"""
prediction_leaderboard.py — 预测准确率排行榜
多维度对比：模型 vs 市场赔率 vs 专家预测
"""
import json
import os
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

LEADERBOARD_PATH = os.path.join(DATA_DIR, "leaderboard.json")


def _init_default():
    return {
        "models": {
            "2026世界超大杯(融合)": {"correct": 0, "total": 0, "brier": 0.0, "brier_sum": 0.0},
            "2026世界超大杯(Poisson)": {"correct": 0, "total": 0, "brier": 0.0, "brier_sum": 0.0},
            "市场赔率(隐含)": {"correct": 0, "total": 0, "brier": 0.0, "brier_sum": 0.0},
            "Elo简单预测": {"correct": 0, "total": 0, "brier": 0.0, "brier_sum": 0.0}
        },
        "experts": {
            "BBC体育": {"correct": 0, "total": 0},
            "ESPN": {"correct": 0, "total": 0},
            "天空体育": {"correct": 0, "total": 0},
            "懂球帝": {"correct": 0, "total": 0},
            "直播吧": {"correct": 0, "total": 0}
        },
        "match_records": []
    }


def _load():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(LEADERBOARD_PATH):
        with open(LEADERBOARD_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 确保必要字段存在
        defaults = _init_default()
        for k in defaults:
            if k not in data:
                data[k] = defaults[k]
        for mk in defaults["models"]:
            if mk not in data["models"]:
                data["models"][mk] = defaults["models"][mk]
        for ek in defaults["experts"]:
            if ek not in data["experts"]:
                data["experts"][ek] = defaults["experts"][ek]
        return data
    return _init_default()


def _save(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    data["updated_at"] = datetime.now().isoformat()
    with open(LEADERBOARD_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ─── 辅助函数 ────────────────────────────────


def _determine_actual_outcome(score_a, score_b):
    """根据比分判断实际结果"""
    if score_a > score_b:
        return "win_a"
    elif score_a == score_b:
        return "draw"
    else:
        return "win_b"


def _get_model_prediction(model_name, team_a, team_b, match_date, venue):
    """获取指定模型的预测概率"""
    try:
        if model_name == "2026世界超大杯(融合)":
            from model_fusion import fused_predict
            pred = fused_predict(team_a, team_b, match_date=match_date, venue=venue)
            return {
                "win_a": pred["probabilities"]["win_a"] / 100,
                "draw": pred["probabilities"]["draw"] / 100,
                "win_b": pred["probabilities"]["win_b"] / 100
            }
        elif model_name == "2026世界超大杯(Poisson)":
            from app import predict_match_poisson
            pred = predict_match_poisson(team_a, team_b, neutral=True)
            return {
                "win_a": pred["probabilities"]["win_a"] / 100,
                "draw": pred["probabilities"]["draw"] / 100,
                "win_b": pred["probabilities"]["win_b"] / 100
            }
        elif model_name == "Elo简单预测":
            from app import _teams
            ta = _teams.get(team_a, {})
            tb = _teams.get(team_b, {})
            elo_a = ta.get("elo", 1500)
            elo_b = tb.get("elo", 1500)
            diff = elo_a - elo_b
            p_a = 1.0 / (1 + 10 ** (-diff / 400))
            p_b = 1.0 / (1 + 10 ** (diff / 400))
            p_d = max(0.05, 1 - p_a - p_b)
            total = p_a + p_d + p_b
            return {"win_a": p_a / total, "draw": p_d / total, "win_b": p_b / total}
        elif model_name == "市场赔率(隐含)":
            from betting_tracker import get_bet_recommendation
            rec = get_bet_recommendation(team_a, team_b)
            mp = rec.get("model_probs", {})
            return {
                "win_a": mp.get("win_a", 33.3) / 100,
                "draw": mp.get("draw", 33.3) / 100,
                "win_b": mp.get("win_b", 33.3) / 100
            }
    except Exception:
        pass
    return {"win_a": 0.334, "draw": 0.333, "win_b": 0.333}


# ─── 核心 API ──────────────────────────────────


def update_leaderboard(match_id=None, team_a=None, team_b=None,
                       score_a=None, score_b=None, match_date=None, venue=None):
    """
    完赛后自动更新排行榜。
    可由 live_score.py 或 scheduler 触发。

    参数:
      match_id: 比赛ID
      team_a, team_b: 对阵双方
      score_a, score_b: 最终比分
    """
    data = _load()
    actual = _determine_actual_outcome(score_a, score_b)

    # 检查是否已记录
    already = any(
        r.get("match_id") == match_id for r in data.get("match_records", []))
    if already:
        return {"status": "skipped", "reason": f"比赛 {match_id} 已记录"}

    record = {
        "match_id": match_id,
        "team_a": team_a,
        "team_b": team_b,
        "score_a": score_a,
        "score_b": score_b,
        "actual": actual,
        "match_date": match_date or datetime.now().strftime("%Y-%m-%d"),
        "venue": venue,
        "updated_at": datetime.now().isoformat(),
        "model_results": {},
        "expert_results": {}
    }

    # 对所有模型评测
    for model_name in data["models"]:
        probs = _get_model_prediction(model_name, team_a, team_b, match_date, venue)
        correct = _is_correct(probs, actual)
        brier = _calc_brier(probs, actual)

        m = data["models"][model_name]
        m["correct"] += (1 if correct else 0)
        m["total"] += 1
        m["brier_sum"] = m.get("brier_sum", 0.0) + brier
        m["brier"] = round(m["brier_sum"] / max(m["total"], 1), 4)

        record["model_results"][model_name] = {
            "probabilities": {
                "win_a": round(probs["win_a"] * 100, 1),
                "draw": round(probs["draw"] * 100, 1),
                "win_b": round(probs["win_b"] * 100, 1)
            },
            "correct": correct,
            "brier": round(brier, 4)
        }

    # 对专家评测
    for expert_name in data["experts"]:
        # 检查该专家是否对此比赛有预测
        expert_pick = None
        for r in data.get("match_records", []):
            for ep in r.get("expert_picks", []):
                if ep.get("expert") == expert_name and r.get("match_id") == match_id:
                    expert_pick = ep.get("pick")
                    break

        if expert_pick:
            correct = (expert_pick == actual)
            e = data["experts"][expert_name]
            e["correct"] += (1 if correct else 0)
            e["total"] += 1

            record["expert_results"][expert_name] = {
                "pick": expert_pick,
                "correct": correct
            }

    data["match_records"].append(record)
    _save(data)

    # 摘要
    summary = {}
    for mn, mv in data["models"].items():
        summary[f"模型:{mn}"] = {
            "accuracy": f"{round(mv['correct'] / max(mv['total'], 1) * 100, 1)}%",
            "brier": mv["brier"],
            "samples": mv["total"]
        }
    for en, ev in data["experts"].items():
        summary[f"专家:{en}"] = {
            "accuracy": f"{round(ev['correct'] / max(ev['total'], 1) * 100, 1)}%",
            "samples": ev["total"]
        }

    return {"status": "ok", "match_id": match_id, "actual": actual, "summary": summary}


def _is_correct(probs, actual):
    """判断预测是否正确（预测最高概率项 == 实际结果）"""
    best = max(probs, key=probs.get)
    return best == actual


def _calc_brier(probs, actual):
    """计算 Brier Score"""
    targets = {"win_a": 0, "draw": 0, "win_b": 0}
    targets[actual] = 1
    score = 0
    for key in ["win_a", "draw", "win_b"]:
        score += (probs.get(key, 0) - targets[key]) ** 2
    return score / len(targets)


def get_leaderboard():
    """返回完整排行榜"""
    data = _load()
    return {
        "models": data["models"],
        "experts": data["experts"],
        "total_matches": len(data.get("match_records", [])),
        "updated_at": data.get("updated_at")
    }


def get_model_ranking():
    """模型排行（按准确率降序，Brier 作为第二排序）"""
    data = _load()
    ranking = []
    for name, stats in data["models"].items():
        acc = round(stats["correct"] / max(stats["total"], 1) * 100, 1)
        ranking.append({
            "name": name,
            "accuracy": acc,
            "brier": stats["brier"],
            "correct": stats["correct"],
            "total": stats["total"]
        })
    ranking.sort(key=lambda x: (-x["accuracy"], x["brier"]))
    return {
        "ranking": ranking,
        "total_matches": len(data.get("match_records", []))
    }


def get_expert_ranking():
    """专家排行"""
    data = _load()
    ranking = []
    for name, stats in data["experts"].items():
        acc = round(stats["correct"] / max(stats["total"], 1) * 100, 1)
        ranking.append({
            "name": name,
            "accuracy": acc,
            "correct": stats["correct"],
            "total": stats["total"]
        })
    ranking.sort(key=lambda x: (-x["accuracy"], -x["total"]))
    return {
        "ranking": ranking,
        "total_matches": len(data.get("match_records", []))
    }


def record_expert_pick(expert_name, team_a, team_b, pick):
    """
    手动录入专家预测

    参数:
      expert_name: 专家名称
      team_a, team_b: 对阵双方
      pick: "win_a" / "draw" / "win_b"
    """
    data = _load()
    if expert_name not in data["experts"]:
        return {"status": "error", "message": f"未知专家: {expert_name}。可用: {list(data['experts'].keys())}"}

    if pick not in ("win_a", "draw", "win_b"):
        return {"status": "error", "message": "pick 必须为 win_a / draw / win_b"}

    # 找到该场比赛记录，关联专家预测
    match_id = f"{team_a}-{team_b}"
    found = False
    for r in data.get("match_records", []):
        if r.get("match_id") == match_id and r.get("team_a") == team_a:
            if "expert_picks" not in r:
                r["expert_picks"] = []
            # 去重
            r["expert_picks"] = [
                ep for ep in r.get("expert_picks", [])
                if ep.get("expert") != expert_name
            ]
            r["expert_picks"].append({
                "expert": expert_name,
                "pick": pick,
                "recorded_at": datetime.now().isoformat()
            })
            found = True
            break

    if not found:
        # 新比赛记录
        data.setdefault("match_records", []).append({
            "match_id": match_id,
            "team_a": team_a,
            "team_b": team_b,
            "match_date": datetime.now().strftime("%Y-%m-%d"),
            "expert_picks": [{
                "expert": expert_name,
                "pick": pick,
                "recorded_at": datetime.now().isoformat()
            }],
            "model_results": {},
            "expert_results": {}
        })

    _save(data)
    return {
        "status": "ok",
        "expert": expert_name,
        "match": f"{team_a} vs {team_b}",
        "pick": pick
    }


def compare_all(match_id=None):
    """
    全部对比：模型 vs 市场 vs 专家
    如果传 match_id，返回单场对比；否则返回全局对比
    """
    data = _load()

    if match_id:
        # 单场对比
        for r in data.get("match_records", []):
            if r.get("match_id") == match_id:
                return {
                    "match_id": match_id,
                    "team_a": r["team_a"],
                    "team_b": r["team_b"],
                    "score_a": r.get("score_a", "?"),
                    "score_b": r.get("score_b", "?"),
                    "actual": r.get("actual", "?"),
                    "model_results": r.get("model_results", {}),
                    "expert_results": r.get("expert_results", {})
                }
        return {"status": "error", "message": f"未找到比赛: {match_id}"}

    # 全局对比
    model_summary = {}
    for mn, mv in data["models"].items():
        model_summary[mn] = {
            "accuracy": round(mv["correct"] / max(mv["total"], 1) * 100, 1),
            "brier": mv["brier"],
            "samples": mv["total"]
        }

    expert_summary = {}
    for en, ev in data["experts"].items():
        expert_summary[en] = {
            "accuracy": round(ev["correct"] / max(ev["total"], 1) * 100, 1),
            "samples": ev["total"]
        }

    return {
        "models": model_summary,
        "experts": expert_summary,
        "total_matches": len(data.get("match_records", [])),
        "updated_at": data.get("updated_at")
    }


def get_latest_record():
    """获取最新一场比赛的对比记录"""
    data = _load()
    records = data.get("match_records", [])
    if not records:
        return {"status": "empty", "message": "暂无记录"}
    return records[-1]


if __name__ == "__main__":
    # 测试：模拟一场完赛更新
    r = update_leaderboard(
        match_id="MEX-RSA",
        team_a="墨西哥",
        team_b="南非",
        score_a=2,
        score_b=0,
        match_date="2026-06-12",
        venue="墨西哥城"
    )
    print(json.dumps(r, indent=2, ensure_ascii=False))
    print("\n--- 排行 ---")
    print(json.dumps(get_leaderboard(), indent=2, ensure_ascii=False))
