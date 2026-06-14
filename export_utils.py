"""
数据导出模块 — JSON / CSV / HTML报告 / Excel
"""
import json
import csv
import io
import os
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def export_predictions_json():
    """导出所有预测为 JSON"""
    from app import predict_match_poisson_cached
    with open(BASE_DIR / "data" / "teams.json", encoding="utf-8") as f:
        teams_data = json.load(f)

    team_names = [t["name"] for t in teams_data["teams"]]
    predictions = []

    for i, ta in enumerate(team_names):
        for tb in team_names[i + 1 :]:
            try:
                pred = predict_match_poisson_cached(ta, tb, neutral=True)
                predictions.append({
                    "team_a": ta,
                    "team_b": tb,
                    "prob_win_a": pred["probabilities"]["win_a"],
                    "prob_draw": pred["probabilities"]["draw"],
                    "prob_win_b": pred["probabilities"]["win_b"],
                    "xg_a": pred.get("expected_goals", {}).get("team_a", None),
                    "xg_b": pred.get("expected_goals", {}).get("team_b", None),
                })
            except Exception:
                pass

    output_path = OUTPUT_DIR / f"predictions_all_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"total_matches": len(predictions), "predictions": predictions, "generated_at": datetime.now().isoformat()}, f, ensure_ascii=False, indent=2)

    return {"file": str(output_path), "matches": len(predictions), "format": "JSON"}


def export_predictions_csv():
    """导出所有分组预测为 CSV"""
    from app import predict_match_poisson_cached
    with open(BASE_DIR / "data" / "groups.json", encoding="utf-8") as f:
        groups_data = json.load(f)

    rows = []
    for group_name, teams in groups_data["groups"].items():
        for i, ta in enumerate(teams):
            for tb in teams[i + 1 :]:
                try:
                    pred = predict_match_poisson_cached(ta, tb, neutral=True)
                    rows.append({
                        "group": group_name,
                        "team_a": ta,
                        "team_b": tb,
                        "prob_win_a": pred["probabilities"]["win_a"],
                        "prob_draw": pred["probabilities"]["draw"],
                        "prob_win_b": pred["probabilities"]["win_b"],
                        "xg_a": pred.get("expected_goals", {}).get("team_a", ""),
                        "xg_b": pred.get("expected_goals", {}).get("team_b", ""),
                    })
                except Exception:
                    pass

    output_path = OUTPUT_DIR / f"group_predictions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["group", "team_a", "team_b", "prob_win_a", "prob_draw", "prob_win_b", "xg_a", "xg_b"])
        writer.writeheader()
        writer.writerows(rows)

    return {"file": str(output_path), "matches": len(rows), "format": "CSV"}


def export_report_html():
    """生成完整预测 HTML 报告"""
    from app import predict_match_poisson_cached

    with open(BASE_DIR / "data" / "teams.json", encoding="utf-8") as f:
        teams_data = json.load(f)

    teams = sorted(teams_data["teams"], key=lambda x: x["elo"], reverse=True)

    # 尝试获取回测数据
    backtest_text = "<p>暂无回测数据</p>"
    try:
        from backtest import run_backtest
        bt = run_backtest()
        backtest_text = f"""
        <p>准确率: {bt.get('accuracy', 'N/A')}% | Brier Score: {bt.get('brier_score', 'N/A')} | Log Loss: {bt.get('log_loss', 'N/A')}</p>
        <p>测试场次: {bt.get('total_matches', 'N/A')}</p>
        """
    except Exception:
        pass

    team_rows = ""
    for i, t in enumerate(teams):
        team_rows += f"""
        <tr>
          <td>{i+1}</td>
          <td><strong>{t['name']}</strong></td>
          <td>{t['elo']}</td>
          <td>{t.get('fifa_rank', 'N/A')}</td>
          <td>{t.get('confederation', 'N/A')}</td>
          <td>{t.get('group', 'N/A')}</td>
        </tr>"""

    # 简单冠军预测
    try:
        from app import simulate_tournament
        sim = simulate_tournament(n_simulations=2000)
        top10 = sim["teams"][:10]
        champ_rows = ""
        for i, t in enumerate(top10):
            champ_rows += f"<tr><td>#{i+1}</td><td>{t['name']}</td><td>{t['champion_prob']}%</td><td>{t['final_prob']}%</td></tr>"
    except Exception:
        champ_rows = "<tr><td colspan=4>无法加载模拟数据</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>2026世界杯预测报告</title>
