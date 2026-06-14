"""
AI 赛前简报生成模块 — 基于所有模型数据自动生成自然语言分析简报
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"


def generate_briefing(team_a, team_b):
    """
    基于模型融合预测 + 新闻 + 球员 + 场地 + 疲劳 + 交锋史 的赛前简报
    """
    # 延迟导入
    from app import predict_match_poisson_cached, _odds_data

    # --- 1. 模型融合预测 ---
    try:
        from model_fusion import fused_predict
        fusion = fused_predict(team_a, team_b, "2026-06-14", "亚特兰大")
        p_a = fusion["probabilities"]["win_a"]
        p_d = fusion["probabilities"]["draw"]
        p_b = fusion["probabilities"]["win_b"]
        factors = fusion.get("factors", {})
    except Exception:
        pred = predict_match_poisson_cached(team_a, team_b, neutral=True)
        p_a = pred["probabilities"]["win_a"]
        p_d = pred["probabilities"]["draw"]
        p_b = pred["probabilities"]["win_b"]
        factors = {}

    # --- 2. 新闻情报 ---
    try:
        from news_feed import get_team_news, compute_team_risk
        news_a = get_team_news(team_a)[:3]
        news_b = get_team_news(team_b)[:3]
        risk_a = compute_team_risk(team_a)
        risk_b = compute_team_risk(team_b)
    except Exception:
        news_a = []
        news_b = []
        risk_a = {"risk_level": "LOW", "risk_index": 0}
        risk_b = {"risk_level": "LOW", "risk_index": 0}

    # --- 3. 球员状态 ---
    try:
        from player_impact import get_team_availability
        avail_a = get_team_availability(team_a)
        avail_b = get_team_availability(team_b)
    except Exception:
        avail_a = {"penalty": 0, "injuries": []}
        avail_b = {"penalty": 0, "injuries": []}

    # --- 4. 场地/天气 ---
    venue_info = {"name": "待定", "altitude": 0, "climate": "未知"}
    try:
        from venue_weather import get_venue_impact, VENUES
        # 取第一个匹配的场馆
        for vname, vinfo in VENUES.items():
            venue_info = {"name": vname, **vinfo}
            break
    except Exception:
        pass

    # --- 5. 旅途疲劳 ---
    try:
        from travel_fatigue import get_travel_impact
        fatigue_a = get_travel_impact(team_a, "2026-06-14")
        fatigue_b = get_travel_impact(team_b, "2026-06-14")
    except Exception:
        fatigue_a = {"fatigue_penalty": 0}
        fatigue_b = {"fatigue_penalty": 0}

    # --- 6. 交锋历史 ---
    h2h_text = "暂无交锋记录"
    try:
        with open(DATA_DIR / "historical_matches.json", encoding="utf-8") as f:
            hist = json.load(f)
        matches = [
            m for m in hist.get("matches", [])
            if (m["team_a"] == team_a and m["team_b"] == team_b) or (m["team_a"] == team_b and m["team_b"] == team_a)
        ]
        if matches:
            lines = []
            for m in matches[-5:]:
                if m["team_a"] == team_a:
                    lines.append(f"{m['tournament'] or m.get('stage', '')} {m['date']}: {m['team_a']} {m['score_a']}-{m['score_b']} {m['team_b']}")
                else:
                    lines.append(f"{m['tournament'] or m.get('stage', '')} {m['date']}: {m['team_a']} {m['score_a']}-{m['score_b']} {m['team_b']}")
            h2h_text = "\n".join(lines)
    except Exception:
        pass

    # --- 7. 盘口数据 ---
    odds_str = "暂无实时赔率"
    if _odds_data and "asian_handicap_sample" in _odds_data:
        match_key = f"{team_a} vs {team_b}"
        if match_key in _odds_data["asian_handicap_sample"]:
            ah = _odds_data["asian_handicap_sample"][match_key]
            odds_str = f"亚盘 {ah.get('handicap', 'N/A')} (主 {ah.get('odds_home', '?')} / 客 {ah.get('odds_away', '?')})"

    # --- 8. 凯利推荐 ---
    try:
        from betting_tracker import get_bet_recommendation
        rec = get_bet_recommendation(team_a, team_b)
        recommendation = rec.get("verdict", "建议观望")
    except Exception:
        recommendation = "无法生成推荐"

    # --- 9. 伤病汇总 ---
    injuries_a = ", ".join(i["name"] for i in avail_a.get("injuries", [])) or "无"
    injuries_b = ", ".join(i["name"] for i in avail_b.get("injuries", [])) or "无"

    # --- 10. 生成简报 ---
    briefing = f"""
【{team_a} vs {team_b} 赛前简报】

📊 模型预测：{team_a}胜 {p_a}% | 平 {p_d}% | {team_b}胜 {p_b}%

🏟 场地：{venue_info['name']} ({venue_info['altitude']}m, {venue_info['climate']})

🩺 {team_a} 伤病：{injuries_a}
🩺 {team_b} 伤病：{injuries_b}

⚠️ {team_a} 风险等级：{risk_a.get('risk_level', 'LOW')} (分数 {risk_a.get('risk_index', 0):.1f})
⚠️ {team_b} 风险等级：{risk_b.get('risk_level', 'LOW')} (分数 {risk_b.get('risk_index', 0):.1f})

✈️ {team_a} 旅途疲劳：{fatigue_a.get('fatigue_penalty', 0):.1%}
✈️ {team_b} 旅途疲劳：{fatigue_b.get('fatigue_penalty', 0):.1%}

📈 市场赔率：{odds_str}

🎯 模型推荐：{recommendation}

📝 交锋史：
{h2h_text}

💡 关键看点：
- {_key_insight(team_a, team_b, p_a, p_b, risk_a, risk_b, avail_a, avail_b)}

📅 生成时间：2026-06-12
"""
    return {
        "match": f"{team_a} vs {team_b}",
        "briefing_text": briefing.strip(),
        "raw_data": {
            "probabilities": {"win_a": p_a, "draw": p_d, "win_b": p_b},
            "venue": venue_info,
            "injuries": {team_a: injuries_a, team_b: injuries_b},
            "risks": {team_a: risk_a, team_b: risk_b},
            "odds": odds_str,
            "recommendation": recommendation,
            "h2h": h2h_text,
        },
        "factors": factors,
    }


def _key_insight(team_a, team_b, p_a, p_b, risk_a, risk_b, avail_a, avail_b):
    """生成关键看点"""
    points = []

    if p_a > 55:
        points.append(f"{team_a}明显占优，赛前预测胜率超55%")
    elif p_b > 55:
        points.append(f"{team_b}明显占优，赛前预测胜率超55%")
    else:
        points.append("两队势均力敌，胜负难料")

    if risk_a.get("risk_level") in ("HIGH", "CRITICAL"):
        points.append(f"{team_a}伤病风险较高，可能影响战力")
    if risk_b.get("risk_level") in ("HIGH", "CRITICAL"):
        points.append(f"{team_b}伤病风险较高，可能影响战力")

    if avail_a.get("penalty", 0) > 0.1:
        points.append(f"{team_a}因伤病损失 {avail_a['penalty']*100:.0f}% 战力")
    if avail_b.get("penalty", 0) > 0.1:
        points.append(f"{team_b}因伤病损失 {avail_b['penalty']*100:.0f}% 战力")

    return "\n- ".join(points) if points else "无特殊看点"
