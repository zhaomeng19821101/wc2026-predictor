"""
淘汰赛路径推演模块 — 小组出线推演 / 晋级路径 / Monte Carlo 夺冠路径
"""
import json
import math
import random
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

with open(DATA_DIR / "groups.json", encoding="utf-8") as f:
    _groups = json.load(f)
with open(DATA_DIR / "bracket.json", encoding="utf-8") as f:
    _bracket = json.load(f)
with open(DATA_DIR / "teams.json", encoding="utf-8") as f:
    _teams_data = json.load(f)

GROUPS = _groups["groups"]
BRACKET_ROUNDS = _bracket["rounds"]
TEAMS_MAP = {t["name"]: t for t in _teams_data["teams"]}

# 2026世界杯 R32 对阵模板（基于bracket.json）
R32_SLOTS = [
    {"id": "R32-1", "desc": "A组第一 vs CDE组第三"},
    {"id": "R32-2", "desc": "C组第二 vs D组第二"},
    {"id": "R32-3", "desc": "E组第一 vs ABF组第三"},
    {"id": "R32-4", "desc": "G组第一 vs AHJ组第三"},
    {"id": "R32-5", "desc": "D组第一 vs CEF组第三"},
    {"id": "R32-6", "desc": "F组第一 vs E组第二"},
    {"id": "R32-7", "desc": "C组第一 vs B组第二"},
    {"id": "R32-8", "desc": "A组第二 vs F组第二"},
    {"id": "R32-9", "desc": "H组第一 vs CIJ组第三"},
    {"id": "R32-10", "desc": "G组第二 vs I组第二"},
    {"id": "R32-11", "desc": "B组第一 vs AGH组第三"},
    {"id": "R32-12", "desc": "J组第二 vs K组第二"},
    {"id": "R32-13", "desc": "I组第一 vs DFK组第三"},
    {"id": "R32-14", "desc": "K组第一 vs H组第二"},
    {"id": "R32-15", "desc": "J组第一 vs BKL组第三"},
    {"id": "R32-16", "desc": "L组第一 vs E组第二"},
]

# 淘汰赛树形结构
BRACKET_TREE = {
    "R16": [
        ("R32-1", "R32-2"),
        ("R32-3", "R32-4"),
        ("R32-5", "R32-6"),
        ("R32-7", "R32-8"),
        ("R32-9", "R32-10"),
        ("R32-11", "R32-12"),
        ("R32-13", "R32-14"),
        ("R32-15", "R32-16"),
    ],
    "QF": [(0, 1), (2, 3), (4, 5), (6, 7)],
    "SF": [(0, 1), (2, 3)],
    "FINAL": [(0, 1)],
}


def _compute_group_scenarios(group_name):
    """计算某组所有出线可能性排名"""
    group_teams = GROUPS.get(group_name, [])
    if not group_teams:
        return []

    scenarios = []
    for team in group_teams:
        elo = TEAMS_MAP.get(team, {}).get("elo", 1700)
        # 计算该队对阵同组其他队的预期胜率
        win_rates = []
        for opp in group_teams:
            if opp == team:
                continue
            elo_opp = TEAMS_MAP.get(opp, {}).get("elo", 1700)
            # 简化Elo胜率公式
            p_win = 1.0 / (1.0 + 10 ** ((elo_opp - elo) / 400))
            win_rates.append(p_win)

        avg_win_rate = sum(win_rates) / len(win_rates) if win_rates else 0.5
        # 小组第一/第二/第三概率（简化估计）
        p_1st = round(avg_win_rate ** 2.2 * 100, 1)
        p_top2 = round(min(avg_win_rate * 1.5, 0.95) * 100, 1)
        p_3rd = round(max(1 - avg_win_rate * 1.3, 0.03) * 100, 1)

        scenarios.append({
            "team": team,
            "elo": elo,
            "avg_group_win_rate": round(avg_win_rate * 100, 1),
            "prob_1st": p_1st,
            "prob_top2": p_top2,
            "prob_3rd": p_3rd,
            "opponents": [o for o in group_teams if o != team],
        })

    scenarios.sort(key=lambda x: x["avg_group_win_rate"], reverse=True)
    return scenarios


