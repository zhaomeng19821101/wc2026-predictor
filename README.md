# 2026世界超大杯 — 世界杯预测系统

> WC2026 Predictor: Elo + Poisson + Monte Carlo + Bayesian Calibration Chain

[![Python](https://img.shields.io/badge/python-3.11-blue)]()
[![Flask](https://img.shields.io/badge/flask-3.x-green)]()
[![License](https://img.shields.io/badge/license-MIT-orange)]()
[![WC2026](https://img.shields.io/badge/WC-2026-red)]()

---

## 功能特性

| 模块 | 说明 |
|------|------|
| **赛程 & 实时比分** | 完整小组赛 + 淘汰赛赛程，实时比分更新与比赛详情 |
| **48 队深度分析** | 12 组 × 4 队完整数据，含历史战绩、关键球员、攻防指标 |
| **小组积分推演** | 基于当前结果实时计算小组出线概率与排名变化 |
| **淘汰赛模拟** | Monte Carlo 模拟完整淘汰赛路径，夺冠概率实时更新 |
| **金靴奖预测** | 球员进球期望与射手榜排名预测 |
| **投注竞技场** | 模拟投注、赔率对比、收益跟踪 |
| **预测排行榜** | 模型融合 + 贝叶斯校准的每日预测精度排行 |
| **新闻快讯** | 球队伤病、阵容变动、场外动态聚合 |
| **赔率走势** | 多源赔率抓取与历史走势可视化 |
| **裁判分析** | 裁判执法风格、出牌倾向、历史争议数据 |
| **天气 & 旅途疲劳** | 比赛城市天气 + 球队转场里程对体能影响建模 |
| **xG 模型** | 预期进球模型，Poisson 回归拟合真实攻防效率 |
| **伤停表格** | 球队伤病与停赛实时追踪 |

---

## 快速开始

### 环境要求

- Python 3.11+
- pip

### 安装

```bash
git clone https://github.com/your-username/wc2026-predictor.git
cd wc2026-predictor
pip install -r requirements.txt
```

### 运行

**Windows：**

```bash
run.bat
```

**macOS / Linux：**

```bash
python app.py
```

启动后访问 **http://127.0.0.1:5000** 即可打开预测面板。

---

## 项目结构

```
wc2026-enhanced/
├── app.py                    # Flask 主应用入口
├── model_fusion.py           # 模型融合统一入口
├── xg_model.py               # 模块A：xG 预期进球模型
├── player_impact.py          # 模块B：球员影响力模型
├── live_bayesian.py          # 模块C：动态贝叶斯实时校准
├── venue_weather.py          # 模块D：天气场地影响
├── travel_fatigue.py         # 模块E：旅途疲劳模型
├── referee_analysis.py       # 模块F：裁判分析
├── bracket_simulator.py      # 淘汰赛 Monte Carlo 推演
├── live_score.py             # 实时比分 & 赛程
├── odds_fetcher.py           # 多源赔率抓取
├── betting_arena.py          # 投注竞技场
├── betting_tracker.py        # 投注跟踪与结算
├── prediction_leaderboard.py # 预测精度排行榜
├── news_feed.py              # 新闻快讯聚合
├── individual_awards.py      # 金靴奖等个人奖项预测
├── inplay.py                 # 赛中实时推演
├── match_briefing.py         # 比赛简报生成
├── backtest.py               # 历史回测验证
├── scheduler.py              # 定时任务调度
├── notify_service.py         # 推送通知服务
├── export_utils.py           # 数据导出工具
├── requirements.txt          # Python 依赖
├── run.bat                   # Windows 一键启动
├── templates/                # Jinja2 模板
│   └── index.html            # 前端主页面
├── static/                   # CSS / JS / 图片
├── data/                     # 球队、赛程、球员等 JSON 数据
│   ├── teams.json            # 48 队基础数据
│   ├── groups.json           # 小组分组
│   ├── bracket.json          # 淘汰赛对阵
│   ├── star_players.json     # 明星球员数据
│   ├── odds_data.json        # 赔率基准数据
│   └── ...
└── output/                   # 模拟输出与导出文件
```

---

## 算法说明

### 整体架构

```
Elo 评分 → xG 预期进球 → Poisson 比分 → Monte Carlo 模拟 → 贝叶斯实时校准
```

### 模块详解

**1. Elo 评分系统**

每队维持一个基础 Elo 评分，根据历史比赛结果与对手强度动态更新。Elo 差值映射为进球期望的基础输入。

**2. xG 预期进球模型（模块A）**

基于 Poisson 回归的真实攻防效率建模。使用 `numpy` 最小二乘法拟合参数，将球队进攻强度、防守强度、主场优势、近期状态等因子映射为预期进球数 λ。

**3. Poisson 分布比分模拟**

两队各自产生 Poisson(λ₁) 和 Poisson(λ₂) 随机进球数，模拟完整比分分布（胜/平/负概率）。

**4. Monte Carlo 淘汰赛推演**

对淘汰赛阶段进行 N=10,000 次 Monte Carlo 仿真，每一轮按 Poisson 概率重抽样比分，遍历完整 bracket 得到各队夺冠概率、四强概率等。

**5. 动态贝叶斯校准链（模块C）**

使用 **Gamma-Poisson 共轭先验**实现比赛进行中的实时概率更新。当实际比分偏离模型预期时，后验分布自动修正球队的攻防参数，动态校准当前比赛的胜率估计。

**6. 多因子融合（模块D/E/F）**

- **天气场地**：比赛城市实时天气数据对进球率的影响权重
- **旅途疲劳**：球队转场里程 + 休息天数建模体能衰减
- **裁判因素**：裁判执法风格（宽松/严格）对预期黄牌、红牌、点球的影响
- **球员影响**：核心球员状态与伤停对球队实力的边际修正

所有因子通过加权线性融合汇入主模型。

---

## 数据来源

| 数据类型 | 来源 | 更新频率 |
|---------|------|---------|
| 球队基础数据 | 公开数据集 / FIFA 排名 | 手动维护 |
| 赛程 & 分组 | FIFA 官方公告 | 一次性 |
| 历史比赛 | 国际比赛数据库 | 手动维护 |
| 赔率 | 多源实时抓取 | 定时自动 |
| 天气 | 公开气象 API | 比赛日更新 |
| 新闻 & 伤病 | RSS / Web Scraping | 定时自动 |

---

## 截图

> 以下为系统运行截图占位，请替换为实际截图。

| 页面 | 说明 |
|------|------|
| `screenshots/dashboard.png` | 主面板 — 赛程/实时比分总览 |
| `screenshots/teams.png` | 48 队分析与小组积分 |
| `screenshots/bracket.png` | 淘汰赛推演与夺冠概率 |
| `screenshots/betting.png` | 投注竞技场 |
| `screenshots/odds.png` | 赔率走势图 |

---

## 免责声明

本项目仅供**娱乐与研究参考**，所有预测结果不构成任何形式的博彩建议或投资指导。预测模型基于公开数据与统计方法，存在固有不确定性，实际比赛结果可能与预测存在显著偏差。作者不对因使用本项目而产生的任何直接或间接损失承担责任。

请理性观赛，远离非法赌博。

---

## License

MIT License
