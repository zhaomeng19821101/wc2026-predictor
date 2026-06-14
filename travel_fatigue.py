"""
模块E: 旅途疲劳建模
计算飞行距离、休息天数和跨时区数对球队的疲劳影响。
"""
import math
import json
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 城市坐标（纬度, 经度） ──────────
CITY_COORDS = {
    "墨西哥城": (19.43, -99.13),
    "瓜达拉哈拉": (20.67, -103.35),
    "蒙特雷": (25.67, -100.31),
    "多伦多": (43.65, -79.38),
    "温哥华": (49.25, -123.12),
    "亚特兰大": (33.75, -84.39),
    "迈阿密": (25.77, -80.19),
    "洛杉矶": (34.05, -118.24),
    "纽约": (40.71, -74.01),
    "达拉斯": (32.78, -96.80),
    "休斯顿": (29.76, -95.36),
    "西雅图": (47.61, -122.33),
    "旧金山": (37.77, -122.42),
    "堪萨斯城": (39.10, -94.58),
    "费城": (39.95, -75.17),
    "波士顿": (42.36, -71.06),
}

# ─── 小组赛赛程：每队三场小组赛城市 ──
# 简化分配：按组分配
GROUP_CITIES = {
    "A": ["墨西哥城", "瓜达拉哈拉", "蒙特雷"],
    "B": ["多伦多", "温哥华", "西雅图"],
    "C": ["迈阿密", "亚特兰大", "纽约"],
    "D": ["洛杉矶", "旧金山", "达拉斯"],
    "E": ["休斯顿", "堪萨斯城", "费城"],
    "F": ["波士顿", "多伦多", "纽约"],
    "G": ["墨西哥城", "达拉斯", "亚特兰大"],
    "H": ["洛杉矶", "温哥华", "旧金山"],
    "I": ["迈阿密", "休斯顿", "纽约"],
    "J": ["墨西哥城", "费城", "波士顿"],
    "K": ["多伦多", "堪萨斯城", "西雅图"],
    "L": ["亚特兰大", "洛杉矶", "达拉斯"],
}

# ─── 时区数据 ────────────────────────
CITY_TIMEZONES = {
    "墨西哥城": -6, "瓜达拉哈拉": -6, "蒙特雷": -6,
    "多伦多": -5, "温哥华": -8, "亚特兰大": -5,
    "迈阿密": -5, "洛杉矶": -8, "纽约": -5,
    "达拉斯": -6, "休斯顿": -6, "西雅图": -8,
    "旧金山": -8, "堪萨斯城": -6, "费城": -5, "波士顿": -5,
}


def _haversine(lat1, lon1, lat2, lon2):
    """大圆距离（km）"""
    R = 6371.0
    lat1_r = math.radians(lat1)
    lon1_r = math.radians(lon1)
    lat2_r = math.radians(lat2)
    lon2_r = math.radians(lon2)

    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _get_team_group(team_name):
    """获取球队所在小组"""
    with open(DATA_DIR / "groups.json", encoding="utf-8") as f:
        groups = json.load(f)["groups"]
    for g, teams in groups.items():
        if team_name in teams:
            return g
    return None


def _get_team_cities(team_name):
    """获取球队小组赛三场比赛所在城市（按赛程顺序）"""
    group = _get_team_group(team_name)
    if not group:
        return []
    return GROUP_CITIES.get(group, [])


