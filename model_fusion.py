"""
模块G: 模型融合
统一入口，将所有子模型融合：xG模型 + 球员影响 + 天气场地 + 旅途疲劳 + 裁判分析。
"""
import json
import math
import traceback
from pathlib import Path
from functools import lru_cache

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 数据预加载 ──────────────────────
_teams = None


def _load_teams():
    global _teams
    if _teams is None:
        with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
            _teams = {t["name"]: t for t in json.load(f)["teams"]}


# ─── 模型权重配置 ────────────────────
# 可配置的子模型权重
FUSION_WEIGHTS = {
    "base_prediction": 0.35,      # Elo+Poisson基础预测
    "xg_model": 0.20,             # xG回归
    "player_impact": 0.15,        # 球员伤病影响
    "venue_weather": 0.12,        # 天气场地
    "travel_fatigue": 0.10,       # 旅途疲劳
    "referee_analysis": 0.08,     # 裁判偏向
}


def _get_base_prediction(team_a, team_b):
    """获取原始Elo+Poisson预测"""
    try:
        from app import predict_match_poisson
        return predict_match_poisson(team_a, team_b, neutral=True)
    except Exception:
        return None


def _get_xg_prediction(team_a, team_b):
    """获取xG回归预测"""
    try:
        from xg_model import predict_xg, xg_to_probabilities
        xg_result = predict_xg(team_a, team_b)
        prob_result = xg_to_probabilities(xg_result["team_a_xg"], xg_result["team_b_xg"])
        return {
            "xg_a": xg_result["team_a_xg"],
            "xg_b": xg_result["team_b_xg"],
            "r2": xg_result["model_r2"],
            "probabilities": prob_result["probabilities"]
        }
    except Exception:
        return None


def _get_player_impact(team_a, team_b):
    """获取球员影响因子"""
    try:
        from player_impact import compute_player_penalty
        pa = compute_player_penalty(team_a)
        pb = compute_player_penalty(team_b)
        net_impact = pb["penalty"] / 100 - pa["penalty"] / 100  # 正值=team_a占优
        return {
            "team_a": pa,
            "team_b": pb,
            "net_impact": round(net_impact * 100, 1),
            "edge": team_a if net_impact > 0 else (team_b if net_impact < 0 else None)
        }
    except Exception:
        return None


def _get_venue_impact(team_a, team_b, venue):
    """获取天气场地影响"""
    try:
        from venue_weather import get_venue_impact
        return get_venue_impact(team_a, team_b, venue)
    except Exception:
        return None


def _get_travel_impact(team_a, team_b, match_date):
    """获取旅途疲劳影响"""
    try:
        from travel_fatigue import get_both_travel_impact
        return get_both_travel_impact(team_a, team_b, match_date)
    except Exception:
        return None


def _get_referee_impact(team_a, team_b):
    """获取裁判偏向分析"""
    try:
        from referee_analysis import get_referee_for_team_match
        return get_referee_for_team_match(team_a, team_b)
    except Exception:
        return None


def _fuse_probabilities(base_probs, adjustments):
    """
    融合基础概率和调整因子。

    调整因子格式:
    {
      "xg_model": {"prob_shift_a": float, "prob_shift_b": float},  # 百分比偏移
      "player_impact": {"net_impact": float, "factor_a": float, "factor_b": float},
      "venue_weather": {"impact_a": float, "impact_b": float},
      "travel_fatigue": {"net_fatigue": float},
      "referee_analysis": {"lambda_adjustment": float}
    }
    """
    p_win_a = base_probs["win_a"] / 100
    p_draw = base_probs["draw"] / 100
    p_win_b = base_probs["win_b"] / 100

    total_adjustment = 0.0

    # xG模型调整
    if "xg_model" in adjustments:
        xg_adj = adjustments["xg_model"]
        shift = xg_adj.get("prob_shift", 0)
        p_win_a += shift * FUSION_WEIGHTS.get("xg_model", 0.2)
        p_win_b -= shift * FUSION_WEIGHTS.get("xg_model", 0.2)
        total_adjustment += abs(shift) * FUSION_WEIGHTS.get("xg_model", 0.2)

    # 球员影响调整
    if "player_impact" in adjustments:
        pi = adjustments["player_impact"]
        net = pi.get("net_impact", 0) / 100  # 正值=team_a占优
        factor = net * FUSION_WEIGHTS.get("player_impact", 0.15)
        p_win_a += factor
        p_win_b -= factor
        total_adjustment += abs(factor)

    # 场地天气调整
    if "venue_weather" in adjustments:
        vw = adjustments["venue_weather"]
        impact_diff = (vw.get("impact_a", 0) - vw.get("impact_b", 0)) / 100
        factor = impact_diff * FUSION_WEIGHTS.get("venue_weather", 0.12)
        p_win_a += factor
        p_win_b -= factor
        total_adjustment += abs(factor)

    # 旅途疲劳调整
    if "travel_fatigue" in adjustments:
        tf = adjustments["travel_fatigue"]
        net_fatigue = tf.get("net_advantage", 0)  # 正值=team_a占优
        factor = net_fatigue * FUSION_WEIGHTS.get("travel_fatigue", 0.10)
        p_win_a += factor
        p_win_b -= factor
        total_adjustment += abs(factor)

    # 裁判偏向调整
    if "referee_analysis" in adjustments:
        ra = adjustments["referee_analysis"]
        lambda_adj = ra.get("lambda_adjustment", 0)
        # 裁判对两队的xG影响相同，但严哨降低总进球→增加平局概率
        if lambda_adj < -0.01:
            p_draw += abs(lambda_adj) * FUSION_WEIGHTS.get("referee_analysis", 0.08)
            p_draw = min(0.45, p_draw)
        elif lambda_adj > 0.01:
            p_draw -= abs(lambda_adj) * FUSION_WEIGHTS.get("referee_analysis", 0.08)
            p_draw = max(0.15, p_draw)

    # 归一化
    total = p_win_a + p_draw + p_win_b
    if total > 0:
        p_win_a /= total
        p_draw /= total
        p_win_b /= total

    return {
        "win_a": round(max(0.001, p_win_a) * 100, 1),
        "draw": round(max(0.001, p_draw) * 100, 1),
        "win_b": round(max(0.001, p_win_b) * 100, 1)
    }


