"""Run with: python main.py demo. See README.md for the other commands."""

import argparse
import copy
import csv
import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from bayes_model import build_model, evaluate_actions, export_cpts
from calendar_api import GoogleCalendar, LocalCalendar, event_bounds, google_service, upcoming_exams
from planner import create_plan, profile_evidence, validate_profile
from reports import text_report, write_html, write_plan_files


ROOT = Path(__file__).resolve().parent


def load_profile(path):
    profile = json.loads(Path(path).read_text())
    if not isinstance(profile, dict):
        raise ValueError("Profile must be a JSON object.")
    validate_profile(profile)
    return profile


def planning_time(profile, date_string=None):
    zone = ZoneInfo(profile.get("timezone", "America/Vancouver"))
    if date_string:
        # --date deliberately selects a simulated day at the opening of study hours.
        return datetime.combine(date.fromisoformat(date_string),
                                time.fromisoformat(profile.get("study_start", "09:00")), zone)
    return datetime.now(zone)


def get_calendar(args, timezone_name="America/Vancouver"):
    if args.calendar == "google":
        return GoogleCalendar(calendar_id=args.calendar_id)
    return LocalCalendar(args.calendar_file, timezone_name)


def use_calendar_exam(profile, calendar, now, event_id):
    timezone_name = profile.get("timezone", "America/Vancouver")
    exams = upcoming_exams(calendar, now, timezone_name)
    exam = next((event for event in exams if event.get("id") == event_id), None)
    if exam is None:
        raise ValueError("Exam event not found in the next 120 days. Run the exams command first.")
    exam_start, _ = event_bounds(exam, timezone_name)
    profile["exam_date"] = exam_start.date().isoformat()
    profile["exam_time"] = exam_start.strftime("%H:%M")
    profile["course"] = exam["summary"].split(":", 1)[1].strip() or profile["course"]
    return exam


def run_plan(args):
    profile = load_profile(args.profile)
    calendar = get_calendar(args, profile.get("timezone", "America/Vancouver"))
    now = planning_time(profile, args.date)
    if args.exam_event:
        use_calendar_exam(profile, calendar, now, args.exam_event)
    plan = create_plan(profile, now, calendar)
    if args.write:
        saved = calendar.upsert(plan["event"])
        plan["calendar_saved"] = True
        plan["calendar_source"] = args.calendar
        plan["calendar_event_url"] = saved.get("htmlLink")
    else:
        plan["calendar_saved"] = False
    write_plan_files(plan, args.output)
    print(text_report(plan))
    print(f"\n{'Saved to ' + args.calendar + ' calendar.' if args.write else 'Preview only. Add --write to save to the calendar.'}")
    print(f"Report and importable calendar file: {Path(args.output).resolve()}")


def demo_calendar_events(anchor):
    """Shift the sample lecture and exam together for a different demo date."""
    events = json.loads((ROOT / "examples" / "calendar.json").read_text())
    shift = anchor - date(2026, 12, 2)
    for event in events:
        for field in ["start", "end"]:
            original = datetime.fromisoformat(event[field]["dateTime"])
            event[field]["dateTime"] = (original + shift).isoformat()
    return events