def get_travel_impact(team, match_date):
    """
    计算旅途疲劳对球队的衰减影响。

    参数:
      team: 球队名
      match_date: 比赛日期字符串 "2026-06-15" 或 datetime

    返回: {
      "fatigue_penalty": float (elo衰减值),
      "fatigue_factor": float (0~1乘数),
      "details": {...}
    }
    """
    cities = _get_team_cities(team)
    if not cities:
        return {"fatigue_penalty": 0, "fatigue_factor": 1.0, "details": "球队未找到", "cities": []}

    # 解析比赛日期
    if isinstance(match_date, str):
        try:
            match_dt = datetime.strptime(match_date, "%Y-%m-%d")
        except ValueError:
            match_dt = datetime(2026, 6, 12)
    else:
        match_dt = match_date

    # 赛事基准日期（6月12日揭幕战）
    base_date = datetime(2026, 6, 12)

    # 计算旅途（简化：小组赛每3-4天一场）
    # 假设赛程日：D1=6月12, D2=6月16, D3=6月20, D4=6月24, D5=6月28 ...
    match_day_index = (match_dt - base_date).days

    # 确定这是第几场比赛（按日期推断）
    if match_day_index < 5:
        match_num = 1
    elif match_day_index < 9:
        match_num = 2
    else:
        match_num = 3

    if match_num > len(cities):
        match_num = len(cities)

    # 前面各城之间的旅途
    total_distance = 0
    timezone_changes = 0
    rest_days = 4  # 默认休息天数

    for i in range(match_num):
        if i == 0:
            # 首战：从"虚拟基地"（取第一个城市）出发，飞行距离为0
            current_city = cities[0]
            continue
        prev_city = cities[i - 1]
        curr_city = cities[i]
        if prev_city == curr_city:
            continue

        prev_coord = CITY_COORDS.get(prev_city)
        curr_coord = CITY_COORDS.get(curr_city)
        if prev_coord and curr_coord:
            dist = _haversine(*prev_coord, *curr_coord)
            total_distance += dist

        # 时区变化
        tz_prev = CITY_TIMEZONES.get(prev_city, -5)
        tz_curr = CITY_TIMEZONES.get(curr_city, -5)
        timezone_changes += abs(tz_curr - tz_prev)

        # 休息天数递减（后期比赛间隔更短）
        if match_num == 2:
            rest_days = 4 - i
        elif match_num == 3:
            rest_days = 3 - i

    # 疲劳公式: fatigue_penalty = 0.02 * ln(飞行距离km + 1) - 0.01 * 休息天数 + 0.01 * 时区数
    distance_component = 0.02 * math.log(total_distance + 1)
    rest_component = -0.01 * max(rest_days, 1)
    tz_component = 0.01 * timezone_changes

    raw_fatigue = distance_component + rest_component + tz_component
    fatigue_penalty = max(0, raw_fatigue)

    # 衰减系数
    fatigue_factor = 1.0 - min(0.15, fatigue_penalty)

    return {
        "team": team,
        "match_number": match_num,
        "cumulative_distance_km": round(total_distance, 0),
        "timezone_changes": timezone_changes,
        "rest_days": max(rest_days, 1),
        "fatigue_penalty": round(fatigue_penalty, 4),
        "fatigue_factor": round(fatigue_factor, 4),
        "elo_adjustment": round(-fatigue_penalty * 200, 1),
        "details": {
            "distance_component": round(distance_component, 4),
            "rest_component": round(rest_component, 4),
            "timezone_component": round(tz_component, 4),
        },
        "cities_played": cities[:match_num]
    }


def get_both_travel_impact(team_a, team_b, match_date):
    """获取两队旅途疲劳对比"""
    impact_a = get_travel_impact(team_a, match_date)
    impact_b = get_travel_impact(team_b, match_date)

    net_advantage = impact_b["fatigue_penalty"] - impact_a["fatigue_penalty"]
    edge_team = team_a if net_advantage > 0 else (team_b if net_advantage < 0 else None)

    return {
        "team_a": impact_a,
        "team_b": impact_b,
        "net_advantage": round(net_advantage, 4),
        "edge": edge_team,
        "summary": f"{team_a}疲劳{impact_a['fatigue_penalty']:.3f} vs {team_b}疲劳{impact_b['fatigue_penalty']:.3f}" +
                   (f" → {edge_team}占优" if edge_team else " → 持平")
    }


if __name__ == "__main__":
    print("=== 韩国 (A组) - 6月12日 ===")
    print(get_travel_impact("韩国", "2026-06-12"))

    print("\n=== 墨西哥 (A组) - 6月20日 (第三场) ===")
    print(get_travel_impact("墨西哥", "2026-06-20"))

    print("\n=== 英格兰 (L组) - 6月24日 ===")
    print(get_travel_impact("英格兰", "2026-06-24"))

    print("\n=== 两队对比 ===")
    print(get_both_travel_impact("巴西", "海地", "2026-06-20"))