<style>
  body{{font-family:'Segoe UI',system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:2rem;background:#0a0f1e;color:#e0e6f0;}}
  h1{{color:#f0c850;border-bottom:2px solid #1e2a45;padding-bottom:.5rem;}}
  h2{{color:#60a5fa;margin-top:2rem;}}
  table{{width:100%;border-collapse:collapse;margin:1rem 0;}}
  th,td{{padding:.6rem .8rem;text-align:left;border-bottom:1px solid #1e2a45;}}
  th{{background:rgba(96,165,250,0.1);color:#60a5fa;}}
  .highlight{{color:#f0c850;font-weight:700;}}
  .footer{{margin-top:3rem;padding-top:1rem;border-top:1px solid #1e2a45;color:#6b7a90;font-size:.8rem;}}</style>
</head>
<body>
<h1>2026世界杯预测报告</h1>
<p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

<h2>模型回测</h2>
{backtest_text}

<h2>冠军概率 Top 10</h2>
<table>
<thead><tr><th>排名</th><th>球队</th><th>夺冠概率</th><th>进决赛概率</th></tr></thead>
<tbody>{champ_rows}</tbody>
</table>

<h2>48支参赛队数据</h2>
<table>
<thead><tr><th>#</th><th>球队</th><th>Elo</th><th>FIFA排名</th><th>区域</th><th>小组</th></tr></thead>
<tbody>{team_rows}</tbody>
</table>

<div class="footer">
<p>2026世界超大杯 — 基于 Elo + Poisson 分布 + Monte Carlo 模拟</p>
<p>数据来源: FIFA排名, World Football Elo, Transfermarkt | 仅供娱乐参考</p>
</div>
</body>
</html>"""

    output_path = OUTPUT_DIR / f"prediction_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    return {"file": str(output_path), "format": "HTML Report"}


def export_excel():
    """使用 openpyxl 生成多 sheet Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from app import predict_match_poisson_cached, _odds_data

    wb = Workbook()

    # ─── Sheet 1: 球队信息 ───
    ws1 = wb.active
    ws1.title = "球队数据"
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="1E2A45", end_color="1E2A45", fill_type="solid")
    gold_font = Font(color="C99700", bold=True)

    with open(BASE_DIR / "data" / "teams.json", encoding="utf-8") as f:
        teams_data = json.load(f)

    ws1.append(["排名", "球队", "Elo", "FIFA排名", "区域", "小组", "进攻力", "防守力"])
    for cell in ws1[1]:
        cell.font = header_font
        cell.fill = header_fill

    for i, t in enumerate(sorted(teams_data["teams"], key=lambda x: x["elo"], reverse=True)):
        ws1.append([i + 1, t["name"], t["elo"], t.get("fifa_rank", ""), t.get("confederation", ""), t.get("group", ""), t.get("attack", ""), t.get("defense", "")])

    # ─── Sheet 2: 赔率 ───
    ws2 = wb.create_sheet("赔率数据")
    ws2.append(["球队", "夺冠赔率", "隐含概率"])
    for cell in ws2[1]:
        cell.font = header_font
        cell.fill = header_fill

    if _odds_data and "champion_odds" in _odds_data:
        for team, odds in sorted(_odds_data["champion_odds"].items(), key=lambda x: x[1]):
            implied = round(1.0 / odds * 100, 1) if odds > 0 else 0
            ws2.append([team, odds, f"{implied}%"])

    # ─── Sheet 3: 回测 ───
    ws3 = wb.create_sheet("回测结果")
    ws3.append(["指标", "数值"])
    for cell in ws3[1]:
        cell.font = header_font
        cell.fill = header_fill

    try:
        from backtest import run_backtest
        bt = run_backtest()
        ws3.append(["准确率", f"{bt.get('accuracy', 'N/A')}%"])
        ws3.append(["Brier Score", bt.get("brier_score", "N/A")])
        ws3.append(["Log Loss", bt.get("log_loss", "N/A")])
        ws3.append(["测试场次", bt.get("total_matches", "N/A")])

        for stage, stats in bt.get("by_stage", {}).items():
            ws3.append([f"阶段: {stage}", f"准确率: {stats.get('accuracy', 'N/A')}% ({stats.get('total', 0)}场)"])
    except Exception:
        ws3.append(["数据", "无法加载"])

    # ─── Sheet 4: 小组预测 ───
    ws4 = wb.create_sheet("小组预测")
    ws4.append(["小组", "球队A", "球队B", "A胜概率", "平局概率", "B胜概率", "A预期进球", "B预期进球"])
    for cell in ws4[1]:
        cell.font = header_font
        cell.fill = header_fill

    with open(BASE_DIR / "data" / "groups.json", encoding="utf-8") as f:
        groups_data = json.load(f)

    for group_name, teams in groups_data["groups"].items():
        for i, ta in enumerate(teams):
            for tb in teams[i + 1 :]:
                try:
                    pred = predict_match_poisson_cached(ta, tb, neutral=True)
                    ws4.append([
                        group_name, ta, tb,
                        pred["probabilities"]["win_a"], pred["probabilities"]["draw"], pred["probabilities"]["win_b"],
                        pred.get("expected_goals", {}).get("team_a", ""), pred.get("expected_goals", {}).get("team_b", ""),
                    ])
                except Exception:
                    pass

    # 调整列宽
    for ws in [ws1, ws2, ws3, ws4]:
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 30)

    output_path = OUTPUT_DIR / f"wc2026_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(output_path)

    return {"file": str(output_path), "sheets": wb.sheetnames, "format": "Excel"}
