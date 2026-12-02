import copy
import json
from datetime import timedelta
from pathlib import Path

import pytest

from calendar_api import LocalCalendar, event_bounds
from planner import allocate_topics, create_plan, validate_profile


@pytest.mark.parametrize("name,choice", [("struggling", "intense"), ("balanced", "light"), ("advanced", "rest")])
def test_student_scenarios(tmp_path, now, name, choice):
    profile = json.loads((Path(__file__).resolve().parents[1] / "examples" / f"{name}.json").read_text())
    plan = create_plan(profile, now, LocalCalendar(tmp_path / "calendar.json"))
    assert plan["chosen_action"] == choice


def test_busy_calendar_forces_best_feasible_action(profile, now, tmp_path):
    path = tmp_path / "calendar.json"
    path.write_text(json.dumps([{"id": "class", "summary": "Class",
                                "start": {"dateTime": now.isoformat()},
                                "end": {"dateTime": (now + timedelta(hours=11.5)).isoformat()}}]))
    plan = create_plan(profile, now, LocalCalendar(path))
    assert plan["chosen_action"] == "rest"
    assert not any(action["feasible"] for action in plan["actions"] if action["hours"])
    assert "does not fit" in plan["explanation"]


def test_scheduler_skips_conflicts_and_does_not_start_in_past(profile, now, tmp_path):
    path = tmp_path / "calendar.json"
    path.write_text(json.dumps([{"id": "class", "start": {"dateTime": now.isoformat()},
                                "end": {"dateTime": (now + timedelta(hours=2)).isoformat()}}]))
    plan = create_plan(profile, now + timedelta(minutes=5), LocalCalendar(path))
    start, end = event_bounds(plan["event"], profile["timezone"])
    assert start == now + timedelta(hours=2)
    assert end == start + timedelta(hours=1)


def test_replanning_replaces_study_with_rest_and_keeps_personal_events(profile, now, tmp_path):
    path = tmp_path / "calendar.json"
    personal = {"id": "class", "summary": "Class", "start": {"dateTime": (now + timedelta(hours=10)).isoformat()},
                "end": {"dateTime": (now + timedelta(hours=11)).isoformat()}}
    path.write_text(json.dumps([personal]))
    calendar = LocalCalendar(path)
    initial = create_plan(profile, now, calendar)
    calendar.upsert(initial["event"])
    calendar.upsert(initial["event"])
    updated = copy.deepcopy(profile)
    updated.update(mastery="high", stress="high")
    for concept in updated["concepts"]:
        concept["difficulty"] = "easy"
    revised = create_plan(updated, now, calendar)
    calendar.upsert(revised["event"])
    assert initial["chosen_action"] == "light"
    assert revised["chosen_action"] == "rest"
    assert initial["event"]["id"] == revised["event"]["id"]
    assert len(calendar.all_events()) == 2
    assert personal in calendar.all_events()
    assert revised["event"]["transparency"] == "transparent"


def test_all_day_busy_event_blocks_study(profile, now, tmp_path):
    path = tmp_path / "calendar.json"
    path.write_text(json.dumps([{"id": "trip", "start": {"date": "2026-12-02"},
                                "end": {"date": "2026-12-03"}}]))
    assert create_plan(profile, now, LocalCalendar(path))["chosen_action"] == "rest"


def test_transparent_event_does_not_block_study(profile, now, tmp_path):
    path = tmp_path / "calendar.json"
    path.write_text(json.dumps([{"id": "note", "transparency": "transparent",
                                "start": {"date": "2026-12-02"}, "end": {"date": "2026-12-03"}}]))
    assert create_plan(profile, now, LocalCalendar(path))["chosen_action"] == "light"


def test_same_day_exam_caps_session_and_past_exam_is_rejected(profile, now, tmp_path):
    profile.update(exam_date="2026-12-02", exam_time="09:45")
    calendar = LocalCalendar(tmp_path / "calendar.json")
    plan = create_plan(profile, now, calendar)
    assert plan["chosen_action"] == "rest"
    with pytest.raises(ValueError, match="already"):
        create_plan(profile, now + timedelta(hours=1), calendar)


def test_topic_allocations_prioritize_hard_concepts(profile):
    allocations = allocate_topics(profile["concepts"], 1)
    assert [topic["minutes"] for topic in allocations] == [30, 15, 15]
    assert sum(topic["minutes"] for topic in allocate_topics(profile["concepts"], 5)) == 300
    assert allocate_topics(profile["concepts"], 0) == []


@pytest.mark.parametrize("change", [{"concepts": []}, {"mastery": "expert"}, {"stress": "panic"},
                                  {"stress_weight": -1}, {"study_start": "22:00"},
                                  {"exam_time": "09:00+01:00"}])
def test_invalid_profiles_rejected(profile, change):
    profile.update(change)
    with pytest.raises(ValueError):
        validate_profile(profile)