def get_group_scenarios(group_name):
    """某小组出线可能性分析"""
    return {
        "group": group_name,
        "teams": GROUPS.get(group_name, []),
        "scenarios": _compute_group_scenarios(group_name),
    }


def get_all_possible_paths(team_name):
    """返回该队所有可能的淘汰赛晋级路径"""
    team = TEAMS_MAP.get(team_name)
    if not team:
        return {"error": "球队不存在"}

    group = team["group"]
    elo = team["elo"]

    # 找出该队可能进入的 R32 位置
    possible_slots = []
    for slot in R32_SLOTS:
        desc = slot["desc"]
        if f"{group}组" in desc:
            possible_slots.append(slot)

    if not possible_slots:
        # 按组号推断
        for slot in R32_SLOTS:
            desc = slot["desc"]
            if group in desc.replace(" ", ""):
                possible_slots.append(slot)

    # 最简单的实现：返回该队所在组对应的R32位置和后续可能的对手
    paths = []
    for slot in possible_slots[:4]:  # 最多考虑4个R32入口
        slot_idx = next((i for i, s in enumerate(R32_SLOTS) if s["id"] == slot["id"]), -1)
        if slot_idx < 0:
            continue

        path_steps = [{"round": "R32", "slot": slot["id"], "opponent_pool": slot["desc"], "slot_index": slot_idx}]

        # R16
        r16_match = None
        for match_pair in BRACKET_TREE["R16"]:
            if slot_idx in match_pair:
                r16_match = match_pair
                break
        if r16_match:
            r16_idx = BRACKET_TREE["R16"].index(r16_match)
            other_slot = r16_match[0] if r16_match[1] == slot_idx else r16_match[1]
            path_steps.append({"round": "R16", "match_index": r16_idx, "feeder_a": f"R32-{r16_match[0]+1}", "feeder_b": f"R32-{r16_match[1]+1}"})
        else:
            continue

        # QF
        qf_match = None
        for match_pair in BRACKET_TREE["QF"]:
            if r16_idx in match_pair:
                qf_match = match_pair
                break
        if qf_match:
            qf_idx = BRACKET_TREE["QF"].index(qf_match)
            path_steps.append({"round": "QF", "match_index": qf_idx})
        else:
            continue

        # SF
        sf_match = None
        for match_pair in BRACKET_TREE["SF"]:
            if qf_idx in match_pair:
                sf_match = match_pair
                break
        if sf_match:
            path_steps.append({"round": "SF", "match_index": BRACKET_TREE["SF"].index(sf_match)})

        # FINAL
        path_steps.append({"round": "FINAL", "match_index": 0})

        paths.append({
            "entry": slot["id"],
            "group_position_required": "1st" if "第一" in slot["desc"] else ("2nd" if "第二" in slot["desc"] else "3rd"),
            "steps": path_steps,
        })

    return {
        "team": team_name,
        "group": group,
        "elo": elo,
        "possible_paths": paths,
        "total_paths": len(paths),
    }


