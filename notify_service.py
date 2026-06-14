"""
notify_service.py — 赛前自动推送服务
生成预测+简报，写入推送队列，支持 HTML 格式化输出
"""
import json
import os
import hashlib
import time
from datetime import datetime, timedelta

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

PUSH_QUEUE_PATH = os.path.join(DATA_DIR, "push_queue.json")


def _load_queue():
    """加载推送队列"""
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(PUSH_QUEUE_PATH):
        with open(PUSH_QUEUE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"pushes": [], "generated_at": None}


def _save_queue(queue):
    """保存推送队列"""
    os.makedirs(DATA_DIR, exist_ok=True)
    queue["updated_at"] = datetime.now().isoformat()
    with open(PUSH_QUEUE_PATH, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False, indent=2)


def _get_schedule():
    """从 live_score.py 获取完整赛程"""
    try:
        from live_score import get_full_schedule
        return get_full_schedule()
    except Exception as e:
        return []


def _generate_push_id(match_id):
    """生成推送唯一 ID"""
    ts = datetime.now().strftime("%Y%m%d%H%M")
    h = hashlib.md5(f"{match_id}_{ts}_{time.time()}".encode()).hexdigest()[:8]
    return f"push_{h}"


def check_upcoming_matches(hours_before=2):
    """
    扫描所有即将开始的比赛（距离开始 < hours_before 小时），
    为每场比赛：调用模型融合预测 + 生成简报 + 写入推送队列。

    返回: {"generated": N, "pushes": [...]}
    """
    schedule = _get_schedule()
    now = datetime.now()
    upcoming = []

    for m in schedule:
        if m.get("status") != "upcoming":
            continue
        try:
            match_dt = datetime.strptime(f"{m['date']}T{m.get('time', '15:00')}", "%Y-%m-%dT%H:%M")
        except Exception:
            continue
        diff = (match_dt - now).total_seconds() / 3600
        if 0 <= diff <= hours_before:
            upcoming.append(m)

    queue = _load_queue()
    existing_ids = {p.get("match_id") for p in queue["pushes"]}
    generated = 0

    for m in upcoming:
        if m["match_id"] in existing_ids:
            continue  # 已生成，跳过

        team_a = m["team_a"]
        team_b = m["team_b"]
        push_id = _generate_push_id(m["match_id"])

        # 1. 调用融合模型预测
        try:
            from model_fusion import fused_predict
            pred = fused_predict(team_a, team_b, match_date=m["date"], venue=m.get("venue"))
            probabilities = pred.get("probabilities", {})
            decomposition = pred.get("decomposition", [])
            base_probs = pred.get("base_probabilities", {})
        except Exception:
            from app import predict_match_poisson
            base = predict_match_poisson(team_a, team_b, neutral=True)
            probabilities = base.get("probabilities", {})
            decomposition = []
            base_probs = probabilities

        # 2. 生成简报
        try:
            from match_briefing import generate_briefing
            briefing = generate_briefing(team_a, team_b, match_date=m["date"])
        except Exception:
            briefing = f"赛前简报：{team_a} vs {team_b}\n\n预测数据已就绪，请查看详情。"

        # 3. 写入队列
        push_entry = {
            "push_id": push_id,
            "match_id": m["match_id"],
            "team_a": team_a,
            "team_b": team_b,
            "match_date": m["date"],
            "match_time": m.get("time", "15:00"),
            "group": m.get("group", ""),
            "stage": m.get("stage", "Group"),
            "venue": m.get("venue", ""),
            "probabilities": probabilities,
            "base_probabilities": base_probs,
            "decomposition": decomposition,
            "briefing": briefing,
            "pushed": False,
            "pushed_at": None,
            "generated_at": datetime.now().isoformat()
        }

        queue["pushes"].append(push_entry)
        generated += 1

    if generated > 0:
        queue["generated_at"] = datetime.now().isoformat()
        _save_queue(queue)

    return {
        "generated": generated,
        "total_upcoming": len(upcoming),
        "pushes": _get_pending_list(queue)
    }


