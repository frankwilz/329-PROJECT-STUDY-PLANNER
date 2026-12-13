# Bayesian Study Planning System

Course: CPSC 329

Author: Frank Williams

Option: One-person project

## Problem and resulting behavior

Students have limited study time and different levels of knowledge, perceived
concept difficulty, and stress. Always assigning more work can increase stress
without a meaningful benefit for an already-prepared student. This project makes
a daily decision using a Bayesian network and an explicit utility function.

Given one upcoming exam and three concepts, it compares a five-hour intensive
session, one-hour review, and rest day. It queries the joint probability of exam
success and later stress under each action, calculates expected utility, then
schedules the highest-utility action that fits the calendar. Updated evidence
causes a new decision and an update to the existing event.

## Model and inference

The ten nodes are Difficulty1, Difficulty2, Difficulty3, Mastery, StressNow,
DaysRemaining, Action, Preparedness, StressAfter, and ExamSuccess. The first seven
are fixed inputs during action evaluation. Preparedness is hidden; ExamSuccess
and StressAfter are queried jointly. The model's structure, precise state
definitions, independence assumptions, all CPT parameters, and a worked example
are documented in [MODEL.md](MODEL.md).

The CPTs are handcrafted using explicit priors and small parameter tables.
Smooth probability formulas enumerate full tabular CPTs for every parent
configuration. The project uses synthetic experiments, so it has no training
dataset, fitted parameters, or measured prediction accuracy.
The full values are included in [cpts/](cpts/). The model passes pgmpy's structural
and normalization checks and avoids deterministic probabilities.

The built-in `VariableElimination` algorithm computes
`Pr(ExamSuccess, StressAfter | difficulty evidence, mastery, current stress,
days category, Action=a)`. Preparedness is summed out. This is predictive belief
updating, followed by action selection; selecting a most probable state alone
would not account for the utilities of all outcomes.

## Utility and calendar integration

The utility is `100 × pass - stress_weight × stress_cost - 1.2 × study_hours`.
Stress costs are 0, 9, and 28 for low, medium, and high stress. For each action,
the program multiplies each of the six joint outcome probabilities by its
utility and adds the results. The selected action maximizes this expected
utility among feasible actions.

The Google Calendar adapter uses desktop OAuth and the actual Calendar v3
`events.list`, `events.get`, `events.insert`, and `events.update` operations.
Titles beginning `Exam:` can supply an exam's date and time. Existing busy events
constrain available slots. Planner event IDs are stable across repeated plans,
and an ownership marker prevents replacing unrelated events. A rest decision
replaces only the corresponding planner session with a transparent recovery note.

An offline JSON calendar implements the same interface and supports reproducible
demos without credentials. ICS exports allow the decisions to be imported into
a calendar application. The local adapter is explicitly identified as a demo,
not presented as a successful live Google API connection.

## Results

The experiment compares five synthetic cases on the fixed planning day of
December 2, 2026. The three student profiles vary in mastery, concept difficulty,
stress, and days remaining. A controlled pair varies only concept difficulty.
All actions fit in these runs. In the balanced case, the planner reads the
December 7 exam from the sample calendar and schedules review for 11 a.m. to
noon around a 9–11 a.m. lecture.

| Case | Rest utility | Review utility | Intensive utility | Selected action |
| --- | ---: | ---: | ---: | --- |
| Struggling student | 13.21 | 10.74 | **16.35** | Intensive study |
| Balanced student | 52.77 | **66.22** | 61.00 | Light review |
| Advanced student | **86.53** | 73.30 | 49.59 | Rest day |
| Same student, three easy concepts | 61.17 | **72.72** | 62.41 | Light review |
| Same student, three hard concepts | 35.61 | 50.70 | **55.32** | Intensive study |

The saved calendar contains the original lecture and exam and the new study
event. In a separate demonstration, updated mastery, stress, and difficulty
change an intensive block to rest using the same event ID. See the
[HTML demo](demo/report.html), [saved calendar](demo/balanced/calendar.json),
[complete scenario outcomes](demo/scenarios.json), and
[before-and-after event](demo/replanning.json).