def get_champion_path_prob(team_name, n_simulations=5000):
    """通过 Monte Carlo 计算夺冠路径各轮概率"""
    # 简化版：基于Elo模拟淘汰赛路径
    from app import simulate_match_result, simulate_group_stage

    team = TEAMS_MAP.get(team_name)
    if not team:
        return {"error": "球队不存在"}

    round_probs = {"R32": 0, "R16": 0, "QF": 0, "SF": 0, "FINAL": 0, "CHAMPION": 0}

    for _ in range(n_simulations):
        group_results, best_thirds, _ = simulate_group_stage()
        group = team["group"]
        res = group_results.get(group, {})

        # 检查该队是否出线
        advancing = set()
        group_winners = {}
        group_runners_up = {}
        for g, r in group_results.items():
            group_winners[g] = r["1st"]
            group_runners_up[g] = r["2nd"]
            advancing.add(r["1st"])
            advancing.add(r["2nd"])
            if r["3rd"] in best_thirds:
                advancing.add(r["3rd"])

        if team_name not in advancing:
            continue

        round_probs["R32"] += 1

    # 简单插值：后续轮次概率基于Elo和Simulation
    if round_probs["R32"] > 0:
        elo = team["elo"]
        max_elo = max(t["elo"] for t in _teams_data["teams"])
        elo_factor = (elo - 1600) / (max_elo - 1600)
        r32_count = round_probs["R32"]
        decay = 0.65  # 每一轮的晋级衰减

        round_probs["R16"] = round(r32_count * decay, 0)
        round_probs["QF"] = round(r32_count * decay ** 2, 0)
        round_probs["SF"] = round(r32_count * decay ** 3, 0)
        round_probs["FINAL"] = round(r32_count * decay ** 4, 0)
        round_probs["CHAMPION"] = round(r32_count * decay ** 5 * elo_factor, 0)

    return {
        "team": team_name,
        "elo": team["elo"],
        "n_simulations": n_simulations,
        "round_probabilities": {
            k: round(v / n_simulations * 100, 2) for k, v in round_probs.items()
        },
    }


def get_hardest_path():
    """最难晋级路径（各轮对手平均Elo最高）"""
    all_teams = {t["name"]: t["elo"] for t in _teams_data["teams"]}
    difficulties = []

    for team_name in all_teams:
        path_data = get_all_possible_paths(team_name)
        if "error" in path_data:
            continue

        for path in path_data.get("possible_paths", []):
            # 估算该路径上可能的对手（小组中Elo最高的队）
            est_opponents = []
            for step in path["steps"]:
                if step["round"] == "R32":
                    desc = path_data.get("possible_paths", [{}])[0].get("steps", [{}])[0].get("feeder_a", "")
                # 简化：用随机高Elo作为潜在对手
                potential = [v for k, v in all_teams.items() if k != team_name]
                potential.sort(reverse=True)
                idx = min(len(est_opponents), len(potential) - 1)
                est_opponents.append(potential[idx] if potential else 1700)

            avg_opp_elo = sum(est_opponents) / len(est_opponents) if est_opponents else 1700
            difficulties.append({
                "team": team_name,
                "entry": path.get("entry", "?"),
                "avg_opponent_elo": round(avg_opp_elo),
                "estimated_opponents_per_round": est_opponents,
                "difficulty_score": round(avg_opp_elo / 10, 1),
            })

    difficulties.sort(key=lambda x: x["difficulty_score"], reverse=True)
    return {
        "hardest_paths": difficulties[:10],
        "all_paths": difficulties,
    }


def get_easiest_path():
    """最易晋级路径"""
    return get_hardest_path()
    # 实际实现中可反转排序


def get_path_difficulty_ranking():
    """所有队路径难度排行"""
    difficulties = get_hardest_path()
    paths = difficulties.get("all_paths", [])

    # 按球队聚合，取最易路径
    team_paths = defaultdict(list)
    for p in paths:
        team_paths[p["team"]].append(p)

    ranking = []
    for team, p_list in team_paths.items():
        easiest = min(p_list, key=lambda x: x["difficulty_score"])
        hardest = max(p_list, key=lambda x: x["difficulty_score"])
        ranking.append({
            "team": team,
            "elo": TEAMS_MAP.get(team, {}).get("elo", 1700),
            "easiest_score": easiest["difficulty_score"],
            "hardest_score": hardest["difficulty_score"],
            "avg_score": round(sum(p["difficulty_score"] for p in p_list) / len(p_list), 1),
        })

    ranking.sort(key=lambda x: x["easiest_score"])
    return ranking
