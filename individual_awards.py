"""
个人荣誉预测模块 — 最佳射手/助攻王/金球奖 Monte Carlo 模拟
"""
import json
import math
import random
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

with open(DATA_DIR / "star_players.json", encoding="utf-8") as f:
    _players_data = json.load(f)
with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
    _teams_data = json.load(f)

PLAYERS = _players_data
TEAMS = {t["name"]: t for t in _teams_data["teams"]}


def _sim_team_depth(team_name, n=5000):
    """模拟球队能走多远（返回期望比赛场数）"""
    from app import simulate_tournament

    team = TEAMS.get(team_name)
    if not team:
        return 3  # 小组赛3场

    # 简化：基于Elo推算期望比赛场数
    elo = team["elo"]
    max_elo = max(t["elo"] for t in _teams_data["teams"])
    min_elo = min(t["elo"] for t in _teams_data["teams"])
    ratio = (elo - min_elo) / max((max_elo - min_elo), 1)

    # 小组赛3场为基础，根据Elo估计淘汰赛场数
    if ratio > 0.9:
        expected_matches = 3 + 5 * ratio  # 强队可能打到决赛(7场)
    elif ratio > 0.7:
        expected_matches = 3 + 4 * ratio
    elif ratio > 0.5:
        expected_matches = 3 + 3 * ratio
    elif ratio > 0.3:
        expected_matches = 3 + 2 * ratio
    else:
        expected_matches = 3 + 1 * ratio

    return min(expected_matches, 7)  # 最多7场


def predict_golden_boot(n_simulations=5000):
    """Monte Carlo 模拟最佳射手"""
    results = defaultdict(lambda: {"goals": 0, "appearances": 0, "sims": 0})

    for _ in range(n_simulations):
        for player in PLAYERS:
            team_name = player["team"]
            depth = _sim_team_depth(team_name, n=1)

            # 每场进球数模拟：Poisson(lambda = xg_per90 * 随机性)
            games = max(3, min(int(depth) + random.randint(-1, 1), 7))
            total_goals = 0

            for g in range(games):
                # 考虑比赛难度递增
                fatigue = max(0.7, 1.0 - g * 0.04)
                lambda_goal = player["xg_per90"] * fatigue * random.uniform(0.5, 2.0)
                goals = max(0, round(random.gauss(lambda_goal, 0.3)))
                total_goals += goals

            results[player["name"]]["goals"] += total_goals
            results[player["name"]]["appearances"] += games
            results[player["name"]]["sims"] += 1

    # 聚合排名
    ranking = []
    for name, data in results.items():
        avg_goals = round(data["goals"] / max(data["sims"], 1), 2)
        avg_games = round(data["appearances"] / max(data["sims"], 1), 1)
        player_info = next((p for p in PLAYERS if p["name"] == name), {})
        ranking.append({
            "name": name,
            "team": player_info.get("team", "?"),
            "position": player_info.get("position", "?"),
            "avg_goals": avg_goals,
            "avg_games": avg_games,
            "goals_per_game": round(avg_goals / max(avg_games, 1), 2),
            "qualifying_goals": player_info.get("goals_qualifying", 0),
            "xg_per90": player_info.get("xg_per90", 0),
        })

    ranking.sort(key=lambda x: x["avg_goals"], reverse=True)
    return {"n_simulations": n_simulations, "top_scorers": ranking}


def predict_most_assists(n_simulations=5000):
    """助攻王预测 — 基于进球+位置+球队深度"""
    results = defaultdict(lambda: {"assists": 0, "sims": 0})

    for _ in range(n_simulations):
        for player in PLAYERS:
            depth = _sim_team_depth(player["team"], n=1)
            games = max(3, min(int(depth) + random.randint(-1, 1), 7))

            # 助攻能力：前锋 0.3倍xg, 中场 1.0倍xg, 后卫 0.15倍
            assist_factor = {"前锋": 0.3, "中场": 1.0, "后卫": 0.15, "GK": 0.05}
            base_assist_rate = player["xg_per90"] * assist_factor.get(player["position"], 0.2)

            for g in range(games):
                assists = max(0, round(random.gauss(base_assist_rate, 0.2)))
                results[player["name"]]["assists"] += assists
                results[player["name"]]["sims"] += 1

    ranking = []
    for name, data in results.items():
        avg_assists = round(data["assists"] / max(data["sims"], 1), 2)
        player_info = next((p for p in PLAYERS if p["name"] == name), {})
        ranking.append({
            "name": name,
            "team": player_info.get("team", "?"),
            "position": player_info.get("position", "?"),
            "avg_assists": avg_assists,
        })

    ranking.sort(key=lambda x: x["avg_assists"], reverse=True)
    return {"n_simulations": n_simulations, "top_assisters": ranking}


def predict_golden_ball(n_simulations=5000):
    """金球奖预测 — 综合进球 + 助攻 + 球队成绩"""
    boot = predict_golden_boot(n_simulations)
    assist = predict_most_assists(n_simulations)

    boot_map = {p["name"]: p for p in boot["top_scorers"]}
    assist_map = {p["name"]: p for p in assist["top_assisters"]}

    candidates = []
    for player in PLAYERS:
        g = boot_map.get(player["name"], {"avg_goals": 0, "avg_games": 3})
        a = assist_map.get(player["name"], {"avg_assists": 0})

        depth = _sim_team_depth(player["team"])
        team_bonus = min(depth / 7, 1.0)  # 球队走得越远加分越多

        # 综合得分: 进球×3 + 助攻×1.5 + 球队成绩×5
        score = (g["avg_goals"] * 3 + a["avg_assists"] * 1.5) * team_bonus * 10
        candidates.append({
            "name": player["name"],
            "team": player["team"],
            "position": player["position"],
            "goals": g["avg_goals"],
            "assists": a["avg_assists"],
            "avg_games": g.get("avg_games", 3),
            "team_depth_factor": round(team_bonus, 3),
            "composite_score": round(score, 1),
        })

    candidates.sort(key=lambda x: x["composite_score"], reverse=True)
    return {"n_simulations": n_simulations, "golden_ball_candidates": candidates}


def get_player_stats(player_name):
    """球员详情"""
    player = next((p for p in PLAYERS if p["name"] == player_name), None)
    if not player:
        return {"error": "球员数据不存在"}

    # 额外计算指标
    team = TEAMS.get(player["team"], {})
    depth = _sim_team_depth(player["team"])

    return {
        "player": player,
        "team_info": {
            "name": player["team"],
            "elo": team.get("elo", "N/A"),
            "fifa_rank": team.get("fifa_rank", "N/A"),
            "expected_tournament_games": round(depth, 1),
        },
        "analysis": {
            "goal_threat": "极高" if player["xg_per90"] > 0.7 else ("高" if player["xg_per90"] > 0.4 else ("中等" if player["xg_per90"] > 0.2 else "一般")),
            "tournament_potential": "决赛圈热门" if depth >= 6 else ("淘汰赛阶段" if depth >= 4 else "小组赛阶段"),
            "golden_boot_chance": "有力竞争者" if player["xg_per90"] >= 0.6 and depth >= 5 else ("可能进入前十" if player["xg_per90"] >= 0.3 else "需要奇迹"),
        },
    }
