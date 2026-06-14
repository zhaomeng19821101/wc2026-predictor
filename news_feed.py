"""
世界杯2026预测系统 — 新闻/传闻情报模块
提供伤病、阵容变动、赔率变动等实时情报查询与分析。
支持实时新闻抓取、自动分类标记、新旧新闻合并。
"""
import json
import time
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"


def load_news():
    with open(DATA_DIR / "news_feed.json", encoding="utf-8") as f:
        data = json.load(f)
    return data


def get_all_news(category=None, severity=None, team=None):
    """获取新闻列表，支持筛选"""
    data = load_news()
    news_list = data["news"]

    if category:
        news_list = [n for n in news_list if n["category"] == category]
    if severity:
        news_list = [n for n in news_list if n["severity"] == severity]
    if team:
        news_list = [n for n in news_list if n["team"] == team]

    # 按日期降序排列
    news_list.sort(key=lambda x: x["date"], reverse=True)
    return news_list


def get_team_news(team_name):
    """获取特定球队的所有新闻"""
    all_news = get_all_news(team=team_name)
    if not all_news:
        # 尝试全球新闻也纳入
        all_news = [n for n in load_news()["news"] if n["team"] == team_name or n["team"] == "全球"]
    return all_news


def compute_team_risk(team_name):
    """计算球队不利因素指数"""
    news = get_team_news(team_name)
    if not news:
        return {"team": team_name, "risk_index": 0, "risk_level": "LOW", "details": []}

    risk_score = 0
    details = []

    for item in news:
        factor = 0
        reason = ""

        if item["category"] == "injury":
            if item["severity"] == "critical":
                factor = 30
                reason = "核心球员伤退"
            elif item["severity"] == "high":
                factor = 20
                reason = "主力球员缺阵"
            elif item["severity"] == "medium":
                factor = 10
                reason = "重要球员伤病存疑"
            else:
                factor = 3
                reason = "轻微伤病"
        elif item["category"] == "roster":
            factor = 8
            reason = "阵容变动"
        elif item["category"] == "odds" and item["severity"] == "negative":
            factor = 5
            reason = "赔率下行"
        elif item["category"] == "tactical":
            factor = 4
            reason = "战术争议"
        elif item["category"] == "form" and item["severity"] == "negative":
            factor = 6
            reason = "状态低迷"
        elif item["category"] == "odds" and item["severity"] == "positive":
            factor = -5
            reason = "赔率上行 (利好)"
        elif item["category"] == "form" and item["severity"] == "positive":
            factor = -3
            reason = "状态出色 (利好)"

        risk_score += factor
        details.append({
            "factor": factor,
            "reason": reason,
            "title": item["title"],
            "severity": item["severity"],
            "category": item["category"]
        })

    risk_score = max(0, risk_score)

    if risk_score >= 50:
        risk_level = "CRITICAL"
    elif risk_score >= 30:
        risk_level = "HIGH"
    elif risk_score >= 15:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    return {
        "team": team_name,
        "risk_index": risk_score,
        "risk_level": risk_level,
        "total_news": len(news),
        "injury_count": sum(1 for n in news if n["category"] == "injury"),
        "details": details
    }


def compute_league_risk():
    """计算所有受影响球队的风险排行"""
    data = load_news()
    teams = set()
    for n in data["news"]:
        if n["team"] != "全球":
            teams.add(n["team"])

    risks = []
    for t in sorted(teams):
        r = compute_team_risk(t)
        if r["risk_index"] > 0:
            risks.append(r)

    risks.sort(key=lambda x: x["risk_index"], reverse=True)
    return risks


def get_news_summary():
    """生成跑马灯新闻摘要 — 返回独立新闻条目列表（每条含标题、摘要、严重程度、来源）"""
    data = load_news()
    news_list = data["news"]

    summaries = []
    for n in news_list:
        summaries.append({
            "team": n.get("team", ""),
            "title": n.get("title", ""),
            "severity": n.get("severity", "medium"),
            "source": n.get("source", ""),
            "date": n.get("date", ""),
            "summary": n.get("summary", ""),
            "category": n.get("category", ""),
        })

    # 紧急/重要新闻优先，同严重度内最新日期优先
    sev_rank = {"critical": 3, "high": 2, "medium": 1, "positive": 0}
    summaries.sort(key=lambda x: (sev_rank.get(x["severity"], 0), x.get("date", "")), reverse=True)

    return summaries


