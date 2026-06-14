"""
模块C: 动态贝叶斯更新
使用 Gamma-Poisson 共轭先验实现比赛进行中的实时概率更新。
"""
import math
from functools import lru_cache

# ─── Gamma-Poisson 共轭先验 ──────────
# 先验: Gamma(α, β) 其中 α/β = 赛前xG预测值
# 似然: Poisson(λ) — 观测到的进球数
# 后验: Gamma(α + observed_goals, β + time_elapsed / 90)


def gamma_params_from_xg(expected_goals, confidence=5.0):
    """
    从预期进球值构建 Gamma 先验参数。
    confidence 控制先验强度（值越大先验越强）。
    """
    beta = confidence
    alpha = expected_goals * confidence
    return max(0.1, alpha), max(0.1, beta)


def _poisson_pmf(k, lam):
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return (lam ** k) * math.exp(-lam) / math.factorial(k)


def update_live_prob(match_id, current_state):
    """
    动态更新实时比赛概率。

    输入:
      match_id: 比赛标识符
      current_state: {
        "minute": 当前分钟数(0-90),
        "score_a": 球队A当前进球,
        "score_b": 球队B当前进球,
        "pre_match_xg_a": 赛前xG预测(球队A),
        "pre_match_xg_b": 赛前xG预测(球队B),
        "shots_a": 球队A射门数(可选, 默认0),
        "shots_b": 球队B射门数(可选, 默认0),
        "shots_on_target_a": 球队A射正(可选),
        "shots_on_target_b": 球队B射正(可选),
        "red_cards_a": 球队A红牌(可选, 默认0),
        "red_cards_b": 球队B红牌(可选, 默认0),
      }

    输出: {
      "updated_probabilities": {"win_a", "draw", "win_b"},
      "updated_xg": {"team_a", "team_b"},
      "prior_xg": {"team_a", "team_b"},
      "posterior_alpha_beta": {...}
    }
    """
    minute = max(1, current_state.get("minute", 45))
    score_a = current_state.get("score_a", 0)
    score_b = current_state.get("score_b", 0)
    pre_xg_a = float(current_state.get("pre_match_xg_a", 1.3))
    pre_xg_b = float(current_state.get("pre_match_xg_b", 1.3))
    red_a = current_state.get("red_cards_a", 0)
    red_b = current_state.get("red_cards_b", 0)

    # 剩余时间比例
    remaining_ratio = (90 - minute) / 90.0

    # 剩余时间预期进球
    xg_remaining_a = pre_xg_a * remaining_ratio
    xg_remaining_b = pre_xg_b * remaining_ratio

    # 红牌调整（每张红牌降低剩余预期进球15%）
    if red_a > 0:
        xg_remaining_a *= max(0.3, 1.0 - 0.15 * red_a)
    if red_b > 0:
        xg_remaining_b *= max(0.3, 1.0 - 0.15 * red_b)

    # Gamma-Poisson 贝叶斯更新
    alpha_a, beta_a = gamma_params_from_xg(pre_xg_a, confidence=4.0)
    alpha_b, beta_b = gamma_params_from_xg(pre_xg_b, confidence=4.0)

    elapsed_ratio = minute / 90.0
    posterior_alpha_a = alpha_a + score_a
    posterior_beta_a = beta_a + elapsed_ratio
    posterior_alpha_b = alpha_b + score_b
    posterior_beta_b = beta_b + elapsed_ratio

    # 后验期望 = alpha / beta
    posterior_rate_a = posterior_alpha_a / posterior_beta_a if posterior_beta_a > 0 else pre_xg_a
    posterior_rate_b = posterior_alpha_b / posterior_beta_b if posterior_beta_b > 0 else pre_xg_b

    # 当前比分概率（用剩余时间预期进球模拟）
    max_goals = 10
    remaining_goals_needed_a = 0
    remaining_goals_needed_b = 0

    # 球队A要赢：需要A剩余进球 > B剩余进球 + (score_b - score_a)
    # 简化：模拟剩余时间进球分布
    win_a_total, draw_total, win_b_total = 0.0, 0.0, 0.0
    top_remaining = []

    score_diff = score_a - score_b
    for g_a in range(max_goals + 1):
        for g_b in range(max_goals + 1):
            prob = _poisson_pmf(g_a, xg_remaining_a) * _poisson_pmf(g_b, xg_remaining_b)
            final_diff = score_diff + g_a - g_b
            if final_diff > 0:
                win_a_total += prob
            elif final_diff == 0:
                draw_total += prob
            else:
                win_b_total += prob
            top_remaining.append((g_a, g_b, prob))

    # 归一化
    total_prob = win_a_total + draw_total + win_b_total
    if total_prob > 0:
        win_a_total /= total_prob
        draw_total /= total_prob
        win_b_total /= total_prob

    top_remaining.sort(key=lambda x: x[2], reverse=True)

    return {
        "match_id": match_id,
        "current_state": {
            "minute": minute,
            "score": f"{score_a}-{score_b}",
            "score_diff": score_diff,
            "remaining_time": 90 - minute,
            "red_cards": {"team_a": red_a, "team_b": red_b}
        },
        "prior_xg": {"team_a": pre_xg_a, "team_b": pre_xg_b},
        "posterior_params": {
            "team_a": {"alpha": round(posterior_alpha_a, 3), "beta": round(posterior_beta_a, 3), "expected_rate": round(posterior_rate_a, 3)},
            "team_b": {"alpha": round(posterior_alpha_b, 3), "beta": round(posterior_beta_b, 3), "expected_rate": round(posterior_rate_b, 3)}
        },
        "remaining_xg": {"team_a": round(xg_remaining_a, 3), "team_b": round(xg_remaining_b, 3)},
        "updated_probabilities": {
            "win_a": round(win_a_total * 100, 1),
            "draw": round(draw_total * 100, 1),
            "win_b": round(win_b_total * 100, 1)
        },
        "most_likely_remaining": {
            "team_a_goals": top_remaining[0][0] if top_remaining else 0,
            "team_b_goals": top_remaining[0][1] if top_remaining else 0,
            "probability": round(top_remaining[0][2] * 100, 2) if top_remaining else 0
        }
    }


