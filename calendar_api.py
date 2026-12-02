"""Local calendar demo and Google Calendar API, with the same small interface."""

import hashlib
import json
import os
import tempfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


OWNER = "cpsc329-bayesian-planner"
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def event_bounds(event, timezone_name):
    zone = ZoneInfo(timezone_name)

    def parse(value):
        if "dateTime" in value:
            result = datetime.fromisoformat(value["dateTime"].replace("Z", "+00:00"))
            # RFC3339 timestamps normally carry an offset; Google's timeZone
            # field is also supported when a fixture omits it.
            if result.tzinfo is None:
                result = result.replace(tzinfo=ZoneInfo(value.get("timeZone", timezone_name)))
            return result.astimezone(zone)
        return datetime.combine(date.fromisoformat(value["date"]), time.min, zone)

    return parse(event["start"]), parse(event["end"])


def planner_event_id(profile, planning_date):
    identity = [profile["student_name"], profile["course"], profile["exam_date"],
                profile.get("exam_time", "09:00"), planning_date.isoformat()]
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:40]


def is_our_event(event, event_id):
    properties = event.get("extendedProperties", {}).get("private", {})
    return event.get("id") == event_id and properties.get("owner") == OWNER


class LocalCalendar:
    """Persistent offline substitute. This does not contact Google."""

    def __init__(self, path="data/calendar.json", timezone_name="America/Vancouver"):
        self.path = Path(path)
        self.timezone_name = timezone_name

    def all_events(self):
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text())
        if not isinstance(data, list):
            raise ValueError("Local calendar must contain a JSON list of events.")
        return data

    def list_events(self, start, end):
        results = []
        for event in self.all_events():
            if event.get("status") == "cancelled":
                continue
            event_start, event_end = event_bounds(event, self.timezone_name)
            if event_start < end and event_end > start:
                results.append(event)
        return results

    def upsert(self, event):
        events = self.all_events()
        for index, existing in enumerate(events):
            if existing.get("id") == event["id"]:
                if not is_our_event(existing, event["id"]):
                    raise ValueError("Refusing to replace an event not owned by this planner.")
                events[index] = event
                break
        else:
            events.append(event)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Write atomically, so an interrupted save does not truncate the calendar.
        with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False) as file:
            temporary_path = file.name
            json.dump(events, file, indent=2)
            file.write("\n")
        os.replace(temporary_path, self.path)
        return event


def google_service(credentials_path="credentials.json", token_path="token.json",
                   allow_login=False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    token_path = Path(token_path)
    credentials = None
    if token_path.exists():
        credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    if not credentials or not credentials.valid:
        if not allow_login:
            raise ValueError("Google is not connected. Run: python main.py google-auth")
        if not Path(credentials_path).exists():
            raise ValueError("Missing credentials.json. Follow docs/GOOGLE_CALENDAR.md first.")
        flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
        credentials = flow.run_local_server(port=0)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    # OAuth tokens are private and are excluded from Git.
    descriptor = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as file:
        file.write(credentials.to_json())
    os.chmod(token_path, 0o600)
    return build("calendar", "v3", credentials=credentials, cache_discovery=False)


class GoogleCalendar:
    def __init__(self, service=None, calendar_id="primary"):
        self.service = service if service is not None else google_service()
        self.calendar_id = calendar_id

    def list_events(self, start, end):
        events = []
        page_token = None
        while True:
            response = self.service.events().list(
                calendarId=self.calendar_id, timeMin=start.isoformat(),
                timeMax=end.isoformat(), singleEvents=True, orderBy="startTime",
                pageToken=page_token, maxResults=2500,
            ).execute()
            events.extend(event for event in response.get("items", [])
                          if event.get("status") != "cancelled")
            page_token = response.get("nextPageToken")
            if not page_token:
                return events

    def upsert(self, event):
        from googleapiclient.errors import HttpError

        events_api = self.service.events()
        try:
            existing = events_api.get(calendarId=self.calendar_id,
                                      eventId=event["id"]).execute()
        except HttpError as error:
            if error.resp.status != 404:
                raise
            return events_api.insert(calendarId=self.calendar_id, body=event,
                                     sendUpdates="none").execute()
        if not is_our_event(existing, event["id"]):
            raise ValueError("Refusing to replace an event not owned by this planner.")
        return events_api.update(calendarId=self.calendar_id, eventId=event["id"],
                                 body=event, sendUpdates="none").execute()


def upcoming_exams(calendar, start, timezone_name, horizon=120):
    """An exam is explicitly tagged by an 'Exam:' title prefix."""
    exams = []
    for event in calendar.list_events(start, start + timedelta(days=horizon)):
        if event.get("summary", "").lower().startswith("exam:"):
            event_start, _ = event_bounds(event, timezone_name)
            if event_start >= start:
                exams.append(event)
    return sorted(exams, key=lambda event: event_bounds(event, timezone_name)[0])


def ics_escape(text):
    return str(text).replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;").replace("\r", "")


def fold_ics_line(line):
    """RFC5545 uses a 75-octet line limit, including continuation spaces."""
    lines = []
    current = ""
    for character in line:
        if len((current + character).encode("utf-8")) > 75:
            lines.append(current)
            current = " "
        current += character
    lines.append(current)
    return "\r\n".join(lines)


def write_ics(event, output_path):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CPSC329//Study Planner//EN",
             "CALSCALE:GREGORIAN", "BEGIN:VEVENT", f"UID:{event['id']}@study-planner",
             "DTSTAMP:" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
             "SUMMARY:" + ics_escape(event["summary"]),
             "DESCRIPTION:" + ics_escape(event.get("description", ""))]
    for field, key in [("DTSTART", "start"), ("DTEND", "end")]:
        value = event[key]
        if "date" in value:
            lines.append(f"{field};VALUE=DATE:" + value["date"].replace("-", ""))
        else:
            instant = datetime.fromisoformat(value["dateTime"]).astimezone(timezone.utc)
            lines.append(f"{field}:" + instant.strftime("%Y%m%dT%H%M%SZ"))
    lines += ["TRANSP:" + event.get("transparency", "opaque").upper(),
              "END:VEVENT", "END:VCALENDAR"]
    Path(output_path).write_bytes(("\r\n".join(fold_ics_line(line) for line in lines)
                                   + "\r\n").encode("utf-8"))
