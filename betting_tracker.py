"""
模拟投注追踪模块 — 凯利公式推荐 / 持仓管理 / 统计指标
"""
import json
import math
import uuid
import os
from pathlib import Path
from functools import lru_cache

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOG_PATH = DATA_DIR / "betting_log.json"


def _load_log():
    if LOG_PATH.exists():
        with open(LOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"bank": 10000, "history": [], "stats": {"total_bets": 0, "wins": 0, "roi": 0, "peak_bank": 10000}}


def _save_log(log):
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def place_bet(team_a, team_b, bet_type, stake, odds, pick=None):
    """
    三种投注类型:
    - "1X2" — 胜平负 (pick: team_a / draw / team_b)
    - "asian_handicap" — 亚洲盘口 (pick: team_a / team_b, 含盘口如 -0.5)
    - "over_under" — 大小球 (pick: over / under, 含线如 2.5)
    """
    log = _load_log()
    if stake > log["bank"]:
        return {"error": f"余额不足（当前 {log['bank']:.0f}，下注 {stake:.0f}）"}

    bet_id = str(uuid.uuid4())[:8]
    entry = {
        "bet_id": bet_id,
        "team_a": team_a,
        "team_b": team_b,
        "bet_type": bet_type,
        "stake": stake,
        "odds": odds,
        "pick": pick,
        "status": "pending",
        "placed_at": "2026-06-12",
        "result": None,
    }

    log["bank"] -= stake
    log["history"].append(entry)
    log["stats"]["total_bets"] += 1
    _save_log(log)
    return {"status": "placed", "bet_id": bet_id, "remaining_bank": log["bank"]}


def settle_bet(bet_id, actual_result):
    """actual_result: {winner: "team_a"/"draw"/"team_b", score_a: int, score_b: int}"""
    log = _load_log()
    for bet in log["history"]:
        if bet["bet_id"] == bet_id and bet["status"] == "pending":
            won = False
            if bet["bet_type"] == "1X2":
                wkey = bet["pick"]
                if wkey == "team_a" and actual_result["winner"] == bet["team_a"]:
                    won = True
                elif wkey == "draw" and actual_result["winner"] == "draw":
                    won = True
                elif wkey == "team_b" and actual_result["winner"] == bet["team_b"]:
                    won = True
            elif bet["bet_type"] == "asian_handicap":
                # 简化盘口结算
                handicap = float(bet.get("handicap", 0))
                adj_score_a = actual_result["score_a"] + handicap
                adj_score_b = actual_result["score_b"]
                if bet["pick"] == bet["team_a"] and adj_score_a > adj_score_b:
                    won = True
                elif bet["pick"] == bet["team_b"] and adj_score_b > adj_score_a:
                    won = True
            elif bet["bet_type"] == "over_under":
                line = float(bet.get("line", 2.5))
                total = actual_result["score_a"] + actual_result["score_b"]
                if bet["pick"] == "over" and total > line:
                    won = True
                elif bet["pick"] == "under" and total < line:
                    won = True

            payout = bet["stake"] * bet["odds"] if won else 0
            bet["status"] = "settled"
            bet["result"] = {"won": won, "payout": payout, "profit": payout - bet["stake"], "actual": actual_result}
            log["bank"] += payout
            log["stats"]["total_bets"] = log["stats"].get("total_bets", 0)
            log["stats"]["wins"] = log["stats"].get("wins", 0) + (1 if won else 0)

            # 更新 ROI
            total_staked = sum(b["stake"] for b in log["history"])
            total_payout = sum((b.get("result") or {}).get("payout", 0) for b in log["history"] if b.get("result"))
            log["stats"]["roi"] = round((total_payout - total_staked) / max(total_staked, 1) * 100, 2)

            # 峰值资金
            log["stats"]["peak_bank"] = max(log["stats"].get("peak_bank", 10000), log["bank"])
            _save_log(log)
            return {"status": "settled", "bet_id": bet_id, "won": won, "payout": payout, "bank": log["bank"]}

    return {"error": f"未找到待结算投注 {bet_id}"}


def get_portfolio():
    """当前持仓（未结算投注）"""
    log = _load_log()
    pending = [b for b in log["history"] if b["status"] == "pending"]
    return {
        "bank": log["bank"],
        "pending_count": len(pending),
        "pending_stake": sum(b["stake"] for b in pending),
        "bets": pending,
        "history_count": len(log["history"]),
    }


