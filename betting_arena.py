"""
betting_arena.py — 模拟投注擂台
多人虚拟投注竞技场 + 3 个 AI 自动选手
"""
import json
import os
import math
import random
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

ARENA_PATH = os.path.join(DATA_DIR, "arena.json")


def _init_default():
    return {
        "players": {
            "玩家A": {"bank": 10000, "history": [], "roi": 0.0, "auto": False},
            "AI 2026世界超大杯": {"bank": 10000, "history": [], "roi": 0.0, "auto": True},
            "AI保守策略": {"bank": 10000, "history": [], "roi": 0.0, "auto": True},
            "AI激进策略": {"bank": 10000, "history": [], "roi": 0.0, "auto": True}
        },
        "ai_logs": [],
        "settings": {
            "starting_bank": 10000,
            "min_stake": 100,
            "max_stake": 5000
        }
    }


def _load():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(ARENA_PATH):
        with open(ARENA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 补齐默认字段
        defaults = _init_default()
        for pk, pv in defaults["players"].items():
            if pk not in data.get("players", {}):
                data.setdefault("players", {})[pk] = pv
            else:
                for k in ["history", "roi"]:
                    if k not in data["players"][pk]:
                        data["players"][pk][k] = pv[k]
        if "ai_logs" not in data:
            data["ai_logs"] = []
        if "settings" not in data:
            data["settings"] = defaults["settings"]
        return data
    return _init_default()


def _save(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    data["updated_at"] = datetime.now().isoformat()
    with open(ARENA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _calc_roi(player_data):
    """计算 ROI"""
    settled = [b for b in player_data.get("history", []) if b.get("settled")]
    total_staked = sum(b.get("stake", 0) for b in player_data["history"])
    total_returned = sum(b.get("payout", 0) for b in settled)
    total_staked += sum(b.get("stake", 0) for b in player_data["history"] if not b.get("settled"))
    if total_staked > 0:
        return round((total_returned - total_staked) / total_staked * 100, 2)
    return 0.0


# ─── 玩家管理 ─────────────────────────────


def add_player(name):
    """新玩家入场（10000 虚拟资金）"""
    data = _load()
    if name in data["players"]:
        return {"status": "error", "message": f"玩家 {name} 已存在"}
    data["players"][name] = {
        "bank": data["settings"]["starting_bank"],
        "history": [],
        "roi": 0.0,
        "auto": False
    }
    _save(data)
    return {"status": "ok", "player": name, "bank": data["settings"]["starting_bank"]}


# ─── 投注 ──────────────────────────────────


def place_arena_bet(player, team_a, team_b, bet_type, stake, odds, pick=None):
    """
    擂台投注

    参数:
      player: 玩家名称
      team_a, team_b: 对阵双方
      bet_type: "1X2" / "asian_handicap" / "over_under"
      stake: 投注金额
      odds: 赔率
      pick: 投注选择（1X2: win_a/draw/win_b, asian: team_a/team_b + line, over_under: over/under + line）
    """
    data = _load()
    if player not in data["players"]:
        return {"status": "error", "message": f"玩家 {player} 不存在，请先加入擂台"}

    p = data["players"][player]
    stake = float(stake)

    min_s = data["settings"]["min_stake"]
    max_s = data["settings"]["max_stake"]
    if stake < min_s:
        return {"status": "error", "message": f"最低投注 {min_s}"}
    if stake > max_s:
        return {"status": "error", "message": f"最高投注 {max_s}"}
    if stake > p["bank"]:
        return {"status": "error", "message": f"资金不足（余额 {p['bank']}）"}

    p["bank"] -= stake

    bet_id = f"arena_{player}_{len(p['history'])+1}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    bet_entry = {
        "bet_id": bet_id,
        "team_a": team_a,
        "team_b": team_b,
        "bet_type": bet_type,
        "pick": pick,
        "stake": stake,
        "odds": float(odds),
        "settled": False,
        "placed_at": datetime.now().isoformat(),
        "match_date": datetime.now().strftime("%Y-%m-%d")
    }
    p["history"].append(bet_entry)
    p["roi"] = _calc_roi(p)
    _save(data)

    return {
        "status": "ok",
        "player": player,
        "bet_id": bet_id,
        "stake": stake,
        "bank_remaining": p["bank"]
    }


def settle_arena_match(team_a, team_b, score_a, score_b, match_date=None):
    """
    结算比赛 — 对所有玩家该场比赛的持仓自动结算

    参数:
      team_a, team_b: 对阵双方
      score_a, score_b: 最终比分
    """
    data = _load()
    match_date = match_date or datetime.now().strftime("%Y-%m-%d")
    total_settled = 0
    total_payout = 0

    for player_name, p in data["players"].items():
        for bet in p["history"]:
            if bet.get("settled"):
                continue
            if bet.get("team_a") != team_a or bet.get("team_b") != team_b:
                continue

            won = False
            score_diff = score_a - score_b

            if bet["bet_type"] == "1X2":
                pick = bet.get("pick", "")
                if pick == "win_a" and score_a > score_b:
                    won = True
                elif pick == "draw" and score_a == score_b:
                    won = True
                elif pick == "win_b" and score_b > score_a:
                    won = True

            elif bet["bet_type"] == "asian_handicap":
                # 简化亚洲盘口结算
                line = float(bet.get("line", 0))
                pick = bet.get("pick", "")
                effective_diff = score_diff
                if pick == team_a:
                    effective_diff += line
                elif pick == team_b:
                    effective_diff -= line
                else:
                    effective_diff = 0
                if effective_diff > 0 and pick == team_a:
                    won = True
                elif effective_diff < 0 and pick == team_b:
                    won = True

            elif bet["bet_type"] == "over_under":
                line = float(bet.get("line", 2.5))
                total_goals = score_a + score_b
                pick = bet.get("pick", "")
                if pick == "over" and total_goals > line:
                    won = True
                elif pick == "under" and total_goals < line:
                    won = True

            payout = bet["stake"] * bet["odds"] if won else 0
            bet["settled"] = True
            bet["settled_at"] = datetime.now().isoformat()
            bet["won"] = won
            bet["payout"] = payout
            bet["actual_score"] = {"a": score_a, "b": score_b}
            p["bank"] += payout
            total_settled += 1
            total_payout += payout

        p["roi"] = _calc_roi(p)

    _save(data)
    return {
        "status": "ok",
        "match": f"{team_a} {score_a}-{score_b} {team_b}",
        "players_affected": total_settled,
        "total_payout": round(total_payout, 2)
    }


# ─── 排名/历史 ─────────────────────────────


def get_arena_ranking():
    """实时排名（按资金降序）"""
    data = _load()
    ranking = []
    for name, p in data["players"].items():
        settled = [b for b in p["history"] if b.get("settled")]
        won_count = sum(1 for b in settled if b.get("won"))
        ranking.append({
            "name": name,
            "bank": round(p["bank"], 2),
            "roi": p.get("roi", 0.0),
            "total_bets": len(p["history"]),
            "settled": len(settled),
            "wins": won_count,
            "win_rate": round(won_count / max(len(settled), 1) * 100, 1),
            "auto": p.get("auto", False),
            "bank_change": round((p["bank"] - 10000) / 10000 * 100, 2)
        })
    ranking.sort(key=lambda x: -x["bank"])
    return {
        "ranking": ranking,
        "total_players": len(ranking),
        "updated_at": data.get("updated_at")
    }


def get_player_history(player, limit=50):
    """玩家历史投注记录"""
    data = _load()
    if player not in data["players"]:
        return {"status": "error", "message": f"玩家 {player} 不存在"}
    p = data["players"][player]
    settled = [b for b in p["history"] if b.get("settled")]
    return {
        "player": player,
        "bank": p["bank"],
        "roi": p["roi"],
        "total_bets": len(p["history"]),
        "settled": len(settled),
        "wins": sum(1 for b in settled if b.get("won")),
        "history": p["history"][-limit:]
    }


# ─── AI 自动投注 ──────────────────────────


def _kelly_fraction(model_prob, odds):
    """凯利公式：f = (b*p - q) / b"""
    b = odds - 1
    if b <= 0:
        return 0
    f = (b * model_prob - (1 - model_prob)) / b
    return max(0, f)


def auto_bet_ais(match_id=None, team_a=None, team_b=None, match_date=None, venue=None):
    """
    AI 自动投注 — 3 个 AI 选手各按策略自动下注

    如果未指定对阵，则从今日赛程中自动选择。
    """
    data = _load()

    # 如果未指定对阵，从赛程中获取
    if not team_a or not team_b:
        try:
            from live_score import get_full_schedule
            schedule = get_full_schedule()
            today = datetime.now().strftime("%Y-%m-%d")
            upcoming = [
                m for m in schedule
                if m.get("date", "") == today and m.get("status") == "upcoming"
            ]
            if not upcoming:
                return {"status": "error", "message": "今日无 upcoming 比赛"}
            m = upcoming[0]
            team_a, team_b = m["team_a"], m["team_b"]
            match_id = m["match_id"]
            venue = m.get("venue")
            match_date = m["date"]
        except Exception as e:
            return {"status": "error", "message": f"获取赛程失败: {e}"}

    match_date = match_date or datetime.now().strftime("%Y-%m-%d")

    # 获取模型预测概率
    try:
        from model_fusion import fused_predict
        pred = fused_predict(team_a, team_b, match_date=match_date, venue=venue)
        probs = pred.get("probabilities", {})
        p_a = probs.get("win_a", 33) / 100
        p_d = probs.get("draw", 25) / 100
        p_b = probs.get("win_b", 42) / 100
    except Exception:
        from app import predict_match_poisson
        base = predict_match_poisson(team_a, team_b, neutral=True)
        bp = base.get("probabilities", {})
        p_a = bp.get("win_a", 33) / 100
        p_d = bp.get("draw", 25) / 100
        p_b = bp.get("win_b", 42) / 100

    # 获取市场赔率
    try:
        from betting_tracker import get_bet_recommendation
        rec = get_bet_recommendation(team_a, team_b)
        market = rec.get("market_odds", {})
        odds_a = market.get("team_a", 2.8)
        odds_b = market.get("team_b", 2.5)
        odds_draw = market.get("draw", 3.2)
    except Exception:
        odds_a = round(1.0 / (p_a + 0.05), 2)
        odds_draw = round(1.0 / (p_d + 0.05), 2)
        odds_b = round(1.0 / (p_b + 0.05), 2)

    logs = []
    ais = ["AI 2026世界超大杯", "AI保守策略", "AI激进策略"]

    for ai_name in ais:
        if ai_name not in data["players"]:
            continue
        p = data["players"][ai_name]
        bank = p["bank"]
        if bank < data["settings"]["min_stake"]:
            logs.append({"ai": ai_name, "action": "skip", "reason": "资金不足"})
            continue

        # 确定投注方向和赔率
        bets_info = [
            ("win_a", team_a, p_a, odds_a),
            ("draw", "平局", p_d, odds_draw),
            ("win_b", team_b, p_b, odds_b),
        ]

        if ai_name == "AI 2026世界超大杯":
            # 凯利公式，选 kelly 最大的方向
            best = None
            best_kf = 0
            for pick, side, prob, odds in bets_info:
                kf = _kelly_fraction(prob, odds)
                if kf > best_kf:
                    best_kf = kf
                    best = (pick, side, prob, odds)
            if best and best_kf > 0:
                stake = min(best_kf * bank, bank * 0.25, float(data["settings"]["max_stake"]))
                stake = max(stake, float(data["settings"]["min_stake"]))
                result = place_arena_bet(ai_name, team_a, team_b, "1X2", stake, best[3], pick=best[0])
                logs.append({"ai": ai_name, "action": "bet", "strategy": f"凯利 {best_kf*100:.1f}%", "details": result})
            else:
                logs.append({"ai": ai_name, "action": "skip", "reason": "无正期望值"})

        elif ai_name == "AI保守策略":
            # 只下注概率 > 55%，每次 5% 资金
            best = None
            for pick, side, prob, odds in bets_info:
                if prob > 0.55:
                    best = (pick, side, prob, odds)
                    break
            if best:
                stake = min(bank * 0.05, float(data["settings"]["max_stake"]))
                stake = max(stake, float(data["settings"]["min_stake"]))
                result = place_arena_bet(ai_name, team_a, team_b, "1X2", stake, best[3], pick=best[0])
                logs.append({"ai": ai_name, "action": "bet", "strategy": f"概率>{best[2]*100:.1f}% 投5%", "details": result})
            else:
                logs.append({"ai": ai_name, "action": "skip", "reason": "无 >55% 概率选项"})

        elif ai_name == "AI激进策略":
            # 凯利 × 1.5，偏好高赔率冷门
            candidates = []
            for pick, side, prob, odds in bets_info:
                kf = _kelly_fraction(prob, odds) * 1.5
                # 偏好高赔率：odds 越高，额外加分
                bonus = (odds - 2.0) * 0.1
                score = kf + max(0, bonus)
                candidates.append((pick, side, prob, odds, score, kf))
            candidates.sort(key=lambda x: -x[4])
            best = candidates[0]
            if best[5] > 0:  # kelly > 0
                stake = min(best[5] * 1.3 * bank, bank * 0.3, float(data["settings"]["max_stake"]))
                stake = max(stake, float(data["settings"]["min_stake"]))
                result = place_arena_bet(ai_name, team_a, team_b, "1X2", stake, best[3], pick=best[0])
                logs.append({"ai": ai_name, "action": "bet", "strategy": f"激进凯利 {best[5]*100:.1f}%x1.3", "details": result})
            else:
                logs.append({"ai": ai_name, "action": "skip", "reason": "无正期望值"})

        p["roi"] = _calc_roi(p)

    # AI 日志
    data["ai_logs"].append({
        "match_id": match_id or f"{team_a}-{team_b}",
        "team_a": team_a,
        "team_b": team_b,
        "match_date": match_date,
        "timestamp": datetime.now().isoformat(),
        "actions": logs
    })
    # 只保留最近 50 条
    if len(data["ai_logs"]) > 50:
        data["ai_logs"] = data["ai_logs"][-50:]

    _save(data)

    return {
        "status": "ok",
        "match": f"{team_a} vs {team_b}",
        "match_date": match_date,
        "probabilities": {
            "win_a": round(p_a * 100, 1),
            "draw": round(p_d * 100, 1),
            "win_b": round(p_b * 100, 1)
        },
        "ai_actions": logs
    }


def get_ai_logs(limit=10):
    """AI 自动投注日志（最新 N 条）"""
    data = _load()
    logs = data.get("ai_logs", [])
    return {
        "total": len(logs),
        "latest": logs[-limit:]
    }


if __name__ == "__main__":
    print("=== 擂台排名 ===")
    print(json.dumps(get_arena_ranking(), indent=2, ensure_ascii=False))
    print("\n=== AI 自动投注测试 ===")
    r = auto_bet_ais(team_a="阿根廷", team_b="法国", match_date="2026-06-16", venue="墨西哥城")
    print(json.dumps(r, indent=2, ensure_ascii=False))