def run_demo(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    plans = []
    anchor = date.fromisoformat(args.date)
    offsets = {"struggling": 2, "balanced": 5, "advanced": 14}
    calendar_demo = None

    for name, offset in offsets.items():
        profile = load_profile(ROOT / "examples" / f"{name}.json")
        profile["exam_date"] = (anchor + timedelta(days=offset)).isoformat()
        directory = output / name
        directory.mkdir(exist_ok=True)
        calendar = LocalCalendar(directory / "calendar.json", profile["timezone"])
        now = planning_time(profile, args.date)
        if name == "balanced":
            # This output calendar is generated from sample events on every run.
            lecture, exam = demo_calendar_events(anchor)
            calendar.path.write_text(json.dumps([lecture, exam], indent=2) + "\n")
            exam = use_calendar_exam(profile, calendar, now, exam["id"])
        else:
            calendar.path.write_text("[]\n")
        plan = create_plan(profile, now, calendar)
        calendar.upsert(plan["event"])
        plan["calendar_saved"] = True
        plan["calendar_source"] = "local"
        if name == "balanced":
            calendar_demo = {"lecture": lecture, "exam": exam, "session": plan["event"]}
        write_plan_files(plan, directory)
        plans.append(plan)
        print(text_report(plan) + "\n")

    # Controlled comparison: only the three concept difficulties change.
    base = load_profile(ROOT / "examples" / "balanced.json")
    base["exam_date"] = (anchor + timedelta(days=5)).isoformat()
    difficulty_plans = []
    for difficulty in ["easy", "hard"]:
        profile = copy.deepcopy(base)
        for concept in profile["concepts"]:
            concept["difficulty"] = difficulty
        plan = create_plan(profile, planning_time(profile, args.date), LocalCalendar(output / "empty.json"))
        # Names in the report identify the comparison; the evidence stays fixed.
        plan["student_name"] = f"Same student: all concepts {difficulty}"
        difficulty_plans.append(plan)

    # Replanning uses NEW observations, rather than inventing learning outcomes.
    profile = load_profile(ROOT / "examples" / "struggling.json")
    profile["exam_date"] = (anchor + timedelta(days=2)).isoformat()
    calendar = LocalCalendar(output / "replanning_calendar.json")
    calendar.path.write_text("[]\n")
    before = create_plan(profile, planning_time(profile, args.date), calendar)
    calendar.upsert(before["event"])
    profile["mastery"] = "high"
    profile["stress"] = "high"
    for concept in profile["concepts"]:
        concept["difficulty"] = "easy"
    after = create_plan(profile, planning_time(profile, args.date), calendar)
    calendar.upsert(after["event"])
    (output / "replanning.json").write_text(json.dumps({
        "before": before, "after": after,
        "same_event_id": before["event"]["id"] == after["event"]["id"],
        "event_count": len(calendar.all_events()),
    }, indent=2) + "\n")
    write_html(plans, output / "report.html", comparison_plans=difficulty_plans,
               calendar_demo=calendar_demo,
               calendar_links=[f"{name}/study_plan.ics" for name in offsets])
    (output / "scenarios.json").write_text(json.dumps(plans + difficulty_plans, indent=2) + "\n")
    lines = ["# Simulation results", "", f"Planning date: {args.date}. These runs use the local test calendar.", "",
             "| Scenario | Rest EU | Light EU | Intense EU | Choice |", "| --- | ---: | ---: | ---: | --- |"]
    for plan in plans + difficulty_plans:
        values = " | ".join(f"{action['expected_utility']:.2f}" for action in plan["actions"])
        lines.append(f"| {plan['student_name']} | {values} | {plan['chosen_action']} |")
    lines += ["", "## Calendar scheduling", "",
              "The balanced case imports the exam date and saves light review after the 9–11 AM lecture. "
              "The saved calendar contains the lecture, exam, and the new 11 AM–noon review.",
              "See [balanced/calendar.json](balanced/calendar.json).",
              "", "## Replanning", "",
              f"Updated observations change {before['chosen_action']} to {after['chosen_action']}. "
              "The same calendar event is updated; one event remains.", "",
              "The controlled easy/hard comparison holds mastery, stress, deadline, and utility weights fixed.",
              "The model's probabilities are handcrafted assumptions, not measured student outcomes."]
    (output / "results.md").write_text("\n".join(lines) + "\n")
    print(f"Controlled difficulty comparison: {difficulty_plans[0]['chosen_action']} → {difficulty_plans[1]['chosen_action']}")
    print(f"Updated evidence: {before['chosen_action']} → {after['chosen_action']} (one calendar event)")
    print(f"Open {output.resolve() / 'report.html'}")


def run_sensitivity(args):
    """Vary one utility weight and one CPT parameter around their defaults."""
    rows = []
    anchor = date.fromisoformat(args.date)
    for name, offset in [("struggling", 2), ("balanced", 5), ("advanced", 14)]:
        profile = load_profile(ROOT / "examples" / f"{name}.json")
        profile["exam_date"] = (anchor + timedelta(days=offset)).isoformat()
        evidence, _ = profile_evidence(profile, anchor)
        settings = [("stress_weight", weight, 0.07, weight) for weight in [0.5, 1.0, 1.5, 2.0]]
        settings += [("hard_penalty", penalty, penalty, 1.0) for penalty in [0.05, 0.07, 0.09]]
        for parameter, value, penalty, weight in settings:
            results = evaluate_actions(evidence, weight, model=build_model(hard_penalty=penalty))
            best = max(results, key=lambda result: result["expected_utility"])
            rows.append([name, parameter, value, best["action"],
                         *[f"{result['expected_utility']:.4f}" for result in results]])
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["scenario", "parameter", "value", "chosen_action", "rest_eu", "light_eu", "intense_eu"])
        writer.writerows(rows)
    print(f"Saved {len(rows)} sensitivity comparisons to {path.resolve()}")