def get_pending_pushes():
    """获取所有待推送列表"""
    queue = _load_queue()
    return _get_pending_list(queue)


def _get_pending_list(queue):
    """提取待推送列表"""
    pending = [p for p in queue["pushes"] if not p.get("pushed")]
    # 按比赛日期排序
    pending.sort(key=lambda x: x.get("match_date", ""))
    return {
        "total": len(pending),
        "generated_at": queue.get("generated_at"),
        "pushes": pending
    }


def mark_pushed(push_id):
    """标记某条推送为已发送"""
    queue = _load_queue()
    for p in queue["pushes"]:
        if p["push_id"] == push_id:
            p["pushed"] = True
            p["pushed_at"] = datetime.now().isoformat()
            _save_queue(queue)
            return {"status": "ok", "push_id": push_id, "pushed_at": p["pushed_at"]}
    return {"status": "error", "message": f"未找到推送: {push_id}"}


def generate_match_alert_html(match_id):
    """
    生成可嵌入邮件/微信的 HTML 报告

    返回包含完整样式的 HTML 字符串。
    """
    queue = _load_queue()
    target = None
    for p in queue["pushes"]:
        if p["match_id"] == match_id:
            target = p
            break

    if not target:
        # 尝试实时生成
        schedule = _get_schedule()
        m = None
        for s in schedule:
            if s["match_id"] == match_id:
                m = s
                break
        if not m:
            return "<p style='color:red;'>未找到比赛: {}</p>".format(match_id)

        team_a, team_b = m["team_a"], m["team_b"]
        try:
            from model_fusion import fused_predict
            pred = fused_predict(team_a, team_b, match_date=m["date"], venue=m.get("venue"))
            probs = pred.get("probabilities", {})
            decomp = pred.get("decomposition", [])
        except Exception:
            from app import predict_match_poisson
            base = predict_match_poisson(team_a, team_b, neutral=True)
            probs = base.get("probabilities", {})
            decomp = []
        try:
            from match_briefing import generate_briefing
            briefing_text = generate_briefing(team_a, team_b, match_date=m["date"])
        except Exception:
            briefing_text = ""
        target = {
            "team_a": team_a, "team_b": team_b,
            "match_date": m["date"], "match_time": m.get("time", "15:00"),
            "group": m.get("group", ""), "stage": m.get("stage", "Group"),
            "venue": m.get("venue", ""),
            "probabilities": probs,
            "decomposition": decomp,
            "briefing": briefing_text
        }

    team_a = target["team_a"]
    team_b = target["team_b"]
    probs = target.get("probabilities", {})
    decomp = target.get("decomposition", [])
    briefing_text = target.get("briefing", "")

    # 确定推荐结果
    max_key = max(probs, key=probs.get) if probs else None
    key_labels = {"win_a": f"{team_a} 胜", "draw": "平局", "win_b": f"{team_b} 胜"}
    recommendation = key_labels.get(max_key, "数据不足") if max_key else "数据不足"

    # 生成分解条 HTML
    decomp_html = ""
    for d in decomp:
        color = "#4ade80" if "+" in d.get("team_a_adjustment", "") else (
            "#f87171" if "-" in d.get("team_a_adjustment", "") else "#f0c850")
        decomp_html += f"""
        <div style="display:flex;align-items:center;margin-bottom:4px;font-size:13px;">
          <span style="width:100px;color:#8892b0;">{d['model']}</span>
          <span style="color:{color};font-weight:700;">{d.get('team_a_adjustment', '')}</span>
          <span style="color:#8892b0;margin-left:8px;font-size:11px;">{d.get('description', '')}</span>
        </div>"""

    # 简报段落转为 HTML
    briefing_html = ""
    if briefing_text:
        for line in str(briefing_text).split("\n")[:30]:
            line = line.strip()
            if not line:
                briefing_html += "<br>"
            elif line.startswith("##"):
                briefing_html += f"<h3 style='color:#f0c850;margin:12px 0 6px;font-size:15px;'>{line.lstrip('# ')}</h3>"
            elif line.startswith("#"):
                briefing_html += f"<h2 style='color:#f0c850;margin:16px 0 8px;font-size:16px;'>{line.lstrip('# ')}</h2>"
            elif line.startswith("-"):
                briefing_html += f"<li style='color:#ccd6f6;font-size:13px;margin:2px 0;'>{line.lstrip('- ')}</li>"
            else:
                briefing_html += f"<p style='color:#a8b2d1;font-size:13px;margin:4px 0;'>{line}</p>"

    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>2026世界超大杯 — {team_a} vs {team_b}</title>
