"""
世界杯2026预测系统 — 回测框架
基于真实历史比赛数据，验证Poisson模型的预测准确性。
"""
import json
import math
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
sys.path.insert(0, str(BASE_DIR))

from app import predict_match_poisson_cached, TEAMS


def load_historical_matches():
    with open(DATA_DIR / "historical_matches.json", encoding="utf-8") as f:
        data = json.load(f)
    return data["matches"]


def brier_score(prob, outcome):
    """单场比赛的 Brier Score (均方误差)"""
    return (prob - outcome) ** 2


def log_loss(prob, outcome, eps=1e-15):
    """单场比赛的对数损失"""
    p = max(eps, min(1 - eps, prob))
    return -(outcome * math.log(p) + (1 - outcome) * math.log(1 - p))


def classify_result(score_a, score_b):
    """判断比赛结果"""
    if score_a > score_b:
        return "win_a"
    elif score_a == score_b:
        return "draw"
    else:
        return "win_b"


def run_backtest():
    """执行完整回测"""
    matches = load_historical_matches()
    results = []
    correct = 0
    total_brier = 0.0
    total_log_loss = 0.0
    by_stage = {}
    by_tournament = {}

    for match in matches:
        team_a = match["team_a"]
        team_b = match["team_b"]
        score_a = match["score_a"]
        score_b = match["score_b"]
        actual = classify_result(score_a, score_b)

        # 尝试用模型预测
        pred = None
        try:
            pred = predict_match_poisson_cached(team_a, team_b, neutral=True)
        except KeyError:
            # 球队不在TEAMS中，跳过
            continue

        probs = pred["probabilities"]
        p_win_a = probs["win_a"] / 100
        p_draw = probs["draw"] / 100
        p_win_b = probs["win_b"] / 100

        # 模型预测的结果
        predicted_result = "win_a"
        if p_draw > p_win_a and p_draw > p_win_b:
            predicted_result = "draw"
        elif p_win_b > p_win_a:
            predicted_result = "win_b"

        is_correct = (predicted_result == actual)
        if is_correct:
            correct += 1

        # Brier Score: 对三个类别的MSE平均
        outcome_a = 1.0 if actual == "win_a" else 0.0
        outcome_d = 1.0 if actual == "draw" else 0.0
        outcome_b = 1.0 if actual == "win_b" else 0.0
        match_brier = ((p_win_a - outcome_a) ** 2 + (p_draw - outcome_d) ** 2 + (p_win_b - outcome_b) ** 2) / 3
        total_brier += match_brier

        # Log Loss: 单一outcome
        target_prob = p_win_a if actual == "win_a" else (p_draw if actual == "draw" else p_win_b)
        total_log_loss += log_loss(target_prob, 1.0)

        # 比较预测概率与真实结果
        # 找到实际结果对应的预测概率
        actual_prob = p_win_a if actual == "win_a" else (p_draw if actual == "draw" else p_win_b)

        record = {
            "date": match["date"],
            "match": f"{team_a} vs {team_b}",
            "score": f"{score_a}-{score_b}",
            "actual": actual,
            "predicted": predicted_result,
            "correct": is_correct,
            "prob_win_a": round(p_win_a * 100, 1),
            "prob_draw": round(p_draw * 100, 1),
            "prob_win_b": round(p_win_b * 100, 1),
            "actual_prob": round(actual_prob * 100, 1),
            "tournament": match.get("tournament", ""),
            "stage": match.get("stage", ""),
            "brier": round(match_brier, 4)
        }
        results.append(record)

        # 按阶段统计
        stage = match.get("stage", "Other")
        if stage not in by_stage:
            by_stage[stage] = {"total": 0, "correct": 0}
        by_stage[stage]["total"] += 1
        if is_correct:
            by_stage[stage]["correct"] += 1

        # 按赛事统计
        tournament = match.get("tournament", "Other")
        if tournament not in by_tournament:
            by_tournament[tournament] = {"total": 0, "correct": 0}
        by_tournament[tournament]["total"] += 1
        if is_correct:
            by_tournament[tournament]["correct"] += 1

    n = len(results)
    accuracy = round(correct / n * 100, 2) if n > 0 else 0
    avg_brier = round(total_brier / n, 4) if n > 0 else 0
    avg_log_loss = round(total_log_loss / n, 4) if n > 0 else 0

    # 按赛事聚合
    tournament_stats = {}
    for tour, stats in by_tournament.items():
        tournament_stats[tour] = {
            "total": stats["total"],
            "correct": stats["correct"],
            "accuracy": round(stats["correct"] / stats["total"] * 100, 2) if stats["total"] > 0 else 0
        }

    # 按阶段聚合
    stage_stats = {}
    for stage, stats in by_stage.items():
        stage_stats[stage] = {
            "total": stats["total"],
            "correct": stats["correct"],
            "accuracy": round(stats["correct"] / stats["total"] * 100, 2) if stats["total"] > 0 else 0
        }

    # 最佳/最差预测案例
    sorted_by_actual_prob = sorted(results, key=lambda x: x["actual_prob"])
    worst_predictions = sorted_by_actual_prob[:5]  # 最低置信度的正确/错误
    best_predictions = sorted(results, key=lambda x: x["actual_prob"], reverse=True)[:5]

    # 找出预测错误但置信度高的案例
    high_confidence_errors = [r for r in results if not r["correct"] and r["actual_prob"] > 50]
    high_confidence_errors.sort(key=lambda x: x["actual_prob"], reverse=True)

    # 校准曲线数据 (按预测概率分桶)
    buckets = [(0, 10), (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100)]
    calibration_data = []
    for lo, hi in buckets:
        bucket_results = [r for r in results if lo <= r["actual_prob"] < hi]
        if bucket_results:
            avg_pred = sum(r["actual_prob"] for r in bucket_results) / len(bucket_results)
            actual_acc = sum(1 for r in bucket_results if r["correct"]) / len(bucket_results) * 100
            calibration_data.append({
                "bin": f"{lo}-{hi}%",
                "avg_predicted": round(avg_pred, 1),
                "actual_accuracy": round(actual_acc, 1),
                "count": len(bucket_results)
            })

    # 各结果类型准确率
    by_result_type = {"win_a": {"total": 0, "correct": 0}, "draw": {"total": 0, "correct": 0}, "win_b": {"total": 0, "correct": 0}}
    for r in results:
        by_result_type[r["actual"]]["total"] += 1
        if r["correct"]:
            by_result_type[r["actual"]]["correct"] += 1

    result_type_accuracy = {}
    for rt, data in by_result_type.items():
        result_type_accuracy[rt] = {
            "total": data["total"],
            "correct": data["correct"],
            "accuracy": round(data["correct"] / data["total"] * 100, 2) if data["total"] > 0 else 0
        }

    report = {
        "metadata": {
            "model": "2026世界超大杯 — Elo + Poisson",
            "total_matches_tested": n,
            "backtest_date": "2026-06-12",
            "data_range": "2018-06-15 ~ 2026-06-12"
        },
        "summary": {
            "accuracy": accuracy,
            "brier_score": avg_brier,
            "log_loss": avg_log_loss,
            "correct_predictions": correct,
            "total_predictions": n
        },
        "by_result_type": result_type_accuracy,
        "by_tournament": tournament_stats,
        "by_stage": stage_stats,
        "calibration_curve": calibration_data,
        "best_predictions": best_predictions,
        "worst_predictions": worst_predictions,
        "high_confidence_errors": high_confidence_errors[:10],
        "all_results": results
    }

    return report


# 缓存
_backtest_cache = None


def get_backtest(force=False):
    """获取回测结果（带缓存）"""
    global _backtest_cache
    if _backtest_cache is None or force:
        _backtest_cache = run_backtest()
    return _backtest_cache


if __name__ == "__main__":
    report = run_backtest()
    print(f"\n=== 回测报告 ===")
    print(f"测试场次: {report['metadata']['total_matches_tested']}")
    print(f"准确率: {report['summary']['accuracy']}%")
    print(f"Brier Score: {report['summary']['brier_score']}")
    print(f"Log Loss: {report['summary']['log_loss']}")
    print(f"\n按结果类型:")
    for rt, s in report['by_result_type'].items():
        print(f"  {rt}: {s['accuracy']}% ({s['correct']}/{s['total']})")
    print(f"\n按赛事:")
    for tour, s in report['by_tournament'].items():
        print(f"  {tour}: {s['accuracy']}% ({s['correct']}/{s['total']})")