def get_stats():
    """统计指标：ROI、胜率、最大回撤、夏普比率"""
    log = _load_log()
    settled = [b for b in log["history"] if b["status"] == "settled"]
    total = len(log["history"])
    wins = sum(1 for b in settled if (b.get("result") or {}).get("won"))

    # ROI
    total_staked = sum(b["stake"] for b in log["history"])
    total_payout = sum((b.get("result") or {}).get("payout", 0) for b in settled)
    roi = round((total_payout - total_staked) / max(total_staked, 1) * 100, 2)

    # 胜率
    winrate = round(wins / max(len(settled), 1) * 100, 1)

    # 最大回撤（按时间顺序）
    bank = 10000
    peak = 10000
    max_drawdown = 0
    for b in sorted(log["history"], key=lambda x: x.get("placed_at", "")):
        prof = (b.get("result") or {}).get("profit", 0)
        bank += prof - (b["stake"] if b["status"] == "pending" else 0)
        peak = max(peak, bank)
        dd = (peak - bank) / max(peak, 1) * 100
        max_drawdown = max(max_drawdown, dd)

    # 夏普比率（简化）
    profits = [(b.get("result") or {}).get("profit", 0) for b in settled]
    if len(profits) > 1:
        mean_p = sum(profits) / len(profits)
        variance = sum((p - mean_p) ** 2 for p in profits) / len(profits)
        sharpe = round(mean_p / max(math.sqrt(variance), 0.01), 3) if variance > 0 else 0
    else:
        sharpe = 0

    return {
        "total_bets": total,
        "settled": len(settled),
        "wins": wins,
        "win_rate": winrate,
        "roi": roi,
        "max_drawdown": round(max_drawdown, 2),
        "sharpe_ratio": sharpe,
        "current_bank": log["bank"],
        "peak_bank": log["stats"].get("peak_bank", 10000),
        "bank_change": round((log["bank"] - 10000) / 10000 * 100, 2),
    }


def get_bet_recommendation(team_a, team_b):
    """基于模型预测 vs 市场赔率的凯利公式推荐"""
    # 延迟导入避免循环
    from app import predict_match_poisson_cached, _odds_data

    pred = predict_match_poisson_cached(team_a, team_b, neutral=True)
    p_a = pred["probabilities"]["win_a"] / 100
    p_d = pred["probabilities"]["draw"] / 100
    p_b = pred["probabilities"]["win_b"] / 100

    # 获取市场赔率
    market_odds_a = None
    market_odds_draw = None
    market_odds_b = None

    if _odds_data and "asian_handicap_sample" in _odds_data:
        match_key = f"{team_a} vs {team_b}"
        if match_key in _odds_data["asian_handicap_sample"]:
            ah = _odds_data["asian_handicap_sample"][match_key]
            market_odds_a = ah.get("odds_home")
            market_odds_b = ah.get("odds_away")
            market_odds_draw = round((market_odds_a + market_odds_b) / 2, 2)

    # 兜底用隐含赔率
    if market_odds_a is None:
        margin = 0.08
        market_odds_a = round(1.0 / (p_a + margin), 2)
        market_odds_draw = round(1.0 / (p_d + margin), 2)
        market_odds_b = round(1.0 / (p_b + margin), 2)

    # 凯利公式：f = (b*p - q) / b，其中 b=赔率-1, p=模型概率, q=1-p
    def kelly_fraction(model_p, market_odd):
        b = market_odd - 1
        if b <= 0:
            return 0
        f = (b * model_p - (1 - model_p)) / b
        return round(max(0, f), 4)

    recommendations = []
    if p_a > 1.0 / market_odds_a:  # 模型概率 > 市场隐含概率 = 有价值
        kf = kelly_fraction(p_a, market_odds_a)
        recommendations.append({
            "side": team_a,
            "type": "1X2",
            "model_prob": round(p_a * 100, 1),
            "market_odds": market_odds_a,
            "market_implied_prob": round(1.0 / market_odds_a * 100, 1),
            "edge": round((p_a - 1.0 / market_odds_a) * 100, 2),
            "kelly_fraction": round(kf * 100, 1),
            "recommended_stake_half_kelly": round(kf * 0.5 * 10000),
        })
    if p_d > 1.0 / market_odds_draw:
        kf = kelly_fraction(p_d, market_odds_draw)
        recommendations.append({
            "side": "draw",
            "type": "1X2",
            "model_prob": round(p_d * 100, 1),
            "market_odds": market_odds_draw,
            "market_implied_prob": round(1.0 / market_odds_draw * 100, 1),
            "edge": round((p_d - 1.0 / market_odds_draw) * 100, 2),
            "kelly_fraction": round(kf * 100, 1),
            "recommended_stake_half_kelly": round(kf * 0.5 * 10000),
        })
    if p_b > 1.0 / market_odds_b:
        kf = kelly_fraction(p_b, market_odds_b)
        recommendations.append({
            "side": team_b,
            "type": "1X2",
            "model_prob": round(p_b * 100, 1),
            "market_odds": market_odds_b,
            "market_implied_prob": round(1.0 / market_odds_b * 100, 1),
            "edge": round((p_b - 1.0 / market_odds_b) * 100, 2),
            "kelly_fraction": round(kf * 100, 1),
            "recommended_stake_half_kelly": round(kf * 0.5 * 10000),
        })

    recommendations.sort(key=lambda x: x["edge"], reverse=True)

    return {
        "match": f"{team_a} vs {team_b}",
        "model_probs": {"win_a": round(p_a * 100, 1), "draw": round(p_d * 100, 1), "win_b": round(p_b * 100, 1)},
        "market_odds": {"team_a": market_odds_a, "draw": market_odds_draw, "team_b": market_odds_b},
        "recommendations": recommendations,
        "verdict": "有正期望值投注机会" if recommendations else "无显著价值投注，建议观望",
    }


def get_history(limit=20):
    """获取历史投注记录"""
    log = _load_log()
    return {"total": len(log["history"]), "bank": log["bank"], "history": log["history"][-limit:]}