def fused_predict(team_a, team_b, match_date="2026-06-12", venue=None):
    """
    融合预测 — 所有子模型的统一入口。

    参数:
      team_a: 球队A
      team_b: 球队B
      match_date: 比赛日期
      venue: 比赛城市（如果不传则自动推断）

    返回: {
      "probabilities": {...},
      "base_prediction": {...},
      "decomposition": {...},
      "adjustments": {...},
      "weights_used": {...}
    }
    """
    _load_teams()

    if team_a not in _teams or team_b not in _teams:
        raise ValueError(f"球队不存在: {team_a if team_a not in _teams else team_b}")

    # 自动推断场地
    if venue is None:
        try:
            from venue_weather import GROUP_CITIES, _get_team_group
            group = _get_team_group(team_a)
            if group and group in GROUP_CITIES:
                venue = GROUP_CITIES[group][0]
        except Exception:
            pass

    results = {
        "team_a": team_a,
        "team_b": team_b,
        "match_date": match_date,
        "venue": venue,
        "base_prediction": None,
        "sub_models": {},
        "adjustments": {},
        "decomposition": [],
        "weights_used": FUSION_WEIGHTS,
        "fallback": False
    }

    # 1. 基础预测 (Elo+Poisson)
    base = _get_base_prediction(team_a, team_b)
    if base:
        results["base_prediction"] = base
        results["base_probabilities"] = base["probabilities"]
    else:
        # 硬回退
        from app import predict_match_poisson
        base = predict_match_poisson(team_a, team_b, neutral=True)
        results["base_prediction"] = base
        results["base_probabilities"] = base["probabilities"]
        results["fallback"] = True

    # 2. xG模型
    xg_result = _get_xg_prediction(team_a, team_b)
    if xg_result:
        results["sub_models"]["xg_model"] = xg_result
        # 计算概率偏移
        xg_probs = xg_result["probabilities"]
        base_probs = results["base_probabilities"]
        prob_shift = (xg_probs["win_a"] - base_probs["win_a"]) / 100
        results["adjustments"]["xg_model"] = {
            "xg_a": xg_result["xg_a"],
            "xg_b": xg_result["xg_b"],
            "r2": xg_result["r2"],
            "prob_shift": round(prob_shift, 4),
            "info": f"xG预测: {team_a} {xg_result['xg_a']:.2f} vs {team_b} {xg_result['xg_b']:.2f}"
        }

    # 3. 球员影响
    player_result = _get_player_impact(team_a, team_b)
    if player_result:
        results["sub_models"]["player_impact"] = player_result
        pa = player_result["team_a"]
        pb = player_result["team_b"]
        results["adjustments"]["player_impact"] = {
            "net_impact": player_result["net_impact"],
            "team_a_penalty": pa["penalty"],
            "team_b_penalty": pb["penalty"],
            "factor_a": pa["penalty_factor"],
            "factor_b": pb["penalty_factor"],
            "info": f"{team_a} 球员影响: -{pa['penalty']}% / {team_b}: -{pb['penalty']}%"
        }

    # 4. 场地天气
    if venue:
        venue_result = _get_venue_impact(team_a, team_b, venue)
        if venue_result:
            results["sub_models"]["venue_weather"] = venue_result
            results["adjustments"]["venue_weather"] = {
                "impact_a": venue_result["team_a_impact"],
                "impact_b": venue_result["team_b_impact"],
                "factors": venue_result.get("factors", []),
                "info": f"场地影响: {team_a} {venue_result['team_a_impact']:+.1f}%, {team_b} {venue_result['team_b_impact']:+.1f}%"
            }

    # 5. 旅途疲劳
    travel_result = _get_travel_impact(team_a, team_b, match_date)
    if travel_result:
        results["sub_models"]["travel_fatigue"] = travel_result
        results["adjustments"]["travel_fatigue"] = {
            "net_advantage": travel_result["net_advantage"],
            "team_a_fatigue": travel_result["team_a"]["fatigue_penalty"],
            "team_b_fatigue": travel_result["team_b"]["fatigue_penalty"],
            "edge": travel_result["edge"],
            "info": travel_result["summary"]
        }

    # 6. 裁判分析
    ref_result = _get_referee_impact(team_a, team_b)
    if ref_result and "error" not in ref_result:
        results["sub_models"]["referee_analysis"] = ref_result
        results["adjustments"]["referee_analysis"] = {
            "referee_name": ref_result["referee"]["name"],
            "style": ref_result["referee"]["style"],
            "lambda_adjustment": ref_result["impact"]["lambda_adjustment"],
            "red_card_risk": ref_result["recommendation"]["red_card_risk"],
            "info": ref_result["impact"]["style_impact"]
        }

    # 7. 融合概率
    fused_probs = _fuse_probabilities(results["base_probabilities"], results["adjustments"])
    results["probabilities"] = fused_probs

    # 8. 贡献分解
    base_p = results["base_probabilities"]
    for name, adj in results["adjustments"].items():
        if name == "xg_model":
            shift = adj.get("prob_shift", 0)
            results["decomposition"].append({
                "model": "xG回归模型",
                "weight": FUSION_WEIGHTS["xg_model"],
                "team_a_adjustment": f"{'+' if shift > 0 else ''}{round(shift * 100, 1)}%",
                "description": adj.get("info", "")
            })
        elif name == "player_impact":
            net = adj.get("net_impact", 0)
            results["decomposition"].append({
                "model": "球员伤病影响",
                "weight": FUSION_WEIGHTS["player_impact"],
                "team_a_adjustment": f"{'+' if net > 0 else ''}{round(net, 1)}%",
                "description": adj.get("info", "")
            })
        elif name == "venue_weather":
            diff = adj.get("impact_a", 0) - adj.get("impact_b", 0)
            results["decomposition"].append({
                "model": "天气场地影响",
                "weight": FUSION_WEIGHTS["venue_weather"],
                "team_a_adjustment": f"{'+' if diff > 0 else ''}{round(diff, 1)}%",
                "description": adj.get("info", "")
            })
        elif name == "travel_fatigue":
            net = adj.get("net_advantage", 0)
            results["decomposition"].append({
                "model": "旅途疲劳",
                "weight": FUSION_WEIGHTS["travel_fatigue"],
                "team_a_adjustment": f"{'+' if net > 0 else ''}{round(net * 100, 1)}%",
                "description": adj.get("info", "")
            })
        elif name == "referee_analysis":
            la = adj.get("lambda_adjustment", 0)
            results["decomposition"].append({
                "model": "裁判偏向分析",
                "weight": FUSION_WEIGHTS["referee_analysis"],
                "team_a_adjustment": f"xG调整 {la:+.3f}",
                "description": f"{adj.get('referee_name', '')} ({adj.get('style', '')}) — {adj.get('info', '')}"
            })

    # 对比原模型
    results["comparison"] = {
        "original_win_a": base_p["win_a"],
        "fused_win_a": fused_probs["win_a"],
        "original_draw": base_p["draw"],
        "fused_draw": fused_probs["draw"],
        "original_win_b": base_p["win_b"],
        "fused_win_b": fused_probs["win_b"],
        "change": {
            "win_a": round(fused_probs["win_a"] - base_p["win_a"], 1),
            "draw": round(fused_probs["draw"] - base_p["draw"], 1),
            "win_b": round(fused_probs["win_b"] - base_p["win_b"], 1)
        }
    }

    return results


def simple_fused(team_a, team_b, match_date="2026-06-12", venue=None):
    """简化版融合预测，仅返回核心数据"""
    full = fused_predict(team_a, team_b, match_date, venue)
    base = full.get("base_prediction", {})
    return {
        "team_a": team_a,
        "team_b": team_b,
        "probabilities": full["probabilities"],
        "base_probabilities": full["base_probabilities"],
        "comparison": full["comparison"],
        "decomposition": full["decomposition"],
        "top_scores": base.get("top_scores", []),
        "expected_goals": base.get("expected_goals", {})
    }


if __name__ == "__main__":
    import json
    result = fused_predict("阿根廷", "法国", "2026-06-16", "墨西哥城")
    print(json.dumps(result, indent=2, ensure_ascii=False))
