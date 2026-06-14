"""
模块D: 天气/场地影响
16个比赛城市/场馆信息及场地适应度分析。
"""
import math

# ─── 场馆数据 ────────────────────────
VENUES = {
    "墨西哥城": {
        "altitude": 2240, "climate": "高原", "avg_temp_june": 18,
        "stadium": "阿兹特克球场", "capacity": 87523,
        "country": "墨西哥", "timezone": "UTC-6"
    },
    "瓜达拉哈拉": {
        "altitude": 1566, "climate": "高原", "avg_temp_june": 23,
        "stadium": "阿克伦球场", "capacity": 48071,
        "country": "墨西哥", "timezone": "UTC-6"
    },
    "蒙特雷": {
        "altitude": 540, "climate": "炎热", "avg_temp_june": 28,
        "stadium": "BBVA球场", "capacity": 53500,
        "country": "墨西哥", "timezone": "UTC-6"
    },
    "多伦多": {
        "altitude": 76, "climate": "温和", "avg_temp_june": 20,
        "stadium": "BMO球场", "capacity": 30000,
        "country": "加拿大", "timezone": "UTC-5"
    },
    "温哥华": {
        "altitude": 0, "climate": "温和", "avg_temp_june": 17,
        "stadium": "BC Place", "capacity": 54500,
        "country": "加拿大", "timezone": "UTC-8"
    },
    "亚特兰大": {
        "altitude": 320, "climate": "湿热", "avg_temp_june": 29,
        "stadium": "梅赛德斯-奔驰球场", "capacity": 71000,
        "country": "美国", "timezone": "UTC-5"
    },
    "迈阿密": {
        "altitude": 2, "climate": "湿热", "avg_temp_june": 31,
        "stadium": "硬石球场", "capacity": 65326,
        "country": "美国", "timezone": "UTC-5"
    },
    "洛杉矶": {
        "altitude": 71, "climate": "干燥", "avg_temp_june": 22,
        "stadium": "SoFi球场", "capacity": 70240,
        "country": "美国", "timezone": "UTC-8"
    },
    "纽约": {
        "altitude": 10, "climate": "温和", "avg_temp_june": 24,
        "stadium": "大都会人寿球场", "capacity": 82500,
        "country": "美国", "timezone": "UTC-5"
    },
    "达拉斯": {
        "altitude": 131, "climate": "炎热", "avg_temp_june": 32,
        "stadium": "AT&T球场", "capacity": 80000,
        "country": "美国", "timezone": "UTC-6"
    },
    "休斯顿": {
        "altitude": 13, "climate": "湿热", "avg_temp_june": 30,
        "stadium": "NRG球场", "capacity": 72220,
        "country": "美国", "timezone": "UTC-6"
    },
    "西雅图": {
        "altitude": 53, "climate": "温和", "avg_temp_june": 18,
        "stadium": "流明球场", "capacity": 68740,
        "country": "美国", "timezone": "UTC-8"
    },
    "旧金山": {
        "altitude": 16, "climate": "温和", "avg_temp_june": 16,
        "stadium": "李维斯球场", "capacity": 68500,
        "country": "美国", "timezone": "UTC-8"
    },
    "堪萨斯城": {
        "altitude": 277, "climate": "炎热", "avg_temp_june": 27,
        "stadium": "箭头球场", "capacity": 76416,
        "country": "美国", "timezone": "UTC-6"
    },
    "费城": {
        "altitude": 12, "climate": "温和", "avg_temp_june": 24,
        "stadium": "林肯金融球场", "capacity": 69596,
        "country": "美国", "timezone": "UTC-5"
    },
    "波士顿": {
        "altitude": 14, "climate": "温和", "avg_temp_june": 22,
        "stadium": "吉列球场", "capacity": 65878,
        "country": "美国", "timezone": "UTC-5"
    },
}