def main():
    parser = argparse.ArgumentParser(description="Bayesian study planner for CPSC 329")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="Choose today's action and preview its calendar event")
    plan.add_argument("--profile", default="examples/balanced.json")
    plan.add_argument("--date", help="Simulated YYYY-MM-DD; otherwise use the current local time")
    plan.add_argument("--output", default="output/plan")
    plan.add_argument("--write", action="store_true", help="Save/update the selected calendar event")
    plan.add_argument("--exam-event", help="Use an Exam: calendar event's ID instead of the profile's exam date")
    demo = commands.add_parser("demo", help="Run reproducible offline student simulations")
    demo.add_argument("--date", default="2026-12-02")
    demo.add_argument("--output", default="output/demo")
    model = commands.add_parser("model", help="Export all ten complete CPTs as CSV files")
    model.add_argument("--output", default="output/cpts")
    sensitivity = commands.add_parser("sensitivity", help="Vary stress utility and a handcrafted CPT parameter")
    sensitivity.add_argument("--date", default="2026-12-02")
    sensitivity.add_argument("--output", default="output/sensitivity.csv")
    commands.add_parser("google-auth", help="Connect Google Calendar through desktop OAuth")
    exams = commands.add_parser("exams", help="List upcoming events with titles beginning Exam:")
    exams.add_argument("--timezone", default="America/Vancouver")
    exams.add_argument("--date", help="Optional simulated start date")
    for command in [plan, exams]:
        command.add_argument("--calendar", choices=["local", "google"], default="local")
        command.add_argument("--calendar-file", default="data/calendar.json")
        command.add_argument("--calendar-id", default="primary")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            run_plan(args)
        elif args.command == "demo":
            run_demo(args)
        elif args.command == "model":
            export_cpts(args.output)
            print(f"Exported ten CPTs to {Path(args.output).resolve()}")
        elif args.command == "sensitivity":
            run_sensitivity(args)
        elif args.command == "google-auth":
            google_service(allow_login=True)
            print("Google Calendar connected. Token saved locally; excluded from Git.")
        elif args.command == "exams":
            calendar = get_calendar(args, args.timezone)
            now = planning_time({"timezone": args.timezone}, args.date)
            found = upcoming_exams(calendar, now, args.timezone)
            for event in found:
                print(f"{event['id']} | {event['summary']} | {event['start']}")
            if not found:
                print("No upcoming exams found. Give exam events a title like 'Exam: CPSC 329'.")
    except (ValueError, KeyError, TypeError, OSError, ZoneInfoNotFoundError,
            GoogleAuthError, HttpError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
