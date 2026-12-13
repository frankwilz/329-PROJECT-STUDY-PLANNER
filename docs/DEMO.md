# CPSC 329 presentation walkthrough

## Overview (5 points, about 45 seconds)

> I'm Frank Williams, and my project is the Bayesian Study Planner. It decides
> whether a student should schedule five hours of study, do a one-hour review,
> or take a rest day. The decision uses the exam date, the difficulty of three
> course concepts, and the student's current mastery and stress.

Show the [network diagram](MODEL.md#directed-acyclic-graph). The ten-variable
network uses handcrafted conditional probability tables. For each action,
pgmpy computes the joint probability of passing the exam and the student's
stress afterward. The planner weighs both outcomes and study time to get an
expected utility score, then schedules the highest-scoring action that fits.

## Progress (5 points, about 30 seconds)

> The model, action scoring, conflict checks, calendar event creation, and
> student simulations are complete and work together in the offline demo.
> The Google Calendar integration is implemented and tested with mocked
> responses, including a test that drives the Calendar v3 client. The remaining
> step is to verify a read and write with a live
> Google account.

The [project report](REPORT.md#requirement-mapping) maps the implementation to
the one-person project requirements. The [Google Calendar setup guide](GOOGLE_CALENDAR.md)
covers the live connection.

## Feature demo (10 points, about 3 minutes)

Show one complete feature first. The planner reads a student's profile and an
exam from a calendar, compares three actions, and saves the best available
session around an existing lecture.

**1. Show the inputs.** Open [the balanced student profile](../examples/balanced.json)
and [the sample calendar](../examples/calendar.json). Point to medium mastery
and stress, one hard concept, an exam on December 7, and a lecture from 9 to
11 a.m. on the simulated planning day, December 2.

**2. Run the planner.** From the repository root with the Python environment
activated, copy the sample calendar and schedule the session on that copy.

```bash
mkdir -p output/rubric-demo
cp examples/calendar.json output/rubric-demo/calendar.json
python main.py plan --profile examples/balanced.json \
  --calendar-file output/rubric-demo/calendar.json --exam-event exam329 \
  --date 2026-12-02 --output output/rubric-demo --write
```

**3. Show the output.** Open `output/rubric-demo/report.html` and point to
**Light review**, **11:00 AM–12:00 PM**, and **Saved to local calendar**. The event is
also in `output/rubric-demo/calendar.json` and can be imported using the
report's **Download calendar event** link.

| Action | Expected utility |
| --- | ---: |
| Rest day | 52.77 |
| Light review | **66.22** |
| Intensive study | 61.00 |

> Intensive study has the highest predicted pass chance, but it adds more
> stress and takes more time. Light review has the highest expected utility.
> The lecture occupies 9 to 11, so the planner saves the review at 11.

Say that this run saves to the offline calendar. The Google Calendar API
requires OAuth sign-in for a live demonstration.

### If time allows

Open the [saved scenario report](demo/report.html) and select **Difficulty**.
The same student gets light review when all three concepts are
easy and intensive study when all three are hard. Mastery, stress, the exam
date, and calendar availability are held fixed. To show all three student
profiles, use the scenario shortcuts for the struggling, balanced, and advanced
students.

Run `python main.py demo` to regenerate the complete comparison. The output also
includes `output/demo/replanning.json`, where new observations change intensive
study to rest and update the original calendar event.

### Questions to prepare for

- **What exactly gets queried?** The joint distribution of `ExamSuccess` and
  `StressAfter` given the student inputs and one candidate action.
- **Where did the probabilities come from?** The conditional tables use
  handcrafted assumptions. The simulation checks how the planner responds to
  different inputs under those assumptions.
- **What happens if a study block won't fit?** The report shows which actions
  are feasible. The planner picks the highest-utility feasible action, and
  rest is always available.