<style>
  body{{margin:0;padding:0;background:#0a0f1e;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#ccd6f6;}}
  .container{{max-width:680px;margin:0 auto;padding:20px;}}
  .header{{text-align:center;padding:24px 0;border-bottom:1px solid #1e2a45;margin-bottom:20px;}}
  .header h1{{color:#f0c850;font-size:22px;margin:0;}}
  .header .sub{{color:#8892b0;font-size:13px;margin-top:6px;}}
  .match-card{{background:#131b2f;border:1px solid #1e2a45;border-radius:14px;padding:24px;text-align:center;margin-bottom:16px;}}
  .match-card .teams{{font-size:24px;font-weight:800;color:#f0c850;margin-bottom:8px;}}
  .match-card .info{{font-size:13px;color:#8892b0;}}
  .prob-section{{background:#131b2f;border:1px solid #1e2a45;border-radius:14px;padding:20px;margin-bottom:16px;}}
  .prob-section h3{{color:#f0c850;font-size:16px;margin:0 0 12px;}}
  .prob-bars{{display:flex;flex-direction:column;gap:8px;}}
  .prob-row{{display:flex;align-items:center;gap:12px;}}
  .prob-row .label{{width:80px;font-size:14px;color:#8892b0;text-align:right;}}
  .prob-row .bar-wrap{{flex:1;height:10px;background:rgba(255,255,255,0.06);border-radius:5px;overflow:hidden;}}
  .prob-row .bar-fill{{height:100%;border-radius:5px;transition:width .5s;}}
  .prob-row .value{{width:48px;font-size:14px;font-weight:700;text-align:left;}}
  .recommendation{{background:linear-gradient(135deg,#f0c85020,#f0c85008);border:1px solid #f0c850;border-radius:12px;padding:14px 20px;text-align:center;margin-bottom:16px;}}
  .recommendation .rec-label{{font-size:12px;color:#f0c850;margin-bottom:4px;}}
  .recommendation .rec-value{{font-size:18px;font-weight:800;color:#f0c850;}}
  .decomp-section{{background:#131b2f;border:1px solid #1e2a45;border-radius:14px;padding:20px;margin-bottom:16px;}}
  .decomp-section h3{{color:#f0c850;font-size:16px;margin:0 0 12px;}}
  .briefing-section{{background:#131b2f;border:1px solid #1e2a45;border-radius:14px;padding:20px;margin-bottom:16px;}}
  .briefing-section h3{{color:#f0c850;font-size:16px;margin:0 0 12px;}}
  .footer{{text-align:center;padding:20px;color:#495670;font-size:12px;border-top:1px solid #1e2a45;margin-top:20px;}}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>2026世界超大杯</h1>
    <div class="sub">AI 赛前预测推送 · {target['match_date']} {target.get('match_time', '')}</div>
  </div>

  <div class="match-card">
    <div class="teams">{team_a} vs {team_b}</div>
    <div class="info">
      {target.get('group', '')}组 · {target.get('stage', 'Group')}
      {" · " + target.get('venue', '') if target.get('venue') else ''}
    </div>
  </div>

  <div class="recommendation">
    <div class="rec-label">模型推荐</div>
    <div class="rec-value">{recommendation}（概率 {probs.get(max_key, '—')}%）</div>
  </div>

  <div class="prob-section">
    <h3>预测概率</h3>
    <div class="prob-bars">
      <div class="prob-row">
        <span class="label">{team_a} 胜</span>
        <div class="bar-wrap"><div class="bar-fill" style="width:{probs.get('win_a', 0)}%;background:linear-gradient(90deg,#4ade80,#22c55e);"></div></div>
        <span class="value" style="color:#4ade80;">{probs.get('win_a', '—')}%</span>
      </div>
      <div class="prob-row">
        <span class="label">平局</span>
        <div class="bar-wrap"><div class="bar-fill" style="width:{probs.get('draw', 0)}%;background:linear-gradient(90deg,#a78bfa,#7c3aed);"></div></div>
        <span class="value" style="color:#a78bfa;">{probs.get('draw', '—')}%</span>
      </div>
      <div class="prob-row">
        <span class="label">{team_b} 胜</span>
        <div class="bar-wrap"><div class="bar-fill" style="width:{probs.get('win_b', 0)}%;background:linear-gradient(90deg,#38bdf8,#0ea5e9);"></div></div>
        <span class="value" style="color:#38bdf8;">{probs.get('win_b', '—')}%</span>
      </div>
    </div>
  </div>

  {"<div class='decomp-section'><h3>因子贡献分解</h3>" + decomp_html + "</div>" if decomp else ""}

  {"<div class='briefing-section'><h3>赛前简报</h3>" + briefing_html + "</div>" if briefing_text else ""}

  <div class="footer">
    2026世界超大杯 | Elo + Poisson + 贝叶斯校准 | 仅供娱乐参考<br>
    生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
  </div>
</div>
</body>
</html>"""

    return html


def generate_all_upcoming(hours=24):
    """为未来 hours 小时内所有比赛生成推送"""
    schedule = _get_schedule()
    now = datetime.now()
    target_matches = []

    for m in schedule:
        if m.get("status") != "upcoming":
            continue
        try:
            match_dt = datetime.strptime(
                f"{m['date']}T{m.get('time', '15:00')}", "%Y-%m-%dT%H:%M")
        except Exception:
            continue
        diff = (match_dt - now).total_seconds() / 3600
        if 0 <= diff <= hours:
            target_matches.append(m)

    queue = _load_queue()
    existing_ids = {p.get("match_id") for p in queue["pushes"]}
    results = []

    for m in target_matches:
        if m["match_id"] in existing_ids:
            continue
        team_a, team_b = m["team_a"], m["team_b"]
        push_id = _generate_push_id(m["match_id"])

        try:
            from model_fusion import fused_predict
            pred = fused_predict(team_a, team_b, match_date=m["date"], venue=m.get("venue"))
            probs = pred.get("probabilities", {})
            decomp = pred.get("decomposition", [])
            base_probs = pred.get("base_probabilities", {})
        except Exception:
            from app import predict_match_poisson
            base = predict_match_poisson(team_a, team_b, neutral=True)
            probs = base.get("probabilities", {})
            decomp = []
            base_probs = probs

        try:
            from match_briefing import generate_briefing
            briefing = generate_briefing(team_a, team_b, match_date=m["date"])
        except Exception:
            briefing = ""

        push_entry = {
            "push_id": push_id,
            "match_id": m["match_id"],
            "team_a": team_a,
            "team_b": team_b,
            "match_date": m["date"],
            "match_time": m.get("time", "15:00"),
            "group": m.get("group", ""),
            "stage": m.get("stage", "Group"),
            "venue": m.get("venue", ""),
            "probabilities": probs,
            "base_probabilities": base_probs,
            "decomposition": decomp,
            "briefing": briefing,
            "pushed": False,
            "pushed_at": None,
            "generated_at": datetime.now().isoformat()
        }
        queue["pushes"].append(push_entry)
        results.append(push_entry)

    if results:
        queue["generated_at"] = datetime.now().isoformat()
        _save_queue(queue)

    return {
        "generated": len(results),
        "total_target": len(target_matches),
        "pushes": [{
            "push_id": r["push_id"],
            "match_id": r["match_id"],
            "team_a": r["team_a"],
            "team_b": r["team_b"],
            "match_date": r["match_date"],
            "match_time": r["match_time"],
            "group": r["group"]
        } for r in results]
    }


if __name__ == "__main__":
    # 测试
    result = check_upcoming_matches(hours_before=48)
    print(json.dumps(result, indent=2, ensure_ascii=False))
