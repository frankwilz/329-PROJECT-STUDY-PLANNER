"""Small text/HTML reports so a decision can be explained during the demo."""

import json
from html import escape
from pathlib import Path

from calendar_api import write_ics


def text_report(plan):
    lines = [f"{plan['student_name']} | {plan['course']}",
             f"Plan: {plan['planning_date']} | Exam in {plan['days_remaining']} days",
             "", "Action           Hours   P(pass)   P(high stress)   Expected utility   Fits"]
    for action in plan["actions"]:
        marker = "*" if action["action"] == plan["chosen_action"] else " "
        lines.append(f"{marker} {action['action']:<14} {action['hours']:>3}   "
                     f"{action['pass_probability']:>7.1%}   "
                     f"{action['high_stress_probability']:>13.1%}   "
                     f"{action['expected_utility']:>16.2f}   "
                     f"{'yes' if action['feasible'] else 'no'}")
    lines += ["", plan["explanation"], json.dumps(plan["event"]["start"])]
    for topic in plan["topics"]:
        lines.append(f"  {topic['concept']}: {topic['minutes']} minutes")
    return "\n".join(lines)


def write_plan_files(plan, output_directory):
    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    (directory / "plan.txt").write_text(text_report(plan) + "\n")
    write_ics(plan["event"], directory / "study_plan.ics")
    write_html([plan], directory / "report.html")


def write_html(plans, path):
    cards = []
    for plan in plans:
        rows = []
        for action in plan["actions"]:
            selected = action["action"] == plan["chosen_action"]
            rows.append(
                f'<tr class="{"selected" if selected else ""}"><td>{escape(action["label"])}'
                f'{" ✓" if selected else ""}</td><td>{action["hours"]}h</td>'
                f'<td>{action["pass_probability"]:.1%}</td>'
                f'<td>{action["high_stress_probability"]:.1%}</td>'
                f'<td>{action["expected_utility"]:.2f}</td>'
                f'<td>{"Yes" if action["feasible"] else "No"}</td></tr>'
            )
        chosen = next(action for action in plan["actions"] if action["action"] == plan["chosen_action"])
        topics = "".join(f'<li>{escape(topic["concept"])} <span>{topic["minutes"]} min</span></li>'
                         for topic in plan["topics"])
        evidence = " · ".join(f"{name}: {value}" for name, value in plan["evidence"].items())
        start = plan["event"]["start"].get("dateTime", plan["event"]["start"].get("date"))
        cards.append(f'''<article>
          <div class="eyebrow">{escape(plan['course'])} / {plan['days_remaining']} days to exam</div>
          <h2>{escape(plan['student_name'])}</h2>
          <div class="decision {plan['chosen_action']}">{escape(chosen['label'])} · {chosen['hours']} hours</div>
          <p>{escape(plan['explanation'])}</p>
          <div class="table-wrap"><table><thead><tr><th>Action</th><th>Time</th><th>Pass</th>
          <th>High stress</th><th>Utility</th><th>Fits</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
          <p class="evidence">{escape(evidence)} · stress weight: {plan['stress_weight']}</p>
          <h3>Calendar decision</h3><p>{escape(str(start))}</p>
          <ul>{topics or '<li>Recovery day. No study block; personal commitments stay in place.</li>'}</ul>
        </article>''')
    html = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>Bayesian Study Planner</title>
    <style>
    :root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#f4f2ed;color:#1f2935;
    font:16px/1.6 system-ui,sans-serif}header{background:#173c44;color:#fff;padding:48px max(24px,calc((100vw - 1100px)/2))}
    header p{max-width:680px;color:#d3e8e4}h1{font-size:clamp(30px,4vw,48px);line-height:1.15;margin:12px 0}
    main{max-width:1150px;margin:32px auto;padding:0 24px}article{background:#fff;border:1px solid #deded8;
    padding:28px;border-radius:16px;margin-bottom:24px;box-shadow:0 5px 20px #182d3410}
    h2{font-size:27px;margin:8px 0 16px}h3{font-size:15px;margin:22px 0 0}.eyebrow{font-size:12px;
    font-weight:700;text-transform:uppercase;letter-spacing:.12em;color:#52747a}.decision{display:inline-block;
    border-radius:7px;padding:7px 14px;font-weight:700}.intense{color:#8e3a25;background:#fff0e8}
    .light{color:#235084;background:#e9f2ff}.rest{color:#22634a;background:#e7f5ec}table{width:100%;
    border-collapse:collapse;text-align:left;font-size:14px}th,td{padding:12px;border-bottom:1px solid #e8e9e6}
    th{color:#68747b;font-size:12px;text-transform:uppercase}.selected{background:#f0f7f4;font-weight:650}
    .table-wrap{overflow:auto}.evidence{font-size:12px;color:#647078}ul{padding:0;list-style:none}
    li{padding:7px 0;border-bottom:1px solid #f0f0eb}li span{float:right;color:#647078}
    footer{padding:24px 0 40px;color:#647078;font-size:13px}.formula{padding:14px 20px;background:#e8eeeb;
    border-radius:8px;font-family:monospace}@media print{header{padding:20px;background:white;color:black}
    header p{color:#333}article{break-inside:avoid;box-shadow:none}body{background:white}}
    </style></head><body><header><div class="eyebrow" style="color:#b2d4ce">CPSC 329 · Decision systems</div>
    <h1>A study plan with a reason.</h1><p>Ten Bayesian variables. Three possible actions.
    Each recommendation balances predicted exam success, student stress, and time.</p></header><main>
    <p class="formula">U = 100 × pass − stress_weight × stress_cost − 1.2 × study_hours</p>
    ''' + "".join(cards) + '''<footer>Exact inference: pgmpy VariableElimination.
    Probabilities come from handcrafted CPTs for a course demonstration.
    These are one-day decisions; update the evidence and replan as the student changes.</footer>
    </main></body></html>'''
    Path(path).write_text(html)
