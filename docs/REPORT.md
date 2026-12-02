# Bayesian Study Planning System

Course: CPSC 329

Author: Frank Williams

Student number: **Fill in before submission**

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
configuration; there is no training or claim that the parameters were learned.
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

| Student | Evidence summary | Decision |
| --- | --- | --- |
| Struggling | Low mastery, three hard concepts, medium stress, two days left | Intensive study |
| Balanced | Medium mastery, one hard concept, medium stress, five days left | Light review |
| Advanced | High mastery, easy concepts, high stress, fourteen days left | Rest |

The struggling student's predicted pass probability remains about 41% even after
intensive study. The model does not assume one session guarantees success.
The advanced student's recovery action improves utility because extra study has
little remaining benefit and increases stress.

A controlled comparison changes only concept difficulties, holding mastery,
stress, deadline, utility weights, and available time fixed. Easy concepts lead
to review; hard concepts lead to intensive study. Replanning from new mastery
and stress observations also changes an intensive block to rest while preserving
the same event ID. Full outputs are in [demo/results.md](demo/results.md) and
[demo/report.html](demo/report.html).

Sensitivity comparisons vary a CPT parameter and the stress preference weight.
For example, increasing the struggling student's stress weight from 1 to 2
changes its optimal action from intensive study to rest. This demonstrates that
the recommendation depends on stated preferences and assumptions. The CSV of
all comparisons is [sensitivity.csv](sensitivity.csv).

## Verification

The tests validate the ten-node structure and all CPT columns; compare the
joint posterior with a separate enumeration; compare variable elimination with
the lecture's junction-tree algorithm; verify scenario adaptation and calendar
constraints; check replanning, ICS formatting, deadline handling, and topic
allocations; and exercise Google API pagination, insert, update, and error paths
using mocked responses. Run `python -m pytest -q` for the current result.

## Limitations and remaining submission work

This is a one-day decision model with handcrafted probabilities and aggregate
mastery. It does not learn CPTs, observe actual studying, optimize globally across
multiple exams, or predict a complete multi-day learning trajectory. The chosen
calendar must contain the relevant commitments. A five-hour block must fit
contiguously. These choices keep the model within ten nodes and make decisions
easy to inspect.

The Google adapter's request behavior is tested with mocks. A live write needs
the student's Google OAuth project and consent and remains a presentation setup
step. Before submission, add author details, review the model assumptions, follow
course requirements for acknowledging assistance, and perform that live demo.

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
