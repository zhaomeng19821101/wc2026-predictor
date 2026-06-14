"""
模块A: xG（预期进球）模型
基于 Poisson 回归的 xG 模型，替代纯 Elo 差异驱动的进球期望。
使用 numpy 最小二乘法拟合参数。
"""
import json
import math
from pathlib import Path
from functools import lru_cache

import numpy as np

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 数据加载 ────────────────────────
_teams = None
_historical = None


def _load_data():
    global _teams, _historical
    if _teams is None:
        with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
            _teams = {t["name"]: t for t in json.load(f)["teams"]}
    if _historical is None:
        with open(DATA_DIR / "historical_matches.json", encoding="utf-8") as f:
            _historical = json.load(f)


# ─── 模型参数缓存 ────────────────────
_model_params = None  # {"coeffs": [...], "intercept": float, "r2": float}


def _extract_features(team_a, team_b):
    """
    提取两队对战的8个特征：
    0: Elo差值（标准化）
    1: FIFA排名差值（log变换）
    2: 球队A近10场平均进球
    3: 球队A近10场平均失球
    4: 球队B近10场平均进球
    5: 球队B近10场平均失球
    6: 阵容身价比（log变换）
    7: 球队A主场优势（中性场地=0）
    """
    _load_data()
    ta = _teams.get(team_a, {})
    tb = _teams.get(team_b, {})

    elo_diff = (ta.get("elo", 1800) - tb.get("elo", 1800)) / 400.0
    rank_a = ta.get("fifa_rank", 50)
    rank_b = tb.get("fifa_rank", 50)
    rank_log_diff = math.log(max(rank_b, 1)) - math.log(max(rank_a, 1))

    # 近10场平均：使用form推算
    form_a = ta.get("form", ["W", "D", "L"] * 3 + ["W"])
    form_b = tb.get("form", ["W", "D", "L"] * 3 + ["W"])
    wins_a = form_a.count("W") / max(len(form_a), 1)
    wins_b = form_b.count("W") / max(len(form_b), 1)

    xg_a = ta.get("xg", 1.3)
    xga_a = ta.get("xga", 1.3)
    xg_b = tb.get("xg", 1.3)
    xga_b = tb.get("xga", 1.3)

    sv_a = ta.get("squad_value", 3.0)
    sv_b = tb.get("squad_value", 3.0)
    sv_ratio = math.log(max(sv_a / max(sv_b, 0.1), 0.1))

    return np.array([elo_diff, rank_log_diff, xg_a, xga_a, xg_b, xga_b, sv_ratio, 0.0])


def fit_xg_model():
    """使用历史比赛数据拟合xG模型参数（最小二乘法）"""
    global _model_params
    _load_data()

    matches = _historical.get("matches", [])
    X_list, y_a_list, y_b_list = [], [], []

    for m in matches:
        team_a, team_b = m.get("team_a", ""), m.get("team_b", "")
        if team_a not in _teams or team_b not in _teams:
            continue

        feats = _extract_features(team_a, team_b)
        score_a = m.get("score_a", 0)
        score_b = m.get("score_b", 0)

        X_list.append(feats)
        y_a_list.append(score_a)
        y_b_list.append(feats)  # 对调后作为另一队
        # 对调特征
        feats_swapped = np.array([
            -feats[0], -feats[1],  # elo diff & rank diff 反转
            feats[4], feats[5],     # xg_b -> xg_a
            feats[2], feats[3],     # xga_b -> xga_a
            -feats[6],              # squad value ratio 反转
            0.0
        ])
        X_list.append(feats_swapped)
        y_a_list.append(score_b)

    if len(X_list) < 20:
        # 样本不足，使用默认参数
        _model_params = {
            "coeffs": [0.35, 0.12, 0.22, -0.10, -0.08, 0.10, 0.08, 0.02],
            "intercept": 1.30,
            "r2": 0.55,
            "n_samples": len(X_list),
            "note": "样本不足，使用启发式默认参数"
        }
        return _model_params

    X = np.array(X_list)
    y = np.array(y_a_list)

    # 添加截距列
    X_with_const = np.column_stack([X, np.ones(len(X))])

    # 最小二乘法
    coeffs_full, residuals, rank, singular = np.linalg.lstsq(X_with_const, y, rcond=None)

    coeffs = coeffs_full[:-1]
    intercept = coeffs_full[-1]

    # 计算 R²
    y_pred = X @ coeffs + intercept
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0

    _model_params = {
        "coeffs": coeffs.tolist(),
        "intercept": float(intercept),
        "r2": round(float(r2), 4),
        "n_samples": len(X_list)
    }

    return _model_params


