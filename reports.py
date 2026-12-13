"""Small text/HTML reports so a decision can be explained during the demo."""

import json
from datetime import date, datetime
from html import escape
from os.path import relpath
from pathlib import Path
from urllib.parse import quote

from calendar_api import write_ics


ASSETS = Path(__file__).resolve().parent / "assets"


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
    write_html([plan], directory / "report.html", calendar_links=["study_plan.ics"])


def display_date(value):
    day = date.fromisoformat(value)
    return f"{day:%b} {day.day}, {day.year}"


def display_time(value):
    return datetime.fromisoformat(value).strftime("%I:%M %p").lstrip("0")


def calendar_summary(event):
    start = event["start"]
    if "date" in start:
        return f"All day · {display_date(start['date'])}", "No study session scheduled."
    end = event["end"]
    time_range = f"{display_time(start['dateTime'])}–{display_time(end['dateTime'])}"
    local_date = display_date(start["dateTime"][:10])
    timezone = start.get("timeZone", "").replace("_", " ")
    return time_range, f"{local_date} · {timezone}" if timezone else local_date


def probability_cell(value, style):
    percentage = f"{value:.1%}"
    return (f'<td><div class="probability {style}">'
            f'<span class="probability-track" aria-hidden="true"><i style="width:{percentage}"></i></span>'
            f'<span>{percentage}</span></div></td>')


def action_table(plan, section_id):
    rows = []
    for action in plan["actions"]:
        selected = action["action"] == plan["chosen_action"]
        recommendation = '<span class="row-pick">Chosen</span>' if selected else ""
        hours = f"{action['hours']} hr" if action["hours"] else "—"
        fits = "Yes" if action["feasible"] else "No"
        rows.append(f'''
            <tr class="{"selected" if selected else ""}">
              <th scope="row">{escape(action["label"])}{recommendation}</th>
              <td>{hours}</td>{probability_cell(action["pass_probability"], "pass")}
              {probability_cell(action["high_stress_probability"], "stress")}
              <td>{action["expected_utility"]:.2f}</td><td>{fits}</td>
            </tr>''')
    return f'''
        <div class="table-wrap" role="region" tabindex="0" aria-labelledby="{section_id}-compare">
          <table>
            <thead><tr><th scope="col">Action</th><th scope="col">Time</th>
              <th scope="col">Pass chance</th><th scope="col">High stress</th>
              <th scope="col">Utility</th><th scope="col">Fits today</th></tr></thead>
            <tbody>{"".join(rows)}</tbody>
          </table>
        </div>'''


