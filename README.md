# Bayesian Study Planner · CPSC 329

**Frank Williams · One-person project**

The planner uses three concept difficulties, current mastery and stress, and the
exam date to choose a study action. A ten-variable Bayesian network predicts
passing and stress under rest, one-hour review, or five-hour intensive study.
The planner chooses the highest expected utility that fits the calendar and
can save or update the event.

[Repository](https://github.com/frankwilz/329-PROJECT-STUDY-PLANNER) ·
[Project report](docs/REPORT.md) · [Test cases and data](docs/TESTING.md) ·
[Saved demo](docs/demo/report.html) · [AI usage disclosure](docs/AI_USAGE.md)

## Reproduce the demo

Use Python 3.13. These steps need no Google account or API credentials.

```bash
git clone https://github.com/frankwilz/329-PROJECT-STUDY-PLANNER.git
cd 329-PROJECT-STUDY-PLANNER
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python main.py demo
python -m pytest -q
```

Open `output/demo/report.html` in a browser. On macOS, run
`open output/demo/report.html`. Compare actions, see the calendar timeline, or
download a study event. The demo writes JSON, HTML, local calendar files, and
importable `.ics` files. Its fixed date of December 2, 2026 makes the scenarios
reproducible. Use `python main.py demo --date YYYY-MM-DD` to move the sample dates
together. The demo writes test calendars in its output directory.

| Scenario | Rest utility | Review utility | Intensive utility | Selected action |
| --- | ---: | ---: | ---: | --- |
| Struggling | 13.21 | 10.74 | **16.35** | Intensive study |
| Balanced | 52.77 | **66.22** | 61.00 | Light review |
| Advanced | **86.53** | 73.30 | 49.59 | Rest day |

The balanced case reads the December 7 exam from the calendar and schedules
review from 11 a.m. to noon, after the sample lecture. Two controlled examples
hold mastery, stress, the deadline, and preferences fixed. Changing the concepts
from all easy to all hard switches the recommendation from review to intensive
study. Updated student observations can also switch an already scheduled study
block to a rest day. These results use synthetic profiles and model predictions.

## Run an individual plan

To plan for a student, copy an example profile and set the course, exam date,
exam time, concepts, mastery, stress, time zone, and study hours. Omit `--date`
for current local time. A fixed `--date` runs a simulation using the opening time
of the study window. Preview is the default, and `--write` saves a result.

```bash
# Preview with the sample commitments and an exam from the calendar.
python main.py plan --profile examples/balanced.json --date 2026-12-02 \
  --calendar-file examples/calendar.json --exam-event exam329

# Save to a copy of the sample calendar.
mkdir -p output/local-demo
cp examples/calendar.json output/local-demo/calendar.json
python main.py plan --profile examples/balanced.json --date 2026-12-02 \
  --calendar-file output/local-demo/calendar.json --exam-event exam329 \
  --output output/local-demo --write
```

Preview output goes to `output/plan/` by default. The JSON shows all six joint
outcome probabilities and their utilities for each action. Rerun with updated
observations to replace the planner's event for the same student, exam, and
planning day. A rest event frees that planner study slot. For multiple exams,
schedule in deadline order against the same calendar.

## Use Google Calendar

Set up a Desktop OAuth client and authorize the app by following the
[Google Calendar guide](docs/GOOGLE_CALENDAR.md). Then read exam events and preview
or save a plan.

```bash
python main.py google-auth
python main.py exams --calendar google
python main.py plan --profile examples/balanced.json --calendar google \
  --exam-event YOUR_EVENT_ID
```

Add `--write` to save after inspecting the preview. Use `--calendar-id ID` for a
specific calendar. Keep `credentials.json` and `token.json` local. They are
excluded from Git.

## Original features and where to verify them

| Feature | Code | Evidence |
| --- | --- | --- |
| Three concepts, ten variables, handcrafted CPTs, built-in inference | [bayes_model.py](bayes_model.py) | [Network and CPT rationale](docs/MODEL.md), [full CPT exports](docs/cpts/) |
| Rank rest, review, and intensive study by expected utility | [bayes_model.py](bayes_model.py), [planner.py](planner.py) | [Results](docs/demo/results.md), [joint outcomes](docs/demo/scenarios.json) |
| Read exams and save a conflict-free session | [calendar_api.py](calendar_api.py), [main.py](main.py), [planner.py](planner.py) | [Input calendar](examples/calendar.json), [saved calendar](docs/demo/balanced/calendar.json) |
| Adapt to different students and updated observations | [main.py](main.py), [planner.py](planner.py) | [Student profiles](examples/), [difficulty experiment](docs/demo/results.md), [replanning evidence](docs/demo/replanning.json) |
| Explain and export the decision | [reports.py](reports.py), [report.css](assets/report.css) | [HTML demo](docs/demo/report.html), [calendar download](docs/demo/balanced/study_plan.ics) |
| Test inference, scheduling, and calendar operations | [tests/](tests/), [examples/](examples/) | [Test inventory and criteria](docs/TESTING.md) |

Run `python main.py model` to export CPTs or `python main.py sensitivity` to
reproduce the [parameter sweep](docs/sensitivity.csv). The
[project report](docs/REPORT.md) discusses the results and limitations. The
[walkthrough](docs/DEMO.md) shows the steps used in the feature presentation.
The [references](docs/REFERENCES.md) cite the supplied course lecture material.
Direct dependencies are pinned. `requirements-lock.txt` lists the full environment
used for testing on Python 3.13 and macOS arm64.

## Project and bug status

The offline feature suite passes all 36 automated cases. The current release
has no known failures in that tested workflow. The pinned pgmpy dependency emits
an upstream `FutureWarning` during import. The installed Google Calendar client
passes the read, insert, and update sequence against an offline test transport.
Live read and write verification still needs a Desktop OAuth client and user
consent. The selected calendar must contain the relevant commitments, and
the model produces estimates from handcrafted probabilities.
