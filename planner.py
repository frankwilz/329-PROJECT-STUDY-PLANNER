"""Validate observations, evaluate actions, and find a calendar time today."""

import math
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from bayes_model import STATES, evaluate_actions
from calendar_api import OWNER, event_bounds, is_our_event, planner_event_id


def validate_profile(profile):
    for field in ["student_name", "course", "exam_date", "mastery", "stress", "concepts"]:
        if field not in profile:
            raise ValueError(f"Profile is missing '{field}'.")
    for field in ["student_name", "course"]:
        if not isinstance(profile[field], str) or not profile[field].strip():
            raise ValueError(f"'{field}' must be a nonempty string.")
    if profile["mastery"] not in STATES["Mastery"]:
        raise ValueError("Mastery must be low, medium, or high.")
    if profile["stress"] not in STATES["StressNow"]:
        raise ValueError("Stress must be low, medium, or high.")
    concepts = profile["concepts"]
    if not isinstance(concepts, list) or len(concepts) != 3:
        raise ValueError("Provide exactly three concepts to keep the network at ten variables.")
    for concept in concepts:
        if not isinstance(concept, dict) or not isinstance(concept.get("name"), str) or not concept["name"].strip():
            raise ValueError("Every concept needs a nonempty name.")
        if concept.get("difficulty") not in ["easy", "hard"]:
            raise ValueError("Concept difficulty must be easy or hard.")
    if len({concept["name"].strip().lower() for concept in concepts}) != 3:
        raise ValueError("Use three different concept names.")
    ZoneInfo(profile.get("timezone", "America/Vancouver"))
    date.fromisoformat(profile["exam_date"])
    exam_time = time.fromisoformat(profile.get("exam_time", "09:00"))
    if exam_time.tzinfo:
        raise ValueError("Exam time must be local; set the timezone separately.")
    start = time.fromisoformat(profile.get("study_start", "09:00"))
    end = time.fromisoformat(profile.get("study_end", "21:00"))
    if end <= start or start.tzinfo or end.tzinfo:
        raise ValueError("Study hours must be local times with end after start on the same day.")
    weight = profile.get("stress_weight", 1.0)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight < 0:
        raise ValueError("Stress weight must be a finite, nonnegative number.")


def exam_datetime(profile):
    return datetime.combine(date.fromisoformat(profile["exam_date"]),
                            time.fromisoformat(profile.get("exam_time", "09:00")),
                            ZoneInfo(profile.get("timezone", "America/Vancouver")))


def profile_evidence(profile, planning_date):
    days = (date.fromisoformat(profile["exam_date"]) - planning_date).days
    if days < 0:
        raise ValueError("The exam date has already passed.")
    evidence = {f"Difficulty{index}": concept["difficulty"]
                for index, concept in enumerate(profile["concepts"], start=1)}
    evidence.update(Mastery=profile["mastery"], StressNow=profile["stress"],
                    DaysRemaining="urgent" if days <= 2 else "soon" if days <= 7 else "plenty")
    return evidence, days


def find_slot(hours, planning_date, profile, events, now, event_id):
    zone = ZoneInfo(profile.get("timezone", "America/Vancouver"))
    start = datetime.combine(planning_date, time.fromisoformat(profile.get("study_start", "09:00")), zone)
    end = datetime.combine(planning_date, time.fromisoformat(profile.get("study_end", "21:00")), zone)
    end = min(end, exam_datetime(profile) - timedelta(minutes=30))
    candidate = max(start, now.astimezone(zone))
    # Use half-hour boundaries, never scheduling earlier than the current time.
    candidate = candidate.replace(second=0, microsecond=0)
    if candidate < max(start, now.astimezone(zone)):
        candidate += timedelta(minutes=1)
    if candidate.minute % 30:
        candidate += timedelta(minutes=30 - candidate.minute % 30)
    busy = []
    for event in events:
        if (event.get("status") == "cancelled" or event.get("transparency") == "transparent"
                or is_our_event(event, event_id)):
            continue
        busy.append(event_bounds(event, profile.get("timezone", "America/Vancouver")))
    while candidate + timedelta(hours=hours) <= end:
        finish = candidate + timedelta(hours=hours)
        if all(finish <= busy_start or candidate >= busy_end for busy_start, busy_end in busy):
            return candidate, finish
        candidate += timedelta(minutes=30)
    return None


