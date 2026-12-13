import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

import httplib2
import pytest
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from calendar_api import (GoogleCalendar, LocalCalendar, event_bounds,
                          upcoming_exams, write_ics)
from main import use_calendar_exam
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


def test_google_client_reads_exam_and_writes_then_replans(profile, now):
    """Exercise Google's installed client with an offline HTTP transport."""
    fixture = Path(__file__).resolve().parents[1] / "examples" / "calendar.json"
    events = {event["id"]: event for event in json.loads(fixture.read_text())}
    requests = []
    collection = "/calendar/v3/calendars/course-demo/events"

    class CalendarTransport:
        def request(self, uri, method="GET", body=None, headers=None, **kwargs):
            url = urlsplit(uri)
            query = parse_qs(url.query)
            requests.append((method, url.path))
            assert url.scheme == "https" and url.hostname == "www.googleapis.com"
            assert url.path == collection or url.path.startswith(collection + "/")
            event_id = url.path.removeprefix(collection).strip("/")
            status = 200
            if method == "GET" and not event_id:
                assert query["singleEvents"] == ["true"]
                assert query["orderBy"] == ["startTime"]
                assert "timeMin" in query and "timeMax" in query
                payload = {"items": list(events.values())}
            elif method == "GET":
                payload = events.get(event_id)
                if payload is None:
                    status = 404
                    payload = {"error": {"code": 404, "message": "Event missing"}}
            else:
                assert method in {"POST", "PUT"} and query["sendUpdates"] == ["none"]
                payload = json.loads(body)
                if method == "POST":
                    assert not event_id and payload["id"] not in events
                else:
                    assert event_id == payload["id"] and event_id in events
                events[payload["id"]] = payload
            return httplib2.Response({"status": str(status), "content-type": "application/json"}), json.dumps(payload).encode()

    service = build("calendar", "v3", http=CalendarTransport(), cache_discovery=False)
    calendar = GoogleCalendar(service, calendar_id="course-demo")
    profile["exam_date"] = "2026-12-30"
    use_calendar_exam(profile, calendar, now, "exam329")
    assert profile["exam_date"] == "2026-12-07"
    first = create_plan(profile, now, calendar)
    assert first["chosen_action"] == "light"
    assert first["event"]["start"]["dateTime"].startswith("2026-12-02T11:00:00")
    event_id = calendar.upsert(first["event"])["id"]

    profile.update(mastery="high", stress="high")
    for concept in profile["concepts"]:
        concept["difficulty"] = "easy"
    later = create_plan(profile, now, calendar)
    assert later["chosen_action"] == "rest"
    assert calendar.upsert(later["event"])["id"] == event_id
    assert list(events) == ["class329", "exam329", event_id]
    assert events[event_id]["transparency"] == "transparent"
    assert requests == [("GET", collection), ("GET", collection),
                        ("GET", f"{collection}/{event_id}"), ("POST", collection),
                        ("GET", collection), ("GET", f"{collection}/{event_id}"),
                        ("PUT", f"{collection}/{event_id}")]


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
