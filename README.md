# Bayesian Study Planner - CPSC 329

A Python project for the one-person study-planning option. It takes an exam date,
three concept difficulties, current mastery, and current stress. A ten-variable
Bayesian network predicts exam success and stress for three actions. The planner
calculates expected utility, chooses the best action that fits the calendar, and
creates or updates its study event.

The code uses small Python functions, dictionaries, explicit CPT construction,
and pgmpy, following the workflow in the supplied course slides. No assignment
source code was supplied for an exact style comparison.

## Run the finished offline demo

Python 3.13 is recommended (tested with 3.13.7). From this repository:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python main.py demo
```

Open `output/demo/report.html` to jump between student scenarios, compare actions,
and download calendar events. The command also writes
JSON results, a text report, a persistent local calendar, and an importable `.ics`
file for each student. On macOS: `open output/demo/report.html`.

Direct dependencies are pinned. `requirements-lock.txt` records the complete
tested environment if you want to reproduce the exact installed versions.

| Scenario | Rest EU | Light EU | Intense EU | Selected action |
| --- | ---: | ---: | ---: | --- |
| Struggling student | 13.21 | 10.74 | 16.35 | Intensive study, 5 hours |
| Balanced student | 52.77 | 66.22 | 61.00 | Light review, 1 hour |
| Advanced student | 86.53 | 73.30 | 49.59 | Rest day, 0 hours |

The demo also holds mastery, stress, deadline, and utility weights fixed and
changes only concept difficulties. All-easy selects light review; all-hard
selects intensive study. A separate replan changes an existing study event to a
rest day after new observations are supplied. These are deterministic model
comparisons, not a claim of measured learning outcomes.

## Plan for a student

Copy an example JSON file and edit the exam date, exam time, concepts, mastery,
stress, timezone, and available study hours. The example dates are fixed for the
reproducible demo; use a future date for normal planning.

```bash
# Preview on a simulated day at 09:00. Does not change the calendar.
python main.py plan --profile examples/balanced.json --date 2026-12-02

# Include sample lecture/exam commitments and preview a conflict-free session.
python main.py plan --profile examples/balanced.json --date 2026-12-02 --calendar-file examples/calendar.json

# Save a study event to the local demo calendar.
python main.py plan --profile examples/balanced.json --date 2026-12-02 --write

# Read an exam date from the example calendar instead of the profile.
python main.py exams --calendar-file examples/calendar.json --date 2026-12-02
python main.py plan --profile examples/balanced.json --calendar-file examples/calendar.json --exam-event exam329 --date 2026-12-02
```

Without `--date`, planning uses the current time in the profile's timezone and
does not schedule sessions in the past. `--date` is an explicit simulation
override, starting at the configured opening of study hours. Normal output goes
in `output/plan/`. Inspect `plan.json` to see all six joint outcome probabilities
and their utilities for every action.

Update the student's mastery, concept difficulties, or stress after a new quiz or
check-in and run the same command again. With `--write`, the same student/course/
exam/date event is replaced instead of duplicated. Rest replaces the planner's
study block with a transparent all-day recovery note. Other commitments remain.
For multiple exams, run each profile in deadline order against the same calendar;
the later run respects sessions saved by the earlier one.

## Connect the real calendar API

[Google Calendar setup](docs/GOOGLE_CALENDAR.md) explains desktop OAuth, exam
event naming, and the actual API requests. After setup:

```bash
python main.py google-auth
python main.py exams --calendar google
python main.py plan --profile examples/balanced.json --calendar google
python main.py plan --profile examples/balanced.json --calendar google --write
```

Use your updated profile for these commands. Preview is the default; `--write`
saves the event. Use `--exam-event EVENT_ID` to take the exam date from Google.
`--calendar-id ID` targets a separate study calendar if desired. The offline demo
uses a local adapter, not a live Google API call. The Google adapter is implemented
and tested with mocked API responses; a live account connection still needs your
OAuth credentials and consent.

## Model, report, and checks

```bash
python main.py model             # Export every CPT to output/cpts/
python main.py sensitivity       # Vary utility and a CPT parameter
python -m pytest -q              # Model, scheduling, exports, API adapter
```

- [Model explanation](docs/MODEL.md): variables, DAG, CPT parameters, inference,
  utility, a worked decision, and limitations.
- [Project report](docs/REPORT.md): requirement mapping and design discussion.
- [Demo walkthrough](docs/DEMO.md): a short presentation sequence.
- [Lecture references](docs/REFERENCES.md): specific slide connections.
- [AI usage disclosure](docs/AI_USAGE.md).
- [Saved simulation results](docs/demo/results.md) and
  [HTML comparison](docs/demo/report.html).
- [Full CPTs](docs/cpts/) and [sensitivity results](docs/sensitivity.csv).

## Where the code is

| File | Purpose |
| --- | --- |
| `bayes_model.py` | Define variables/CPTs, query pgmpy, calculate expected utilities |
| `planner.py` | Validate evidence, check availability, choose an action and allocate topics |
| `calendar_api.py` | Local/Google calendars, exam input, idempotent event writes, ICS export |
| `main.py` | Command-line entry point, scenario simulation, sensitivity comparison |
| `reports.py` | Text, JSON, and HTML decision reports |
| `examples/` | Three student profiles and a sample calendar |
| `tests/` | Behavioral and numerical verification |

This is a near-finished course project with a working offline demonstration.
Before submission, review the CPT assumptions and utility weights, connect a
Google account for the live API demonstration, fill in your student number
in the report, and check your course's rules for acknowledging assistance. The
remaining model limitations are stated in the report.
