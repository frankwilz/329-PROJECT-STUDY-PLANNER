# Google Calendar setup and live demo

## One-time setup

1. Create or select a Google Cloud project and enable **Google Calendar API**.
2. Configure the OAuth consent screen. For a personal/student Google account,
   use an External audience and add your account as a test user while the app is
   in Testing. An organization account may support an Internal audience.
3. Create an OAuth client with application type **Desktop app**.
4. Download its client JSON and save it as `credentials.json` in the repository
   root. This and `token.json` are ignored by Git.
5. Install the dependencies and run `python main.py google-auth`. Complete the
   Google sign-in/consent flow in your browser. The app saves `token.json` locally.

The only requested scope is `https://www.googleapis.com/auth/calendar.events`,
which permits reading and writing events. The app does not request mail access.
Run commands from the repository root. If you change OAuth client/scope, remove
the local token and authorize again. Google apps in Testing can have short-lived
refresh tokens, so rerun authentication if access expires.

The official [Python quickstart](https://developers.google.com/workspace/calendar/api/quickstart/python)
documents Cloud setup and OAuth. Do not commit downloaded credentials or tokens.

## Read an exam

Create a **timed** event titled `Exam: CPSC 329`, then run:

```bash
python main.py exams --calendar google
```

The command reads events from the next 120 days and prints IDs, titles, and start
times for `Exam:` events. API pagination is handled. Copy the exam event's ID into
the plan command. The event provides course name, exam date, and exam time, while
the JSON profile provides mastery, concepts, current stress, and study hours.

```bash
python main.py plan --profile examples/balanced.json --calendar google --exam-event YOUR_EVENT_ID
```

Inspect `output/plan/report.html` and `output/plan/plan.json`. Run the same command
with `--write` to save the selected action. Alternatively, edit the profile's
exam date and omit `--exam-event`.

## Write and replan

```bash
python main.py plan --profile examples/balanced.json --calendar google --exam-event YOUR_EVENT_ID --write
```

For a timed study action, the request includes summary, explanation, start/end
RFC3339 timestamps, the IANA timezone, and a private ownership marker. Rest uses
an all-day transparent event. IDs are hashes of student, course, exam, and
planning date, so rerunning updates the corresponding planner event.

The adapter checks for that ID with `events.get`: HTTP 404 leads to insertion;
an existing planner-owned event is updated. Other errors propagate. The app does
not delete unrelated events or invite attendees. Availability is read from the
selected calendar using `events.list`; use a calendar that contains your busy
commitments. With a dedicated calendar, copy required commitments into it.

Add `--calendar-id CALENDAR_ID` to both read and plan commands to use a specific
calendar instead of `primary`. This is useful for an isolated presentation, but
conflicts are only checked against that calendar.

## Validation status and practical limits

Tests cover request shapes, pagination, update and insert selection, ownership,
and error propagation. One integration test uses the installed Calendar v3
client to serialize requests and process fixture responses through an offline
transport. It reads an exam, writes a conflict-free review, and replans the same
event as a rest day. See [test cases and data](TESTING.md).

The live verification remains pending. After authorizing a Desktop OAuth client,
use a test calendar to read an exam, preview and save a session, then rerun to
verify the same event ID is updated. This checks both account access and the
provider's behavior.

Run preview close to the write time: another app can change the calendar between
reading availability and inserting the event. This student project does not lock
the calendar or coordinate simultaneous writers. Keep the student/course/exam
identity stable when replanning the same event; changing those fields creates a
new planning identity. Dates without times represent midnight, so use timed exams.

API references: [list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list),
[insert](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert),
[update](https://developers.google.com/workspace/calendar/api/v3/reference/events/update).
