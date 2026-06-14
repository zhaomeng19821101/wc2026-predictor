"""
模块B: 球员影响因子
基于 news_feed.json 中伤病/阵容新闻，自动量化球员缺席影响。
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# ─── 核心球员定义（48支球队） ────────
CORE_PLAYERS = {
    "阿根廷": [
        {"name": "梅西", "impact": 98, "position": "前锋"},
        {"name": "塔利亚菲科", "impact": 35, "position": "后卫"},
        {"name": "巴列尔迪", "impact": 25, "position": "后卫"},
        {"name": "恩佐·费尔南德斯", "impact": 65, "position": "中场"},
        {"name": "大马丁", "impact": 70, "position": "门将"},
    ],
    "法国": [
        {"name": "姆巴佩", "impact": 95, "position": "前锋"},
        {"name": "萨利巴", "impact": 55, "position": "后卫"},
        {"name": "楚阿梅尼", "impact": 50, "position": "中场"},
        {"name": "登贝莱", "impact": 45, "position": "前锋"},
    ],
    "西班牙": [
        {"name": "亚马尔", "impact": 70, "position": "前锋"},
        {"name": "罗德里", "impact": 92, "position": "中场"},
        {"name": "佩德里", "impact": 60, "position": "中场"},
        {"name": "尼科·威廉姆斯", "impact": 55, "position": "前锋"},
    ],
    "英格兰": [
        {"name": "凯恩", "impact": 80, "position": "前锋"},
        {"name": "贝林厄姆", "impact": 88, "position": "中场"},
        {"name": "福登", "impact": 65, "position": "前锋"},
        {"name": "赖斯", "impact": 55, "position": "中场"},
    ],
    "巴西": [
        {"name": "内马尔", "impact": 82, "position": "前锋"},
        {"name": "维尼修斯", "impact": 85, "position": "前锋"},
        {"name": "韦斯利", "impact": 25, "position": "后卫"},
        {"name": "阿利松", "impact": 60, "position": "门将"},
    ],
    "葡萄牙": [
        {"name": "C罗", "impact": 85, "position": "前锋"},
        {"name": "布鲁诺·费尔南德斯", "impact": 78, "position": "中场"},
        {"name": "鲁本·迪亚斯", "impact": 60, "position": "后卫"},
        {"name": "拉斐尔·莱昂", "impact": 55, "position": "前锋"},
    ],
    "荷兰": [
        {"name": "廷贝尔", "impact": 45, "position": "后卫"},
        {"name": "范戴克", "impact": 72, "position": "后卫"},
        {"name": "德容", "impact": 65, "position": "中场"},
        {"name": "加克波", "impact": 55, "position": "前锋"},
    ],
    "德国": [
        {"name": "穆西亚拉", "impact": 82, "position": "中场"},
        {"name": "维尔茨", "impact": 75, "position": "中场"},
        {"name": "卡尔", "impact": 20, "position": "中场"},
        {"name": "哈弗茨", "impact": 50, "position": "前锋"},
    ],
    "挪威": [
        {"name": "哈兰德", "impact": 92, "position": "前锋"},
        {"name": "厄德高", "impact": 75, "position": "中场"},
        {"name": "索尔洛特", "impact": 40, "position": "前锋"},
    ],
    "日本": [
        {"name": "远藤航", "impact": 45, "position": "中场"},
        {"name": "三笘薰", "impact": 75, "position": "前锋"},
        {"name": "久保建英", "impact": 65, "position": "中场"},
        {"name": "板仓滉", "impact": 40, "position": "后卫"},
    ],
    "摩洛哥": [
        {"name": "阿什拉夫", "impact": 70, "position": "后卫"},
        {"name": "阿布德", "impact": 35, "position": "前锋"},
        {"name": "马兹拉维", "impact": 35, "position": "后卫"},
        {"name": "齐耶赫", "impact": 55, "position": "前锋"},
    ],
    "加拿大": [
        {"name": "阿方索·戴维斯", "impact": 78, "position": "后卫"},
        {"name": "乔纳森·戴维", "impact": 60, "position": "前锋"},
        {"name": "布坎南", "impact": 25, "position": "中场"},
    ],
    "比利时": [
        {"name": "德布劳内", "impact": 90, "position": "中场"},
        {"name": "卢卡库", "impact": 65, "position": "前锋"},
        {"name": "库尔图瓦", "impact": 70, "position": "门将"},
        {"name": "多库", "impact": 45, "position": "前锋"},
    ],
    "克罗地亚": [
        {"name": "莫德里奇", "impact": 72, "position": "中场"},
        {"name": "格瓦迪奥尔", "impact": 55, "position": "后卫"},
        {"name": "科瓦契奇", "impact": 40, "position": "中场"},
    ],
    "乌拉圭": [
        {"name": "巴尔韦德", "impact": 78, "position": "中场"},
        {"name": "努涅斯", "impact": 55, "position": "前锋"},
        {"name": "阿劳霍", "impact": 50, "position": "后卫"},
    ],
    "哥伦比亚": [
        {"name": "路易斯·迪亚斯", "impact": 72, "position": "前锋"},
        {"name": "哈梅斯·罗德里格斯", "impact": 55, "position": "中场"},
        {"name": "杜兰", "impact": 35, "position": "前锋"},
    ],
    "美国": [
        {"name": "普利西奇", "impact": 70, "position": "前锋"},
        {"name": "麦肯尼", "impact": 40, "position": "中场"},
        {"name": "雷纳", "impact": 38, "position": "中场"},
    ],
    "墨西哥": [
        {"name": "劳尔·希门尼斯", "impact": 50, "position": "前锋"},
        {"name": "洛萨诺", "impact": 45, "position": "前锋"},
        {"name": "奥乔亚", "impact": 40, "position": "门将"},
    ],
    "塞内加尔": [
        {"name": "马内", "impact": 75, "position": "前锋"},
        {"name": "库利巴利", "impact": 50, "position": "后卫"},
        {"name": "门迪", "impact": 45, "position": "门将"},
    ],
    "瑞士": [
        {"name": "阿坎吉", "impact": 48, "position": "后卫"},
        {"name": "扎卡", "impact": 50, "position": "中场"},
        {"name": "沙奇里", "impact": 35, "position": "前锋"},
    ],
    "韩国": [
        {"name": "孙兴慜", "impact": 78, "position": "前锋"},
        {"name": "金玟哉", "impact": 55, "position": "后卫"},
        {"name": "李刚仁", "impact": 45, "position": "中场"},
    ],
    "土耳其": [
        {"name": "恰尔汗奥卢", "impact": 58, "position": "中场"},
        {"name": "居莱尔", "impact": 42, "position": "中场"},
        {"name": "伊尔迪兹", "impact": 35, "position": "前锋"},
    ],
    "厄瓜多尔": [
        {"name": "凯塞多", "impact": 60, "position": "中场"},
        {"name": "埃斯图皮尼安", "impact": 35, "position": "后卫"},
    ],
    "瑞典": [
        {"name": "伊萨克", "impact": 65, "position": "前锋"},
        {"name": "库卢塞夫斯基", "impact": 52, "position": "前锋"},
        {"name": "约克雷斯", "impact": 40, "position": "前锋"},
    ],
    "埃及": [
        {"name": "萨拉赫", "impact": 85, "position": "前锋"},
        {"name": "马尔穆什", "impact": 55, "position": "前锋"},
    ],
    "科特迪瓦": [
        {"name": "阿莱", "impact": 40, "position": "前锋"},
        {"name": "凯西", "impact": 42, "position": "中场"},
        {"name": "阿丁格拉", "impact": 30, "position": "前锋"},
    ],
    "奥地利": [
        {"name": "萨比策", "impact": 42, "position": "中场"},
        {"name": "莱默尔", "impact": 35, "position": "中场"},
        {"name": "阿瑙托维奇", "impact": 28, "position": "前锋"},
    ],
    "巴拉圭": [
        {"name": "阿尔米隆", "impact": 48, "position": "前锋"},
        {"name": "恩西索", "impact": 42, "position": "前锋"},
    ],
    "苏格兰": [
        {"name": "罗伯逊", "impact": 45, "position": "后卫"},
        {"name": "麦克托米奈", "impact": 40, "position": "中场"},
        {"name": "麦金", "impact": 35, "position": "中场"},
    ],
    "伊朗": [
        {"name": "塔雷米", "impact": 48, "position": "前锋"},
        {"name": "阿兹蒙", "impact": 40, "position": "前锋"},
    ],
    "阿尔及利亚": [
        {"name": "马赫雷斯", "impact": 52, "position": "前锋"},
        {"name": "本纳赛尔", "impact": 30, "position": "中场"},
    ],
    "澳大利亚": [
        {"name": "苏塔", "impact": 25, "position": "后卫"},
        {"name": "古德温", "impact": 25, "position": "前锋"},
        {"name": "瑞安", "impact": 22, "position": "门将"},
    ],
    "捷克": [
        {"name": "希克", "impact": 48, "position": "前锋"},
        {"name": "绍切克", "impact": 42, "position": "中场"},
        {"name": "曹法尔", "impact": 28, "position": "后卫"},
    ],
    "波黑": [
        {"name": "哲科", "impact": 45, "position": "前锋"},
        {"name": "皮亚尼奇", "impact": 30, "position": "中场"},
    ],
    "加纳": [
        {"name": "库杜斯", "impact": 55, "position": "中场"},
        {"name": "托马斯", "impact": 48, "position": "中场"},
    ],
    "伊拉克": [
        {"name": "阿里", "impact": 25, "position": "前锋"},
        {"name": "侯赛因", "impact": 20, "position": "中场"},
    ],
    "乌兹别克斯坦": [
        {"name": "肖穆罗多夫", "impact": 28, "position": "前锋"},
        {"name": "马沙里波夫", "impact": 22, "position": "中场"},
    ],
    "民主刚果": [
        {"name": "巴坎布", "impact": 35, "position": "前锋"},
        {"name": "姆本巴", "impact": 28, "position": "后卫"},
    ],
    "南非": [
        {"name": "福斯特", "impact": 28, "position": "前锋"},
        {"name": "塔乌", "impact": 25, "position": "前锋"},
    ],
    "沙特阿拉伯": [
        {"name": "多萨里", "impact": 32, "position": "前锋"},
        {"name": "布赖坎", "impact": 22, "position": "前锋"},
    ],
    "巴拿马": [
        {"name": "法哈多", "impact": 22, "position": "前锋"},
        {"name": "巴尔塞纳斯", "impact": 18, "position": "中场"},
    ],
    "卡塔尔": [
        {"name": "阿菲夫", "impact": 30, "position": "前锋"},
        {"name": "海多斯", "impact": 18, "position": "中场"},
    ],
    "佛得角": [
        {"name": "塔瓦雷斯", "impact": 20, "position": "中场"},
        {"name": "门德斯", "impact": 18, "position": "前锋"},
    ],
    "新西兰": [
        {"name": "伍德", "impact": 35, "position": "前锋"},
        {"name": "辛格", "impact": 18, "position": "中场"},
    ],
    "约旦": [
        {"name": "塔马里", "impact": 25, "position": "前锋"},
        {"name": "奈马特", "impact": 18, "position": "前锋"},
    ],
    "海地": [
        {"name": "伊西多", "impact": 20, "position": "前锋"},
        {"name": "贝莱加德", "impact": 15, "position": "中场"},
    ],
    "库拉索": [
        {"name": "陈达毅", "impact": 18, "position": "前锋"},
        {"name": "巴库纳", "impact": 15, "position": "中场"},
    ],
    "突尼斯": [
        {"name": "姆萨克尼", "impact": 25, "position": "前锋"},
        {"name": "斯利蒂", "impact": 20, "position": "前锋"},
    ],
}

# ─── 数据加载 ────────────────────────
_news_data = None


def _load_news():
    global _news_data
    if _news_data is None:
        with open(DATA_DIR / "news_feed.json", encoding="utf-8") as f:
            _news_data = json.load(f)


def compute_player_penalty(team_name):
    """
    扫描 news_feed 中该队伤病新闻，累加受影响球员的 impact 值，返回惩罚系数（0~1）。

    返回值: {"penalty": float, "affected_players": [...], "total_impact_lost": int}
    """
    _load_news()
    core = CORE_PLAYERS.get(team_name, [])

    injuries = []
    for news in _news_data.get("news", []):
        if news.get("team") != team_name:
            continue
        if news.get("category") != "injury":
            continue
        for player in core:
            # 模糊匹配：新闻标题/摘要中包含球员名
            if player["name"] in news.get("title", "") or player["name"] in news.get("summary", ""):
                injuries.append({
                    "name": player["name"],
                    "impact": player["impact"],
                    "position": player["position"],
                    "severity": news.get("severity", "medium"),
                    "title": news.get("title", "")
                })

    # 去重（同一球员可能出现在多条新闻中）
    seen = set()
    unique_injuries = []
    for inj in injuries:
        if inj["name"] not in seen:
            seen.add(inj["name"])
            unique_injuries.append(inj)

    total_impact = sum(inj["impact"] for inj in unique_injuries)
    max_impact = sum(p["impact"] for p in core)

    if max_impact == 0:
        penalty = 0.0
    else:
        # 惩罚系数：损伤影响占核心球员总影响的比例
        raw_penalty = total_impact / max_impact
        # 软化：severity 乘数调整 (critical=1.0, high=0.8, medium=0.5, low=0.3)
        for inj in unique_injuries:
            sev_mult = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.3}
            adj = inj["impact"] * sev_mult.get(inj.get("severity", "medium"), 0.5) / max_impact
        penalty = min(0.5, raw_penalty * 0.7)

    return {
        "penalty": round(penalty * 100, 1),
        "penalty_factor": round(1.0 - penalty, 3),
        "affected_players": unique_injuries,
        "total_impact_lost": total_impact,
        "total_core_impact": max_impact,
        "core_players_count": len(core),
        "status": "healthy" if not unique_injuries else ("critical" if penalty > 0.25 else ("warning" if penalty > 0.1 else "minor"))
    }


def get_team_availability(team_name):
    """返回球队当前可用阵容评估"""
    penalty = compute_player_penalty(team_name)
    core = CORE_PLAYERS.get(team_name, [])

    available = []
    for player in core:
        is_injured = any(p["name"] == player["name"] for p in penalty["affected_players"])
        available.append({
            "name": player["name"],
            "impact": player["impact"],
            "position": player["position"],
            "status": "injured" if is_injured else "available"
        })

    return {
        "team": team_name,
        "availability_rating": round((1 - penalty["penalty"] / 100) * 100, 1),
        "penalty": penalty["penalty"],
        "players": available,
        "summary": f"{penalty['status'].upper()}: {len(penalty['affected_players'])}名核心球员受伤/缺席" if penalty["affected_players"] else "全员健康，阵容齐整"
    }


def get_all_availability():
    """返回所有48支球队的可用性矩阵"""
    result = {}
    for team in CORE_PLAYERS:
        result[team] = get_team_availability(team)
    return result


if __name__ == "__main__":
    print("=== 阿根廷 ===")
    print(compute_player_penalty("阿根廷"))
    print("\n=== 日本 ===")
    print(compute_player_penalty("日本"))
    print("\n=== 荷兰 ===")
    print(compute_player_penalty("荷兰"))
    print("\n=== 巴西 ===")
    print(compute_player_penalty("巴西"))