def plan_card(plan, section_id, calendar_link=None, show_comparison=False):
    chosen = next(action for action in plan["actions"] if action["action"] == plan["chosen_action"])
    schedule, schedule_note = calendar_summary(plan["event"])
    days = plan["days_remaining"]
    deadline = "Exam today" if days == 0 else f"Exam in {days} {'day' if days == 1 else 'days'}"
    exam_date = display_date(plan["exam_date"])
    evidence = plan["evidence"]
    topics = []
    for index, concept in enumerate(plan["concepts"]):
        duration = ""
        if plan["topics"]:
            duration = f'<strong>{plan["topics"][index]["minutes"]} min</strong>'
        difficulty = escape(concept["difficulty"].capitalize())
        topics.append(f'<li><span>{escape(concept["name"])} <small>{difficulty}</small></span>{duration}</li>')

    download = ""
    if calendar_link:
        download = f'<a class="calendar-link" href="{escape(calendar_link, quote=True)}" download>Download calendar event <span aria-hidden="true">↓</span></a>'
    calendar_status = ""
    if plan.get("calendar_saved"):
        source = {"google": "Google Calendar", "local": "local calendar"}.get(
            plan.get("calendar_source"), "calendar")
        calendar_status = f'<span class="calendar-status">Saved to {source}</span>'
    elif plan.get("calendar_saved") is False:
        calendar_status = '<span class="calendar-status">Calendar preview</span>'

    return f'''
      <article class="plan-card" id="{section_id}" aria-labelledby="{section_id}-title">
        <header class="plan-header">
          <div>
            <p class="course">{escape(plan["course"])} · Exam {escape(exam_date)}</p>
            <h3 id="{section_id}-title">{escape(plan["student_name"])}</h3>
          </div>
          <span class="deadline">{deadline}</span>
        </header>
        <div class="plan-body">
          <div class="recommendation {chosen["action"]}">
            <p class="field-label">Recommended action</p>
            <p class="action-name">{escape(chosen["label"])}</p>
            <p class="schedule">{escape(schedule)}</p>
            <p class="schedule-note">{escape(schedule_note)}</p>
            {download}
            {calendar_status}
          </div>
          <div class="plan-details">
            <dl class="metrics">
              <div><dt>Predicted pass</dt><dd>{chosen["pass_probability"]:.1%}</dd></div>
              <div><dt>High stress</dt><dd>{chosen["high_stress_probability"]:.1%}</dd></div>
              <div><dt>Expected utility</dt><dd>{chosen["expected_utility"]:.2f}</dd></div>
            </dl>
            <h4>{"Study topics" if plan["topics"] else "Exam topics"}</h4>
            <ul class="topics">{"".join(topics)}</ul>
          </div>
        </div>
        <details {"open" if show_comparison else ""}>
          <summary id="{section_id}-compare">Compare action scores <span>3 actions</span></summary>
          <div class="comparison-body">
            <p>{escape(plan["explanation"])}</p>
            <p class="inputs">Current mastery: {escape(evidence["Mastery"])} · Current stress:
              {escape(evidence["StressNow"])} · Stress weight: {plan["stress_weight"]:g}</p>
            {action_table(plan, section_id)}
          </div>
        </details>
      </article>'''


def calendar_demo_section(calendar):
    lecture = calendar["lecture"]
    review = calendar["session"]
    exam = calendar["exam"]
    lecture_time, _ = calendar_summary(lecture)
    review_time, _ = calendar_summary(review)
    exam_date = display_date(exam["start"]["dateTime"][:10])
    exam_time = display_time(exam["start"]["dateTime"])
    review_day = display_date(review["start"]["dateTime"][:10])
    return f'''
    <section class="comparison-section" id="calendar" aria-labelledby="calendar-title">
      <h2 id="calendar-title">Calendar scheduling</h2>
      <p class="section-note">The planner reads the exam and saves the balanced student's review
        in the first available hour after the lecture.</p>
      <div class="calendar-panel">
        <div>
          <p class="panel-label">{escape(review_day)} · Local demo calendar</p>
          <ol class="timeline">
            <li><span class="timeline-time">{escape(lecture_time)}</span>
              <div><strong>{escape(lecture["summary"])}</strong><span>Existing commitment</span></div></li>
            <li class="new-event"><span class="timeline-time">{escape(review_time)}</span>
              <div><strong>{escape(review["summary"])}</strong><span>Scheduled by the planner</span></div></li>
          </ol>
        </div>
        <div class="calendar-exam">
          <p class="panel-label">Upcoming exam</p>
          <strong>{escape(exam["summary"].split(":", 1)[-1].strip())}</strong>
          <p>{escape(exam_date)} · {escape(exam_time)}</p>
          <div class="panel-links">
            <a href="balanced/study_plan.ics" download>Download review <span aria-hidden="true">↓</span></a>
            <a href="balanced/calendar.json">View saved calendar <span aria-hidden="true">↗</span></a>
          </div>
        </div>
      </div>
      <p class="replanning-note">When updated evidence favors rest, the planner replaces its study block with a recovery note.
        <a href="replanning.json">See the before and after</a>.</p>
    </section>'''