def allocate_topics(concepts, hours):
    """Prioritize hard concepts; allocations sum exactly to available minutes."""
    if hours == 0:
        return []
    total_minutes = hours * 60
    weights = [2 if concept["difficulty"] == "hard" else 1 for concept in concepts]
    minutes = [int(total_minutes * weight / sum(weights)) for weight in weights]
    for index in range(total_minutes - sum(minutes)):
        minutes[index] += 1
    return [{"concept": concept["name"], "minutes": duration}
            for concept, duration in zip(concepts, minutes)]


def create_plan(profile, now, calendar):
    validate_profile(profile)
    if now.tzinfo is None:
        raise ValueError("Planning time must include a timezone.")
    zone = ZoneInfo(profile.get("timezone", "America/Vancouver"))
    now = now.astimezone(zone)
    if exam_datetime(profile) <= now:
        raise ValueError("The exam has already started or passed.")
    planning_date = now.date()
    evidence, days = profile_evidence(profile, planning_date)
    event_id = planner_event_id(profile, planning_date)
    day_start = datetime.combine(planning_date, time.min, zone)
    events = calendar.list_events(day_start, day_start + timedelta(days=1))
    results = evaluate_actions(evidence, profile.get("stress_weight", 1.0))
    slots = {}
    for result in results:
        action = result["action"]
        if action == "rest":
            result["feasible"] = True
        else:
            slots[action] = find_slot(result["hours"], planning_date, profile, events, now, event_id)
            result["feasible"] = slots[action] is not None
        result["reason"] = "Available" if result["feasible"] else "No conflict-free block fits before the deadline."
    # Stable tie-breaking favors fewer hours (ACTIONS is ordered rest, light, intense).
    chosen = max((result for result in results if result["feasible"]),
                 key=lambda result: result["expected_utility"])
    theoretical_best = max(results, key=lambda result: result["expected_utility"])
    topics = allocate_topics(profile["concepts"], chosen["hours"])
    description = (f"Bayesian decision for {profile['course']}; exam {profile['exam_date']}.\n"
                   f"Expected utility: {chosen['expected_utility']:.2f}; "
                   f"P(pass): {chosen['pass_probability']:.1%}; "
                   f"P(high stress): {chosen['high_stress_probability']:.1%}.\n")
    if topics:
        description += "\n".join(f"{topic['concept']}: {topic['minutes']} minutes" for topic in topics)
        if chosen["action"] == "intense":
            description += "\nFive-hour block includes short breaks within each topic allocation."
    else:
        description += "Recovery day: no planner study block. Existing personal commitments remain."
    event = {
        "id": event_id,
        "summary": f"{chosen['label']}: {profile['course']}",
        "description": description,
        "extendedProperties": {"private": {"owner": OWNER, "action": chosen["action"]}},
        "transparency": "transparent" if chosen["action"] == "rest" else "opaque",
    }
    if chosen["action"] == "rest":
        event["start"] = {"date": planning_date.isoformat()}
        event["end"] = {"date": (planning_date + timedelta(days=1)).isoformat()}
    else:
        start, end = slots[chosen["action"]]
        event["start"] = {"dateTime": start.isoformat(), "timeZone": str(zone)}
        event["end"] = {"dateTime": end.isoformat(), "timeZone": str(zone)}
    explanation = (f"{chosen['label']} has the highest expected utility among actions that fit today "
                   f"({chosen['expected_utility']:.2f}).")
    if theoretical_best["action"] != chosen["action"]:
        explanation += f" {theoretical_best['label']} scores higher but does not fit the calendar."
    return {"student_name": profile["student_name"], "course": profile["course"],
            "planning_date": planning_date.isoformat(), "exam_date": profile["exam_date"],
            "days_remaining": days, "evidence": evidence,
            "stress_weight": profile.get("stress_weight", 1.0), "concepts": profile["concepts"],
            "chosen_action": chosen["action"], "explanation": explanation,
            "actions": results, "topics": topics, "event": event}
