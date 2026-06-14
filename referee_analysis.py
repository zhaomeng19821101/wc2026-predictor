"""
模块F: 裁判偏向分析
预置世界杯裁判数据，分析裁判风格对比赛的影响。
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 裁判数据 ────────────────────────
REFEREES = [
    {
        "name": "马齐尼亚克", "nationality": "波兰", "style": "strict",
        "avg_cards": 4.2, "avg_yellows": 3.8, "avg_reds": 0.4,
        "home_win_pct": 0.45, "penalties_per_game": 0.3,
        "experience": "2018/2022世界杯, 2022世界杯决赛主裁"
    },
    {
        "name": "奥萨托", "nationality": "意大利", "style": "lenient",
        "avg_cards": 2.8, "avg_yellows": 2.6, "avg_reds": 0.2,
        "home_win_pct": 0.52, "penalties_per_game": 0.25,
        "experience": "2020欧洲杯决赛, 2022世界杯"
    },
    {
        "name": "泰勒", "nationality": "英格兰", "style": "balanced",
        "avg_cards": 3.5, "avg_yellows": 3.2, "avg_reds": 0.3,
        "home_win_pct": 0.48, "penalties_per_game": 0.28,
        "experience": "2022世界杯, 欧冠"
    },
    {
        "name": "文契奇", "nationality": "斯洛文尼亚", "style": "balanced",
        "avg_cards": 3.3, "avg_yellows": 3.0, "avg_reds": 0.3,
        "home_win_pct": 0.47, "penalties_per_game": 0.22,
        "experience": "2022世界杯, 欧战"
    },
    {
        "name": "拉奥斯", "nationality": "西班牙", "style": "strict",
        "avg_cards": 5.1, "avg_yellows": 4.6, "avg_reds": 0.5,
        "home_win_pct": 0.46, "penalties_per_game": 0.35,
        "experience": "2022世界杯, 西甲"
    },
    {
        "name": "图尔平", "nationality": "法国", "style": "balanced",
        "avg_cards": 3.2, "avg_yellows": 2.9, "avg_reds": 0.3,
        "home_win_pct": 0.50, "penalties_per_game": 0.20,
        "experience": "2022世界杯, 欧冠"
    },
    {
        "name": "马德利", "nationality": "英格兰", "style": "lenient",
        "avg_cards": 2.5, "avg_yellows": 2.4, "avg_reds": 0.1,
        "home_win_pct": 0.51, "penalties_per_game": 0.15,
        "experience": "英超, 欧冠"
    },
    {
        "name": "马奎斯", "nationality": "墨西哥", "style": "balanced",
        "avg_cards": 3.6, "avg_yellows": 3.3, "avg_reds": 0.3,
        "home_win_pct": 0.49, "penalties_per_game": 0.30,
        "experience": "2022世界杯, 中北美"
    },
    {
        "name": "巴顿", "nationality": "美国", "style": "lenient",
        "avg_cards": 2.2, "avg_yellows": 2.1, "avg_reds": 0.1,
        "home_win_pct": 0.54, "penalties_per_game": 0.18,
        "experience": "2022世界杯, MLS"
    },
    {
        "name": "埃尔法斯", "nationality": "摩洛哥", "style": "strict",
        "avg_cards": 4.5, "avg_yellows": 4.0, "avg_reds": 0.5,
        "home_win_pct": 0.44, "penalties_per_game": 0.32,
        "experience": "2022世界杯, 非洲杯"
    },
    {
        "name": "山下良美", "nationality": "日本", "style": "balanced",
        "avg_cards": 3.0, "avg_yellows": 2.8, "avg_reds": 0.2,
        "home_win_pct": 0.48, "penalties_per_game": 0.22,
        "experience": "2022世界杯 (首位女裁判), J联赛"
    },
    {
        "name": "弗拉帕尔", "nationality": "法国", "style": "balanced",
        "avg_cards": 3.1, "avg_yellows": 2.9, "avg_reds": 0.2,
        "home_win_pct": 0.49, "penalties_per_game": 0.24,
        "experience": "2022世界杯 (女裁判), 法甲"
    },
]


# ─── 裁判分配（小组赛阶段） ──────────
# 模拟裁判分配：每个小组分配一名裁判
GROUP_REFEREE_ASSIGNMENTS = {
    "A": "马齐尼亚克",
    "B": "奥萨托",
    "C": "泰勒",
    "D": "文契奇",
    "E": "拉奥斯",
    "F": "图尔平",
    "G": "马德利",
    "H": "马奎斯",
    "I": "巴顿",
    "J": "埃尔法斯",
    "K": "山下良美",
    "L": "弗拉帕尔",
}


def _get_team_group(team_name):
    with open(DATA_DIR / "groups.json", encoding="utf-8") as f:
        groups = json.load(f)["groups"]
    for g, teams in groups.items():
        if team_name in teams:
            return g
    return None


def get_referee(referee_name):
    """根据姓名获取裁判完整信息"""
    for r in REFEREES:
        if r["name"] == referee_name:
            return r
    return None


def get_referee_for_match(match_id_or_group):
    """获取一场比赛的主裁判"""
    # 尝试作为组名
    if match_id_or_group in GROUP_REFEREE_ASSIGNMENTS:
        ref_name = GROUP_REFEREE_ASSIGNMENTS[match_id_or_group]
        return get_referee(ref_name)
    # 尝试从 match_id 提取组
    parts = match_id_or_group.split("-")
    team_a = parts[0] if len(parts) > 0 else ""
    group = _get_team_group(team_a)
    if group and group in GROUP_REFEREE_ASSIGNMENTS:
        return get_referee(GROUP_REFEREE_ASSIGNMENTS[group])
    return None


def analyze_referee_impact(referee_name, team_a, team_b):
    """
    分析裁判对特定比赛的影响。

    返回裁判风格调整因子：
    - red_card_adjustment: 红牌概率调整
    - offensive_bias: 进攻偏向
    - defensive_bias: 防守偏向
    """
    ref = get_referee(referee_name)
    if not ref:
        return {"referee": referee_name, "error": "裁判数据不可用"}

    style = ref["style"]
    avg_cards = ref["avg_cards"]
    avg_reds = ref["avg_reds"]

    # 基准红牌概率 ~0.15/场（Poisson参数）
    base_red_prob = 0.15
    red_adjustment = (avg_reds - 0.3) / 0.3 * 0.5  # 标准化到 ±50% 范围
    red_adjustment = max(-0.5, min(0.5, red_adjustment))

    # 进攻/防守偏向
    offensive_bias = 0.0
    defensive_bias = 0.0

    if style == "strict" and avg_cards > 4:
        # 严哨：偏防守型球队，减少预期进球
        offensive_bias = -0.03
        defensive_bias = 0.03
        style_impact = "严哨，红牌风险高，偏防守型球队。预期进球略微下降，比赛可能更谨慎。"
    elif style == "lenient" and avg_cards < 3:
        # 宽哨：偏进攻型球队
        offensive_bias = 0.03
        defensive_bias = -0.03
        style_impact = "宽哨，犯规容忍度高，偏进攻型球队。预期进球略微上升，比赛节奏更快。"
    else:
        style_impact = "平衡哨，无明显偏向。比赛走势取决于球队实力。"

    # 红牌修正 -> 泊松 λ 调整
    # red_card_adjustment 影响进球期望
    lambda_adjustment_a = -red_adjustment * 0.3
    lambda_adjustment_b = -red_adjustment * 0.3

    return {
        "referee": {
            "name": referee_name,
            "nationality": ref["nationality"],
            "style": style,
            "avg_cards_per_game": avg_cards,
            "avg_reds_per_game": avg_reds,
            "experience": ref["experience"]
        },
        "impact": {
            "red_card_adjustment": round(red_adjustment, 3),
            "offensive_bias": round(offensive_bias, 3),
            "defensive_bias": round(defensive_bias, 3),
            "lambda_adjustment": round(lambda_adjustment_a, 4),
            "style_impact": style_impact
        },
        "recommendation": {
            "adjust_poisson_lambda": round(lambda_adjustment_a, 4),
            "expected_goal_change_pct": round(lambda_adjustment_a * 100, 1),
            "red_card_risk": "HIGH" if red_adjustment > 0.3 else ("MEDIUM" if red_adjustment > 0.1 else "LOW")
        }
    }


def get_all_referees():
    """返回所有裁判列表"""
    return REFEREES


def get_referee_for_team_match(team_a, team_b):
    """自动为两队匹配裁判（按小组赛分配）"""
    group = _get_team_group(team_a)
    if group and group in GROUP_REFEREE_ASSIGNMENTS:
        ref_name = GROUP_REFEREE_ASSIGNMENTS[group]
        return analyze_referee_impact(ref_name, team_a, team_b)
    return {"error": "无法确定裁判分配"}


if __name__ == "__main__":
    print("=== 马齐尼亚克 (A组) ===")
    result = analyze_referee_impact("马齐尼亚克", "墨西哥", "韩国")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    print("\n=== 奥萨托 (B组) ===")
    result2 = analyze_referee_impact("奥萨托", "加拿大", "波黑")
    print(json.dumps(result2, indent=2, ensure_ascii=False))

    print("\n=== 拉奥斯 (E组) ===")
    result3 = analyze_referee_impact("拉奥斯", "德国", "科特迪瓦")
    print(json.dumps(result3, indent=2, ensure_ascii=False))