def live_predict_from_match(match_data, pre_match_xg_a=None, pre_match_xg_b=None):
    """
    从 live_score 模块的比赛数据构建 current_state 并更新概率。
    如果未提供 pre_match_xg，则从 Elo 估算。
    """
    import json
    from pathlib import Path

    if pre_match_xg_a is None or pre_match_xg_b is None:
        # 从 Elo 估算
        BASE_DIR = Path(__file__).parent
        DATA_DIR = BASE_DIR / "data"
        with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
            teams = {t["name"]: t for t in json.load(f)["teams"]}

        team_a = match_data.get("team_a", "")
        team_b = match_data.get("team_b", "")
        elo_a = teams.get(team_a, {}).get("elo", 1800)
        elo_b = teams.get(team_b, {}).get("elo", 1800)

        elo_diff = elo_a - elo_b
        base = 1.3
        scale = 0.0022
        pre_match_xg_a = max(0.15, base * math.exp(scale * elo_diff))
        pre_match_xg_b = max(0.15, base * math.exp(-scale * elo_diff))

    minute = 45
    if match_data.get("status") == "finished":
        minute = 90
    elif match_data.get("minute") and match_data["minute"] != "FT":
        try:
            minute = int(match_data["minute"].replace("'", "").replace("+", "").split("+")[0])
        except (ValueError, AttributeError):
            minute = 45

    current_state = {
        "minute": minute,
        "score_a": match_data.get("score_a", 0),
        "score_b": match_data.get("score_b", 0),
        "pre_match_xg_a": pre_match_xg_a,
        "pre_match_xg_b": pre_match_xg_b,
    }

    match_id = match_data.get("match_id", f"{match_data.get('team_a','A')}-{match_data.get('team_b','B')}")
    return update_live_prob(match_id, current_state)


if __name__ == "__main__":
    # 测试：比赛进行到70分钟，比分1-1
    state = {
        "minute": 70,
        "score_a": 1,
        "score_b": 1,
        "pre_match_xg_a": 1.8,
        "pre_match_xg_b": 1.2,
        "red_cards_a": 0,
        "red_cards_b": 1
    }
    result = update_live_prob("TEST-001", state)
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False))