# ─── 球队主场比赛城市（小组赛） ────────
# 简化：球队国家和主场城市之间尽量就近分配
TEAM_HOME_MATCHES = {
    "墨西哥": ["墨西哥城", "瓜达拉哈拉", "蒙特雷"],
    "美国": ["洛杉矶", "纽约", "西雅图"],
    "加拿大": ["多伦多", "温哥华", "亚特兰大"],
}

# 欧洲球队不适应湿热
EUROPE_TEAMS = [
    "法国", "西班牙", "英格兰", "德国", "荷兰", "葡萄牙", "比利时",
    "克罗地亚", "瑞士", "奥地利", "瑞典", "苏格兰", "挪威", "土耳其",
    "捷克", "波黑", "丹麦", "塞尔维亚", "威尔士", "波兰", "乌克兰",
    "意大利", "匈牙利", "罗马尼亚", "斯洛文尼亚", "斯洛伐克", "希腊", "爱尔兰"
]

# 南美球队适应高原
SOUTH_AMERICA_TEAMS = [
    "巴西", "阿根廷", "乌拉圭", "哥伦比亚", "厄瓜多尔", "巴拉圭", "智利", "秘鲁", "玻利维亚", "委内瑞拉"
]


def get_venue_info(venue_name):
    """获取场馆信息"""
    return VENUES.get(venue_name)


def get_all_venues():
    """返回所有场馆列表"""
    return [
        {
            "name": name,
            "city": name,
            "country": v["country"],
            "stadium": v["stadium"],
            "altitude": v["altitude"],
            "climate": v["climate"],
            "avg_temp_june": v["avg_temp_june"],
            "capacity": v["capacity"],
            "timezone": v["timezone"]
        }
        for name, v in VENUES.items()
    ]