def write_html(plans, path, *, calendar_links=None, comparison_plans=(), calendar_demo=None):
    path = Path(path)
    photo_url = quote(relpath(ASSETS / "campus-background.png", path.resolve().parent))
    styles = (ASSETS / "report.css").read_text(encoding="utf-8")
    demo = len(plans) > 1 or bool(comparison_plans)
    links = calendar_links if calendar_links is not None else [None] * len(plans)

    cards = []
    shortcuts = []
    for number, (plan, calendar_link) in enumerate(zip(plans, links, strict=True), start=1):
        section_id = f"scenario-{number}"
        cards.append(plan_card(plan, section_id, calendar_link, show_comparison=number == 1))
        chosen = next(action for action in plan["actions"] if action["action"] == plan["chosen_action"])
        shortcuts.append(f'''
          <a class="scenario-link {chosen["action"]}" href="#{section_id}">
            <strong>{escape(plan["student_name"])} <span class="shortcut-arrow" aria-hidden="true">↗</span></strong>
            <span>{escape(chosen["label"])} · {chosen["hours"]} hr</span>
          </a>''')

    navigation = ""
    comparison_section = ""
    calendar_section = calendar_demo_section(calendar_demo) if calendar_demo else ""
    page_links = ['<a href="#plans">Scenarios</a>'] if demo else []
    if demo:
        navigation = f'<nav class="scenario-nav" aria-label="Jump to a student scenario">{"".join(shortcuts)}</nav>'
    if calendar_demo:
        page_links.append('<a href="#calendar">Calendar</a>')
    if comparison_plans:
        page_links.append('<a href="#difficulty">Difficulty</a>')
        comparison_cards = "".join(plan_card(plan, f"difficulty-{number}")
                                   for number, plan in enumerate(comparison_plans, start=1))
        comparison_section = f'''
        <section class="comparison-section" id="difficulty" aria-labelledby="difficulty-title">
          <h2 id="difficulty-title">How difficulty changes the plan</h2>
          <p class="section-note">The same student has the same mastery, stress, and exam date in both cases.</p>
          <div class="difficulty-grid">{comparison_cards}</div>
        </section>'''

    intro = ("See how exam timing, mastery, and stress can lead to intensive study, a short review, or rest."
             if demo else "See what to schedule today and how it compares with the other options.")
    section_label = "Student scenarios" if demo else "Today's plan"
    date_label = display_date(plans[0]["planning_date"])
    hero_second_link = ('<a class="hero-link secondary" href="#calendar">See the calendar</a>'
                        if calendar_demo else "")
    html = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bayesian Study Planner{ " · Demo" if demo else ""}</title>
  <style>{styles}</style>
</head>
<body>
  <a class="skip-link" href="#plans">Skip to study plans</a>
  <header class="hero" style="--campus-photo: url('{photo_url}')">
    <div class="container masthead">
      <a href="#" class="brand"><span class="brand-mark" aria-hidden="true"></span>Study Planner</a>
      <nav aria-label="Report sections">{"".join(page_links)}</nav>
    </div>
    <div class="container hero-inner">
      <p class="hero-label">CPSC 329 · {date_label}</p>
      <h1>Bayesian<br>Study Planner</h1>
      <p class="hero-intro">{intro}</p>
      <div class="hero-links">
        <a class="hero-link" href="#plans">{"Explore scenarios" if demo else "View my plan"} <span aria-hidden="true">↓</span></a>
        {hero_second_link}
      </div>
    </div>
  </header>
  <main class="container">
    <section id="plans" aria-labelledby="plans-title">
      <h2 id="plans-title">{section_label}</h2>
      {'<p class="section-note">Pick a student to see the recommendation, study topics, and the tradeoff behind it.</p>' if demo else ''}
      {navigation}
      {"".join(cards)}
    </section>
    {calendar_section}
    {comparison_section}
    <footer>
      <details>
        <summary>How the planner scores actions</summary>
        <p>The model estimates the chance of passing and the risk of high stress for each action.
        Expected utility rewards exam success and subtracts the costs of stress and study time.
        The planner picks the highest scoring action that fits today.</p>
      </details>
      <p>Probabilities are estimates from a handcrafted course model.</p>
    </footer>
  </main>
</body>
</html>
'''
    lines = [line.rstrip() for line in html.splitlines()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
