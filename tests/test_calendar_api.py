import json
from datetime import timedelta
from unittest.mock import MagicMock

import httplib2
import pytest
from googleapiclient.errors import HttpError

from calendar_api import (GoogleCalendar, LocalCalendar, event_bounds,
                          upcoming_exams, write_ics)
from planner import create_plan


def test_google_list_paginates_and_ignores_cancelled_events(now):
    service = MagicMock()
    service.events.return_value.list.return_value.execute.side_effect = [
        {"items": [{"id": "a"}], "nextPageToken": "next"},
        {"items": [{"id": "b"}, {"id": "c", "status": "cancelled"}]},
    ]
    events = GoogleCalendar(service).list_events(now, now + timedelta(days=1))
    assert [event["id"] for event in events] == ["a", "b"]
    assert service.events.return_value.list.call_args.kwargs["pageToken"] == "next"


@pytest.mark.parametrize("existing", [False, True])
def test_google_insert_or_update_uses_real_api_shape(profile, now, tmp_path, existing):
    event = create_plan(profile, now, LocalCalendar(tmp_path / "calendar.json"))["event"]
    service = MagicMock()
    api = service.events.return_value
    if existing:
        api.get.return_value.execute.return_value = event
        api.update.return_value.execute.return_value = event
    else:
        api.get.return_value.execute.side_effect = HttpError(httplib2.Response({"status": "404"}), b"missing")
        api.insert.return_value.execute.return_value = event
    assert GoogleCalendar(service, "study-calendar").upsert(event) == event
    call = api.update if existing else api.insert
    assert call.call_args.kwargs["calendarId"] == "study-calendar"
    assert call.call_args.kwargs["body"] == event
    assert call.call_args.kwargs["sendUpdates"] == "none"


def test_google_error_is_not_mistaken_for_missing_event():
    service = MagicMock()
    service.events.return_value.get.return_value.execute.side_effect = HttpError(
        httplib2.Response({"status": "403"}), b"forbidden")
    with pytest.raises(HttpError):
        GoogleCalendar(service).upsert({"id": "123"})
    service.events.return_value.insert.assert_not_called()


def test_both_calendars_refuse_to_overwrite_unowned_event(tmp_path):
    service = MagicMock()
    service.events.return_value.get.return_value.execute.return_value = {"id": "123"}
    with pytest.raises(ValueError, match="not owned"):
        GoogleCalendar(service).upsert({"id": "123"})
    path = tmp_path / "calendar.json"
    path.write_text('[{"id":"123"}]')
    with pytest.raises(ValueError, match="not owned"):
        LocalCalendar(path).upsert({"id": "123"})


def test_calendar_exam_input_filters_and_sorts(tmp_path, now):
    path = tmp_path / "calendar.json"
    events = []
    for index, summary in enumerate(["Exam: 329", "Lecture", "Exam: 301"]):
        start = now + timedelta(days=3-index)
        events.append({"id": str(index), "summary": summary, "start": {"dateTime": start.isoformat()},
                       "end": {"dateTime": (start + timedelta(hours=1)).isoformat()}})
    path.write_text(json.dumps(events))
    result = upcoming_exams(LocalCalendar(path), now, "America/Vancouver")
    assert [event["id"] for event in result] == ["2", "0"]


def test_ics_uses_utc_and_valid_utf8_folding(profile, now, tmp_path):
    event = create_plan(profile, now, LocalCalendar(tmp_path / "calendar.json"))["event"]
    event["summary"] = "Study, review; " + "é" * 100
    path = tmp_path / "plan.ics"
    write_ics(event, path)
    data = path.read_bytes()
    assert b"\r\n" in data
    assert all(len(line) <= 75 for line in data.split(b"\r\n"))
    unfolded = data.decode().replace("\r\n ", "")
    start, _ = event_bounds(event, profile["timezone"])
    from datetime import timezone
    assert "DTSTART:" + start.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ") in unfolded
    assert "SUMMARY:Study\\, review\\; " + "é" * 100 in unfolded


def test_rest_export_uses_exclusive_all_day_end(profile, now, tmp_path):
    profile.update(mastery="high", stress="high")
    for concept in profile["concepts"]:
        concept["difficulty"] = "easy"
    event = create_plan(profile, now, LocalCalendar(tmp_path / "calendar.json"))["event"]
    path = tmp_path / "rest.ics"
    write_ics(event, path)
    text = path.read_text()
    assert "DTSTART;VALUE=DATE:20261202" in text
    assert "DTEND;VALUE=DATE:20261203" in text
    assert "TRANSP:TRANSPARENT" in text