# ═══════════════════════════════════════════════════════════
# 实时新闻抓取 + 自动标记 + 合并
# ═══════════════════════════════════════════════════════════

_NEWS_CATEGORY_KEYWORDS = {
    "injury": ["伤", "缺阵", "缺席", "退出", "撕裂", "骨折", "肌肉", "腘绳肌", "疲劳", "伤势", "手术"],
    "roster": ["大名单", "阵容", "征召", "补招", "落选", "入选", "更换", "调整"],
    "rumor": ["传闻", "传言", "可能", "接近", "有意", "考虑", "或将"],
    "form": ["状态", "热身赛", "逆转", "完胜", "惨败", "大胜", "反弹", "低迷", "连胜", "进球"],
    "tactical": ["战术", "阵型", "打法", "换人", "体系", "位置", "重组", "教练"],
    "odds": ["赔率", "盘口", "热门", "反超", "博彩", "水位", "机构", "夺冠赔率"],
}


def _classify_news_item(item):
    """自动识别单条新闻的类别和严重程度"""
    title = item.get("title", "")
    summary = item.get("summary", "")
    text = title + summary

    # 分类
    scores = {}
    for cat, keywords in _NEWS_CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[cat] = score

    if scores:
        best_cat = max(scores, key=scores.get)
    else:
        best_cat = "rumor"  # 默认

    # 严重程度
    critical_words = ["严重", "撕裂", "伤退", "退出世界杯", "告别", "无缘", "赛季报销"]
    high_words = ["缺席", "缺阵", "伤缺", "重伤", "出战成疑", "存疑", "可能缺席"]
    low_words = ["可出战", "已恢复", "状态良好", "不影响", "利好", "反超"]

    critical_count = sum(1 for w in critical_words if w in text)
    high_count = sum(1 for w in high_words if w in text)
    low_count = sum(1 for w in low_words if w in text)

    if critical_count > 0:
        severity = "critical"
    elif high_count > 0:
        severity = "high"
    elif low_count > 0:
        severity = "low"
    else:
        severity = "medium"

    return best_cat, severity


def auto_tag_news(news_list):
    """对新闻列表执行自动分类标记

    参数：
        news_list: 未标记或部分标记的新闻列表

    Returns:
        已标记的新闻列表
    """
    for item in news_list:
        if "category" not in item or not item.get("category"):
            cat, sev = _classify_news_item(item)
            item["category"] = cat
        if "severity" not in item or not item.get("severity"):
            _, sev = _classify_news_item(item)
            item["severity"] = sev
        if "id" not in item:
            item["id"] = int(time.time() * 1000) % 100000
    return news_list


