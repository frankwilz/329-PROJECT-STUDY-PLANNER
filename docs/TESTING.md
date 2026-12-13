# Test cases, inputs, and results

Verification on December 13, 2026 used Python 3.13 on macOS. All 36 automated
cases passed. The suite runs offline and produces isolated calendars in temporary
directories. The pinned pgmpy dependency emits a `FutureWarning` during import.

```bash
python -m pytest --collect-only -q
python -m pytest -q
python main.py demo
python main.py sensitivity
```

## Test data

- [Three student profiles](../examples/), including the
  [balanced fixture](../examples/balanced.json) and
  [sample calendar](../examples/calendar.json). The calendar has a December 2
  lecture and a December 7 exam.
- [Shared Python fixtures](../tests/conftest.py) fix the planning instant to
  December 2 at 9 a.m. in Vancouver. Tests derive alternative inputs in memory,
  including all-hard and all-easy concepts, invalid ratings, higher stress
  weights, all-day commitments, and expired exams. The listing below points to
  the source for each generated case.
- [Handcrafted CPTs](cpts/) contain the full model input. The model tests also use
  a direct enumeration as a reference for the joint posterior.
- [Google response fixtures and HTTP transport](../tests/test_calendar_api.py)
  are included with the tests. They use the same lecture and exam sample and
  construct local JSON responses for event lists, writes, and errors.

## Automated test inventory

| Suite | Tested cases | Pass criteria |
| --- | --- | --- |
| [Bayesian model (8)](../tests/test_bayes_model.py) | Network and CPTs, independent enumeration, junction-tree agreement, difficulty-only comparison, stress preference change, invalid weights (negative, NaN, infinity) | Ten nodes and normalized CPT columns. Each joint probability and expected utility agrees with the reference within floating-point tolerance. Expected action changes and invalid input rejection occur. |
| [Planner (16)](../tests/test_planner.py) | Three student decisions, full calendar fallback, skipping a block, replanning and preservation of personal events, all-day busy and transparent events, same-day and expired exam rules, topic allocation, six invalid profile inputs | Chooses the expected feasible action, stays inside the allowed time window, updates only its own event, and preserves total study minutes. Invalid profiles are rejected. |
| [Calendar adapters and export (9)](../tests/test_calendar_api.py) | Pagination and cancelled events, insert and update mocks, HTTP 403, real client with offline transport, foreign event ownership, exam sorting and filtering, timed UTF-8 ICS export, all-day rest export | Expected requests and response handling, 11 a.m. scheduling, same event ID on a later update, and preserved lecture and exam. ICS uses UTC times for timed events and exclusive dates for all-day events. |
| [CLI (3)](../tests/test_cli.py) | Full demo and reruns on the same and shifted dates, preview then save around a lecture, invalid past exam | Expected scenario and difficulty choices, a consistent saved demo calendar, valid report and export files, and a useful error for the past exam. |

The Google client integration test executes the actual library's request
builders and response parsing. The test transport checks the Google Calendar
paths and GET, POST, and PUT requests, then returns deterministic responses.
Google OAuth and delivery to a live account are pending a desktop OAuth client
and user consent.

## Saved verification evidence

| Check | Pass criteria | Evidence |
| --- | --- | --- |
| Three student scenarios | Intensive, light, and rest are selected for struggling, balanced, and advanced students | [Result table](demo/results.md), [posterior and utility records](demo/scenarios.json) |
| Controlled difficulty experiment | Change only the three difficulty ratings. Light review changes to intensive study. | [Comparison output](demo/report.html#difficulty), [scenario records](demo/scenarios.json) |
| Conflict handling and calendar save | Lecture remains from 9–11 a.m., review saves at 11 a.m.–noon, and original exam remains | [Calendar timeline](demo/report.html#calendar), [saved calendar](demo/balanced/calendar.json), [.ics download](demo/balanced/study_plan.ics) |
| Replanning | Changes to mastery, stress, and difficulty replace intensive study with rest. The same event ID occurs once in the test calendar. | [Before and after](demo/replanning.json), [resulting calendar](demo/replanning_calendar.json) |
| Sensitivity | Compare seven settings per profile for stress weight and hard-concept penalty | [Full output](sensitivity.csv), [interpretation](REPORT.md#discussion) |
| Browser smoke check | Desktop and mobile render the campus background, support keyboard navigation, expand action scores, and download a valid calendar file | [Generated HTML](demo/report.html) |

These criteria measure correct inference under the specified tables and correct
scheduling behavior. The synthetic tests do not estimate real-world prediction
accuracy.