## Discussion

The expected pattern held across the three profiles. The struggling student's
low mastery and short runway made the learning gain from five hours valuable.
The advanced student's high mastery gave extra study a smaller benefit, while
their high current stress made rest valuable. For the balanced student, five
hours raised modeled pass probability from 71.6% to 83.3% compared with review.
It also raised the modeled chance of high stress from 3.6% to 42.1%. Once the
utility subtracts stress and time costs, light review leads by 5.22 points.
Expected utility captures the tradeoff between these outcomes.

The controlled pair isolates the three difficulty inputs. Hard concepts lower
predicted preparedness under the same mastery, stress, time remaining, and
study window. That produces a larger expected gain from intensive study,
switching the choice from review to intensive study. The calendar example
shows a different kind of adaptation. The same utility comparison still
favors review, but the existing lecture changes when it starts.

A less obvious result is how close the struggling decision is to switching.
Intensive study wins by only 3.14 utility points over rest and leaves the
modeled pass probability around 41%. Increasing the stress weight from 1.0 to
1.5 changes the choice to rest. Increasing the hard-concept penalty from 0.07
to 0.09 also changes it to rest because the model predicts smaller returns from
studying. The balanced and advanced profiles keep their default choices across
those hard-concept penalty settings. This sensitivity makes the cost assumptions
especially consequential for struggling students. See the
[parameter sweep](sensitivity.csv).

Two extensions would test and improve the approach. First, collect paired
practice-quiz and self-reported stress observations before and after different
study durations. Use a held-out set of students to check calibration for pass
and high-stress predictions, then compare the decisions with a baseline that
always recommends a one-hour review. Second, compare the one-day planner with a
multi-day policy that forecasts mastery and stress across sessions. Test
separated shorter blocks as a distinct action when a long session cannot fit.
These experiments could establish whether the modeled utility gains translate
into better real outcomes.

## Verification

All 36 automated cases passed. Inference results match an independent
enumeration and the lecture's junction-tree method within floating-point
tolerance. Calendar tests check conflict avoidance, idempotent event updates,
and exported ICS data. The Google test drives the installed Calendar v3 client
through exam discovery, insert, and update using an offline transport. The
[test inventory](TESTING.md) includes all cases, data links, acceptance criteria,
and commands.

## Limitations

This is a one-day decision model with handcrafted probabilities and aggregate
mastery. The scheduler uses a single calendar for availability and requires an
uninterrupted five-hour block for intensive study. Multiple exam plans are
scheduled in separate runs. Results depend on student inputs and the choice of
probability tables and cost weights.

The Google adapter is implemented. The automated test verifies request and
response behavior through an offline transport. Live account access and a
successful Google-hosted event write remain pending until the app has a Google
Cloud Desktop OAuth client and user consent.

## Requirement mapping

| Requested item | Implementation / evidence |
| --- | --- |
| Three or more concept difficulties, about ten variables or fewer | Three difficulty nodes, exactly ten total nodes |
| Handcrafted CPTs with explanation | `bayes_model.py`, `MODEL.md`, all ten CSV tables |
| Clear inference task and query variables | Joint success/stress query in `MODEL.md` |
| Three specific actions | Five-hour study, one-hour review, zero-hour rest |
| Utility depends on query variables | Success reward and stress penalty for every joint outcome |
| Built-in inference algorithm | pgmpy VariableElimination |
| Expected utility for every action and best action | `evaluate_actions()` and the result tables |
| Calendar API integration | GoogleCalendar adapter, OAuth, exam reads, event upserts |
| Contrasting concept difficulties change behavior | Controlled easy/hard comparison in demo |
| Contrasting student scenarios | Struggling, balanced, advanced profiles and saved results |

## References

See [REFERENCES.md](REFERENCES.md) for the supplied lectures and official library
documentation. Lecture definitions and inference notation were used as guidance;
the project CPT values and utility weights are the model's explicit assumptions.

The [AI usage disclosure](AI_USAGE.md) describes how Codex contributed to the
initial implementation, testing, and documentation.