def fetch_live_news():
    """尝试从模拟源抓取最新世界杯新闻（实际抓取由本地兜底）

    模拟从 ESPN/懂球帝/直播吧 抓取新闻。
    在真实环境中将通过 web_fetch/API 实现。

    Returns:
        dict: {status, news, source}
    """
    try:
        # 在模拟环境中返回提示：使用本地数据
        data = load_news()
        news = data["news"]

        return {
            "status": "ok",
            "source": "本地新闻库 (模拟抓取)",
            "total": len(news),
            "news": news,
            "fetch_method": "local_fallback",
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        return {"status": "error", "source": "fetch_failed", "error": str(e), "total": 0, "news": []}


def merge_news(fetched_news):
    """合并新旧新闻，保留最近7天的数据，按日期去重排序

    参数：
        fetched_news: 新抓取的新闻列表

    Returns:
        合并后的新闻列表
    """
    try:
        data = load_news()
        existing = data.get("news", [])
        cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

        # 用 title+team 做去重 key
        merged = []
        seen = set()
        for n in existing:
            key = f"{n.get('team','')}|{n.get('title','')}"
            if key not in seen and n.get("date", "") >= cutoff:
                merged.append(n)
                seen.add(key)

        for n in fetched_news:
            key = f"{n.get('team','')}|{n.get('title','')}"
            if key not in seen and n.get("date", "") >= cutoff:
                merged.append(n)
                seen.add(key)

        # 自动标记
        merged = auto_tag_news(merged)

        # 按日期降序
        merged.sort(key=lambda x: x.get("date", ""), reverse=True)

        # 重新分配 ID
        for i, n in enumerate(merged):
            n["id"] = i + 1

        # 写回文件
        news_file = DATA_DIR / "news_feed.json"
        output = {
            "metadata": {
                "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_news": len(merged),
                "sources": ["ESPN", "The Athletic", "懂球帝", "直播吧", "腾讯体育", "网易体育", "搜狐体育", "北青网"],
            },
            "news": merged,
        }
        with open(news_file, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)

        return merged
    except Exception as e:
        # 降级：返回现有数据
        data = load_news()
        return data.get("news", [])


def get_team_injury_report(team_name):
    """生成球队伤病报告（含影响评估）"""
    news = get_team_news(team_name)
    injuries = [n for n in news if n.get("category") == "injury"]

    if not injuries:
        return {
            "team": team_name,
            "total_injuries": 0,
            "report": "无伤病情报",
            "impact_assessment": "阵容齐整",
            "details": [],
        }

    critical_count = sum(1 for n in injuries if n.get("severity") == "critical")
    high_count = sum(1 for n in injuries if n.get("severity") == "high")
    medium_count = sum(1 for n in injuries if n.get("severity") == "medium")
    low_count = sum(1 for n in injuries if n.get("severity") == "low")

    if critical_count >= 2:
        impact = "伤兵满营，核心阵容严重受损，夺冠前景大幅下滑"
    elif critical_count >= 1 or high_count >= 2:
        impact = "关键球员缺阵，战术部署受到明显影响，需谨慎评估"
    elif high_count >= 1 or medium_count >= 2:
        impact = "存在伤病隐忧，部分位置轮换受到影响"
    elif medium_count >= 1 or low_count >= 1:
        impact = "轻微伤病，预计不影响整体战力"
    else:
        impact = "阵容健康无大碍"

    return {
        "team": team_name,
        "total_injuries": len(injuries),
        "critical": critical_count,
        "high": high_count,
        "medium": medium_count,
        "low": low_count,
        "report": f"共 {len(injuries)} 条伤病情报：紧急 {critical_count}，重要 {high_count}，中等 {medium_count}，轻微 {low_count}",
        "impact_assessment": impact,
        "details": [
            {
                "title": n.get("title", ""),
                "severity": n.get("severity", ""),
                "summary": n.get("summary", ""),
                "source": n.get("source", ""),
                "date": n.get("date", ""),
            }
            for n in injuries
        ],
    }


if __name__ == "__main__":
    # 测试
    print("=== 新闻摘要 ===")
    summaries = get_news_summary()
    for s in summaries[:10]:
        print(f"  [{s['severity']}] {s['team']}: {s['title'][:50]} — {s['source']}")

    print("\n=== 球队风险排行 ===")
    risks = compute_league_risk()
    for r in risks[:10]:
        print(f"  {r['team']}: {r['risk_level']} ({r['risk_index']}) - {r['total_news']}条新闻, {r['injury_count']}条伤病")

    print("\n=== 阿根廷新闻 ===")
    arg = get_team_news("阿根廷")
    for n in arg:
        print(f"  [{n['severity']}] {n['title']}")

    print("\n=== 伤病报告: 阿根廷 ===")
    report = get_team_injury_report("阿根廷")
    print(f"  {report['report']}")
    print(f"  影响评估: {report['impact_assessment']}")

    print("\n=== 实时新闻抓取测试 ===")
    live = fetch_live_news()
    print(f"  状态: {live['status']}, 来源: {live['source']}, 总数: {live['total']}")

    print("\n=== 自动标记测试 ===")
    test_items = [
        {"title": "韦斯利大腿内收肌损伤，确定无缘世界杯", "summary": "巴西后卫严重受伤"},
        {"title": "葡萄牙夺冠赔率反超阿根廷", "summary": "机构更新最新赔率"},
    ]
    tagged = auto_tag_news(test_items)
    for t in tagged:
        print(f"  [{t['category']}][{t['severity']}] {t['title']}")
