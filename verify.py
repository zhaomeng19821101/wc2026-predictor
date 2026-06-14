"""
Prediction verification ledger — 预测验证账本。
铁律：
1) 开球前冻结预测到 data/predictions.json，开球后永不修改
2) 赛后逐场打分：RPS + 命中率 + 置信度分桶 + 冷门标记
3) 账本存完整比分概率矩阵 → 事后可算"赋予实际赛果的概率"
"""

from __future__ import annotations
import datetime as dt
import json
import os
import math

LEDGER_PATH = os.path.join(os.path.dirname(__file__), "data", "predictions.json")


# ---------- 账本 I/O ----------
def load_ledger(path: str = LEDGER_PATH) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        preds = d.get("preds", {})
        return preds if isinstance(preds, dict) else {}
    except (FileNotFoundError, ValueError, OSError):
        return {}


def save_ledger(preds: dict, path: str = LEDGER_PATH):
    """原子写入（先 .tmp 再 replace），坏档不覆盖好档。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({
            "updated": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "preds": preds
        }, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _match_key(team_a: str, team_b: str) -> str:
    """唯一标识：按字母序排序，淘汰赛同对阵只遇一次。"""
    return "|".join(sorted([team_a, team_b]))


# ---------- 单场打分 ----------
def score_prediction(pred: dict, actual_home: int, actual_away: int) -> dict:
    """
    对单场预测打分。
    pred: 账本条目的 dict，必须含 p_home / p_draw / p_away
    返回 {rps, hit, predicted_result, actual_result, upset}
    """
    p_home = float(pred.get("p_home", 0))
    p_draw = float(pred.get("p_draw", 0))
    p_away = float(pred.get("p_away", 0))

    # 实际赛果编码：0=主胜, 1=平, 2=客胜
    if actual_home > actual_away:
        actual_result = 0
    elif actual_home < actual_away:
        actual_result = 2
    else:
        actual_result = 1

    # 预测赛果：最大概率档
    probs = [p_home, p_draw, p_away]
    predicted_result = probs.index(max(probs))

    # RPS (Ranked Probability Score)：离散三档
    # RPS = (1/2) * Σ_{k=0}^{2} (cum_pred_k - cum_actual_k)^2
    # 其中 cum_pred_k = Σ_{j=0}^{k} p_j, cum_actual_k 同理
    rps = 0.0
    cum_pred = 0.0
    cum_actual = 0.0
    for k in range(3):
        cum_pred += probs[k]
        if k >= actual_result:
            cum_actual = 1.0
        rps += (cum_pred - cum_actual) ** 2
    rps /= 2.0  # 除 (K-1) = 2

    hit = 1 if predicted_result == actual_result else 0

    # 冷门判定：预测概率 < 0.25 的档位实际发生
    upset = 1 if probs[actual_result] < 0.25 else 0

    result_labels = {0: "主胜", 1: "平局", 2: "客胜"}

    return {
        "rps": round(rps, 5),
        "hit": hit,
        "predicted_result": result_labels[predicted_result],
        "predicted_prob": round(probs[predicted_result], 4),
        "actual_result": result_labels[actual_result],
        "actual_score": f"{actual_home}-{actual_away}",
        "upset": upset,
        "confidence_bin": _confidence_bin(probs[predicted_result]),
    }


def _confidence_bin(max_prob: float) -> str:
    """置信度分桶"""
    if max_prob >= 0.60:
        return "high (≥60%)"
    elif max_prob >= 0.50:
        return "medium (50-60%)"
    elif max_prob >= 0.40:
        return "low (40-50%)"
    else:
        return "very-low (<40%)"


# ---------- 账本评估 ----------
def evaluate_ledger() -> dict:
    """
    评估整个账本：逐场打分后汇总。
    返回 {n, rps_mean, hit_rate, by_confidence, by_stage, upsets, matches}
    """
    preds = load_ledger()
    matches = []
    rps_sum = 0.0
    hits = 0
    conf_bins = {}
    stage_bins = {}
    upsets = []

    for key, pred in preds.items():
        # 需要有实际比分才评估
        if "actual_home" not in pred or "actual_away" not in pred:
            continue
        s = score_prediction(pred, int(pred["actual_home"]), int(pred["actual_away"]))
        matches.append({
            "key": key,
            "home": pred.get("home", ""),
            "away": pred.get("away", ""),
            "stage": pred.get("stage", ""),
            "date": pred.get("date", ""),
            "p_home": pred.get("p_home", 0),
            "p_draw": pred.get("p_draw", 0),
            "p_away": pred.get("p_away", 0),
            **s,
        })
        rps_sum += s["rps"]
        hits += s["hit"]

        # 按置信度分桶
        cb = s["confidence_bin"]
        if cb not in conf_bins:
            conf_bins[cb] = {"n": 0, "hits": 0}
        conf_bins[cb]["n"] += 1
        conf_bins[cb]["hits"] += s["hit"]

        # 按阶段分桶
        st = pred.get("stage", "unknown")
        if st not in stage_bins:
            stage_bins[st] = {"n": 0, "hits": 0, "rps_sum": 0.0}
        stage_bins[st]["n"] += 1
        stage_bins[st]["hits"] += s["hit"]
        stage_bins[st]["rps_sum"] += s["rps"]

        # 冷门
        if s["upset"]:
            upsets.append({
                "home": pred.get("home", ""),
                "away": pred.get("away", ""),
                "actual_score": s["actual_score"],
                "predicted": s["predicted_result"],
                "predicted_prob": s["predicted_prob"],
                "actual": s["actual_result"],
            })

    n = len(matches)

    # 置信度分桶统计
    by_confidence = []
    for cb in ["high (≥60%)", "medium (50-60%)", "low (40-50%)", "very-low (<40%)"]:
        if cb in conf_bins:
            b = conf_bins[cb]
            by_confidence.append({
                "bin": cb,
                "n": b["n"],
                "hit_rate": round(b["hits"] / b["n"] * 100, 1) if b["n"] else 0,
            })

    # 阶段统计
    by_stage = []
    for st, b in sorted(stage_bins.items()):
        by_stage.append({
            "stage": st,
            "n": b["n"],
            "hit_rate": round(b["hits"] / b["n"] * 100, 1) if b["n"] else 0,
            "rps_mean": round(b["rps_sum"] / b["n"], 4) if b["n"] else 0,
        })

    return {
        "n": n,
        "rps_mean": round(rps_sum / n, 5) if n else None,
        "hit_rate": round(hits / n * 100, 1) if n else None,
        "by_confidence": by_confidence,
        "by_stage": by_stage,
        "upsets": upsets,
        "upset_count": len(upsets),
        "matches": matches,
    }


# ---------- 冻结 ----------
def freeze_predictions(predict_fn, teams_data: dict = None) -> dict:
    """
    对所有未开球场次冻结当前预测到账本。
    predict_fn(team_a, team_b) -> (p_home, p_draw, p_away, xg_home, xg_away)
    开球后条目永不修改。
    返回 {frozen: N, total_ledger: M}
    """
    preds = load_ledger()
    n = 0

    # 从 teams.json 和 matches.json 获取所有对阵
    teams_dir = os.path.join(os.path.dirname(__file__), "data")

    matches_path = os.path.join(teams_dir, "matches.json")
    if not os.path.exists(matches_path):
        return {"frozen": 0, "total_ledger": len(preds), "error": "缺 data/matches.json"}

    with open(matches_path, encoding="utf-8") as f:
        schedule = json.load(f)

    # schedule 结构：{"groups": { "A": [[t1,t2], [t3,t4], ...], ... }} 或扁平列表
    all_matches = []
    if isinstance(schedule, dict):
        for group_name, matches in schedule.items():
            if isinstance(matches, list):
                for m in matches:
                    if isinstance(m, list) and len(m) >= 2:
                        all_matches.append((m[0], m[1], group_name))
                    elif isinstance(m, dict):
                        all_matches.append((m.get("team_a"), m.get("team_b"), m.get("group", group_name)))

    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    for team_a, team_b, stage in all_matches:
        if not team_a or not team_b:
            continue
        key = _match_key(team_a, team_b)

        # 已存在且已有实际比分 → 跳过
        old = preds.get(key)
        if old and ("actual_home" in old or old.get("frozen_at")):
            continue

        try:
            p_home, p_draw, p_away, xg_home, xg_away = predict_fn(team_a, team_b)
        except Exception:
            continue

        # 预测内容没变就不动
        if old and all(
            abs(old.get(k, 0) - v) < 0.001 for k, v in [
                ("p_home", p_home), ("p_draw", p_draw), ("p_away", p_away)
            ]
        ):
            continue

        preds[key] = {
            "home": team_a,
            "away": team_b,
            "stage": stage,
            "p_home": round(p_home, 5),
            "p_draw": round(p_draw, 5),
            "p_away": round(p_away, 5),
            "xg_home": round(xg_home, 3),
            "xg_away": round(xg_away, 3),
            "frozen_at": now,
            "retro": False,
        }
        n += 1

    if n:
        save_ledger(preds)

    return {"frozen": n, "total_ledger": len(preds)}


# ---------- 赛后录入实际比分 ----------
def record_result(team_a: str, team_b: str, score_a: int, score_b: int) -> bool:
    """赛后录入实际比分到账本对应条目。"""
    preds = load_ledger()
    key = _match_key(team_a, team_b)

    if key not in preds:
        return False

    preds[key]["actual_home"] = score_a
    preds[key]["actual_away"] = score_b
    preds[key]["recorded_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_ledger(preds)
    return True