def get_venue_impact(team_a, team_b, venue):
    """
    计算双方在特定场地的适应度影响。

    返回: {
        "venue": str,
        "team_a_impact": float (百分比偏移),
        "team_b_impact": float,
        "factors": [...]
    }
    """
    v = VENUES.get(venue)
    if not v:
        return {"venue": venue, "team_a_impact": 0, "team_b_impact": 0, "factors": ["场馆数据不可用"]}

    factors = []
    impact_a = 0.0
    impact_b = 0.0

    altitude = v["altitude"]
    climate = v["climate"]
    temp = v["avg_temp_june"]
    country = v["country"]

    # 1. 高原影响 (海拔 > 1500m)
    if altitude > 1500:
        is_host_a = team_a in TEAM_HOME_MATCHES.get(country, []) or team_a == country
        is_host_b = team_b in TEAM_HOME_MATCHES.get(country, []) or team_b == country
        is_sa_a = team_a in SOUTH_AMERICA_TEAMS
        is_sa_b = team_b in SOUTH_AMERICA_TEAMS

        if is_host_a or is_sa_a:
            factors.append(f"高原主场优势: {team_a}+8% (海拔{altitude}m)")
            impact_a += 8.0
        else:
            factors.append(f"客队高原劣势: {team_a}-5% (海拔{altitude}m)")
            impact_a -= 5.0

        if is_host_b or is_sa_b:
            factors.append(f"高原主场优势: {team_b}+8% (海拔{altitude}m)")
            impact_b += 8.0
        else:
            factors.append(f"客队高原劣势: {team_b}-5% (海拔{altitude}m)")
            impact_b -= 5.0

    # 2. 极端温度
    if temp > 30:
        is_nordic_a = team_a in ["挪威", "瑞典", "芬兰", "冰岛", "丹麦", "苏格兰", "爱尔兰"]
        is_nordic_b = team_b in ["挪威", "瑞典", "芬兰", "冰岛", "丹麦", "苏格兰", "爱尔兰"]
        if is_nordic_a:
            factors.append(f"极端高温不适: {team_a} (北欧球队, {temp}°C)")
            impact_a -= 3.0
        if is_nordic_b:
            factors.append(f"极端高温不适: {team_b} (北欧球队, {temp}°C)")
            impact_b -= 3.0

        # 热带/中东球队适应高温
        hot_adapted = ["埃及", "沙特阿拉伯", "卡塔尔", "伊拉克", "约旦", "伊朗", "摩洛哥", "突尼斯",
                        "阿尔及利亚", "加纳", "塞内加尔", "科特迪瓦", "民主刚果", "尼日利亚", "喀麦隆"]
        if team_a in hot_adapted:
            impact_a += 2.0
        if team_b in hot_adapted:
            impact_b += 2.0

    if temp < 5:
        hot_teams = ["巴西", "阿根廷", "哥伦比亚", "厄瓜多尔", "巴拉圭", "墨西哥",
                      "埃及", "沙特阿拉伯", "卡塔尔", "伊拉克", "约旦", "伊朗",
                      "塞内加尔", "科特迪瓦", "加纳", "民主刚果", "阿尔及利亚", "突尼斯",
                      "南非", "摩洛哥", "海地", "巴拿马", "库拉索", "佛得角"]
        if team_a in hot_teams:
            factors.append(f"低温不适: {team_a} ({temp}°C)")
            impact_a -= 3.0
        if team_b in hot_teams:
            factors.append(f"低温不适: {team_b} ({temp}°C)")
            impact_b -= 3.0

    # 3. 湿热天气对欧洲球队的影响
    if climate in ("湿热",):
        is_eu_a = team_a in EUROPE_TEAMS
        is_eu_b = team_b in EUROPE_TEAMS
        if is_eu_a:
            factors.append(f"湿热天气不适: {team_a} (欧洲球队)")
            impact_a -= 4.0
        if is_eu_b:
            factors.append(f"湿热天气不适: {team_b} (欧洲球队)")
            impact_b -= 4.0

    # 4. 主场国家优势
    if country == team_a or (team_a in TEAM_HOME_MATCHES.get(country, [])):
        impact_a += 5.0
        factors.append(f"主场优势: {team_a} ({country}) +5%")
    if country == team_b or (team_b in TEAM_HOME_MATCHES.get(country, [])):
        impact_b += 5.0
        factors.append(f"主场优势: {team_b} ({country}) +5%")

    # 5. 干燥气候
    if climate == "干燥":
        is_eu_wet_a = team_a in ["英格兰", "荷兰", "比利时", "德国", "瑞士", "奥地利", "苏格兰", "爱尔兰", "丹麦", "挪威", "瑞典"]
        is_eu_wet_b = team_b in ["英格兰", "荷兰", "比利时", "德国", "瑞士", "奥地利", "苏格兰", "爱尔兰", "丹麦", "挪威", "瑞典"]
        if is_eu_wet_a:
            impact_a -= 2.0
            factors.append(f"干燥气候不适: {team_a}")
        if is_eu_wet_b:
            impact_b -= 2.0
            factors.append(f"干燥气候不适: {team_b}")

    return {
        "venue": venue,
        "venue_info": {
            "altitude": altitude,
            "climate": climate,
            "avg_temp": temp,
            "stadium": v["stadium"],
            "country": country
        },
        "team_a_impact": round(impact_a, 1),
        "team_b_impact": round(impact_b, 1),
        "factors": factors if factors else ["无明显场地影响"],
        "summary": f"{team_a}: {'+' if impact_a >= 0 else ''}{impact_a}% / {team_b}: {'+' if impact_b >= 0 else ''}{impact_b}%"
    }


if __name__ == "__main__":
    print("=== 墨西哥城 ===")
    result = get_venue_impact("墨西哥", "挪威", "墨西哥城")
    for f in result["factors"]:
        print(f"  {f}")
    print(f"  {result['summary']}")

    print("\n=== 迈阿密 ===")
    result2 = get_venue_impact("法国", "巴西", "迈阿密")
    for f in result2["factors"]:
        print(f"  {f}")
    print(f"  {result2['summary']}")

    print("\n=== 达拉斯 ===")
    result3 = get_venue_impact("英格兰", "加纳", "达拉斯")
    for f in result3["factors"]:
        print(f"  {f}")
    print(f"  {result3['summary']}")
