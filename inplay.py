"""
In-play real-time win/draw/loss update.
比赛中实时胜平负更新。

原理：赛前 predict_match_poisson 给出双方 90 分钟期望进球 h_lambda/a_lambda。
把进球看作 90 分钟上的齐次泊松过程——已进行 t 分钟后，剩余时间 (90-t)/90，
各队剩余进球 ~ Poisson(lambda * 剩余比例)。当前比分 (gh, ga) 加上各自剩余
进球（独立卷积）得终场比分分布，聚合成胜/平/负。

铁律（与赛前可证伪性隔离）：
- 只读调用 predict_match_poisson，绝不改模型、绝不写 disk；
- 这是赛前引擎在"当前比分+剩余时间"上的条件化使用；
- 仅用于看板"正在比赛"的实时展示，与赛前冻结预测物理分离。
"""
from __future__ import annotations
import re
import numpy as np
from scipy.stats import poisson

MAX_REM = 10          # 每队剩余进球枚举上限（11x11 终场组合）
FULL = 90.0           # 常规时间（缩放分母）


def parse_minute(clock: str | None = None, period: int | None = None) -> int:
    """解析时钟字符串 → 整数分钟。
    "67'"→67；"90'+7'"→90（封顶）；"45'+2'"→45；"HT"→45；空/赛前→0。
    """
    if clock:
        s = str(clock).strip().strip("'")
        m = re.match(r"(\d+)", s)
        if m:
            return min(95, int(m.group(1)))
        if "HT" in s.upper():
            return 45
    return 45 if period == 2 else 0


def remaining_fraction(minute: float) -> float:
    """剩余时间占比，夹紧 [0,1]。补时(>90)→0。"""
    return min(1.0, max(0.0, (FULL - minute) / FULL))


def _tail_pmf(lam: float) -> np.ndarray:
    """0..MAX_REM 的泊松分布，尾部概率并入最后一格保证归一。"""
    ks = np.arange(MAX_REM + 1)
    p = poisson.pmf(ks, lam)
    p[-1] += max(0.0, 1.0 - p.sum())
    return p


def win_draw_loss(xg_home: float, xg_away: float,
                  gh: int, ga: int, minute: float,
                  neutral: bool = True) -> dict:
    """从当前比分 (gh-ga) 与已进行 minute 分钟，估计终场胜平负。

    参数：
    - xg_home, xg_away: 赛前 predict_match_poisson 返回的 90 分钟预期进球
    - gh, ga: 当前比分（主队进球, 客队进球）
    - minute: 已进行分钟数（含补时）
    - neutral: 是否中立场

    返回 {p_home, p_draw, p_away, t_rem, lam_h, lam_a, exp_final_h, exp_final_a}
    p_* 是终场（含已进球）主胜/平/客胜概率。
    """
    t_rem = remaining_fraction(minute)
    lh = xg_home * t_rem
    la = xg_away * t_rem

    ph = _tail_pmf(lh)
    pa = _tail_pmf(la)

    p_home = p_draw = p_away = 0.0

    for x in range(MAX_REM + 1):
        if ph[x] == 0.0:
            continue
        for y in range(MAX_REM + 1):
            p = ph[x] * pa[y]
            fh, fa = gh + x, ga + y
            if fh > fa:
                p_home += p
            elif fh < fa:
                p_away += p
            else:
                p_draw += p

    s = p_home + p_draw + p_away or 1.0
    return {
        "p_home": round(p_home / s * 100, 2),
        "p_draw": round(p_draw / s * 100, 2),
        "p_away": round(p_away / s * 100, 2),
        "t_rem": round(t_rem, 4),
        "lam_h": round(float(xg_home), 3),
        "lam_a": round(float(xg_away), 3),
        "exp_final_h": round(gh + lh, 2),
        "exp_final_a": round(ga + la, 2),
    }