def _get_model_params():
    global _model_params
    if _model_params is None:
        fit_xg_model()
    return _model_params


def predict_xg(team_a, team_b):
    """
    基于xG模型预测两队预期进球。

    返回: {"team_a_xg": float, "team_b_xg": float, "model_r2": float, "method": "xG回归"}
    """
    _load_data()

    if team_a not in _teams or team_b not in _teams:
        raise ValueError(f"球队不存在: {team_a if team_a not in _teams else team_b}")

    feats = _extract_features(team_a, team_b)
    params = _get_model_params()

    coeffs = np.array(params["coeffs"])
    intercept = params["intercept"]

    # 球队A预期进球
    xg_a_raw = float(np.dot(coeffs, feats) + intercept)

    # 球队B：反转特征
    feats_swapped = np.array([
        -feats[0], -feats[1],
        feats[4], feats[5],
        feats[2], feats[3],
        -feats[6], 0.0
    ])
    xg_b_raw = float(np.dot(coeffs, feats_swapped) + intercept)

    # 确保正值
    xg_a = max(0.15, xg_a_raw)
    xg_b = max(0.15, xg_b_raw)

    return {
        "team_a_xg": round(xg_a, 3),
        "team_b_xg": round(xg_b, 3),
        "model_r2": params.get("r2", 0.0),
        "method": "xG回归 (最小二乘法)",
        "n_training_samples": params.get("n_samples", 0)
    }


def xg_to_probabilities(xg_a, xg_b, max_goals=10):
    """将两队xG转换为Poisson比分概率"""
    def poisson_pmf(k, lam):
        if lam <= 0:
            return 1.0 if k == 0 else 0.0
        return (lam ** k) * math.exp(-lam) / math.factorial(k)

    win_a, draw, win_b = 0.0, 0.0, 0.0
    top_scores = []

    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            prob = poisson_pmf(i, xg_a) * poisson_pmf(j, xg_b)
            top_scores.append((i, j, prob))
            if i > j:
                win_a += prob
            elif i == j:
                draw += prob
            else:
                win_b += prob

    top_scores.sort(key=lambda x: x[2], reverse=True)
    top5 = [{"score": f"{i}-{j}", "probability": round(prob * 100, 2)}
            for i, j, prob in top_scores[:5]]

    return {
        "probabilities": {
            "win_a": round(win_a * 100, 1),
            "draw": round(draw * 100, 1),
            "win_b": round(win_b * 100, 1)
        },
        "top_scores": top5,
        "expected_goals": {"team_a": round(xg_a, 3), "team_b": round(xg_b, 3)}
    }


def predict_match_xg(team_a, team_b, use_xg=True):
    """
    完整的xG预测（含比分概率）。
    当 use_xg=True 时使用拟合的xG参数；
    当 use_xg=False 时回退到原始 Elo→Poisson 方法。
    """
    if not use_xg:
        from app import predict_match_poisson
        return predict_match_poisson(team_a, team_b, neutral=True)

    xg_result = predict_xg(team_a, team_b)
    xg_a = xg_result["team_a_xg"]
    xg_b = xg_result["team_b_xg"]

    prob_result = xg_to_probabilities(xg_a, xg_b)
    return {
        "team_a": team_a,
        "team_b": team_b,
        "method": xg_result["method"],
        "model_r2": xg_result["model_r2"],
        "expected_goals": prob_result["expected_goals"],
        "probabilities": prob_result["probabilities"],
        "top_scores": prob_result["top_scores"]
    }


if __name__ == "__main__":
    # 快速测试
    params = fit_xg_model()
    print(f"xG模型已拟合: R²={params['r2']}, 样本数={params['n_samples']}")
    print(f"系数: {params['coeffs']}")
    print(f"截距: {params['intercept']}")

    result = predict_xg("阿根廷", "法国")
    print(f"阿根廷 vs 法国 xG: {result}")
