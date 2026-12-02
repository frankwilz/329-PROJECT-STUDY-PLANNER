# Model and decision calculation

## Problem and variable definitions

The decision is what to schedule **today** for one upcoming exam, balancing exam
success, stress, and time. This is a one-step decision system. It does not assume
that a scheduled session has been completed or invent mastery improvements.
New observations are supplied when the student replans.

| Variable | States, in CPT order | Meaning and measurement | Role |
| --- | --- | --- | --- |
| Difficulty1 | easy, hard | Student's perceived difficulty of concept 1 | Evidence |
| Difficulty2 | easy, hard | Student's perceived difficulty of concept 2 | Evidence |
| Difficulty3 | easy, hard | Student's perceived difficulty of concept 3 | Evidence |
| Mastery | low, medium, high | Overall current knowledge across the exam topics | Evidence |
| StressNow | low, medium, high | Student's current self-reported stress | Evidence |
| DaysRemaining | urgent, soon, plenty | 0-2, 3-7, or 8+ calendar days to exam | Derived evidence |
| Action | rest, light, intense | Recovery, 1-hour review, or 5-hour intensive block | Decision input |
| Preparedness | low, medium, high | Latent predicted exam readiness after today's action | Hidden |
| StressAfter | low, medium, high | Predicted stress after today's action | Query |
| ExamSuccess | fail, pass | Probability of reaching the course's pass threshold | Query |

There are exactly **10 nodes**. The concept names are labels in the profile:
Bayesian networks, search algorithms, and expected utility in the examples.
The nodes are reusable for a different course.

Use `easy` for a concept the student can work through comfortably and `hard` for
one that needs substantial effort. Difficulty describes perceived task demands;
mastery describes the student's overall current knowledge. A practical mastery
check is a short diagnostic: below 50% = low, 50-79% = medium, 80%+ = high. These
cutoffs are input conventions, not additional variables or learned thresholds.
Stress is a simple low/medium/high self-rating. The model compresses concept
mastery to an overall rating to stay within the ten-node limit; it does not track
separate latent mastery for each concept.

## Directed acyclic graph

```mermaid
graph LR
    D1[Difficulty1] --> P[Preparedness]
    D2[Difficulty2] --> P
    D3[Difficulty3] --> P
    M[Mastery] --> P
    D[DaysRemaining] --> P
    A[Action] --> P
    S[StressNow] --> SA[StressAfter]
    D --> SA
    A --> SA
    P --> E[ExamSuccess]
    SA --> E
```

Harder concepts reduce predicted readiness. Mastery, remaining preparation time,
and a study action increase readiness. Current stress, time pressure, and the
action affect later stress. Readiness and later stress affect exam success.

The seven root inputs are independent **in this simplified model**. In reality,
difficulty, mastery, and stress can be related. All seven are set as evidence
during action evaluation, so their prior probabilities cancel in the conditional
query. Preparedness and StressAfter are conditionally independent given those
inputs. ExamSuccess depends on its parents only; current stress and difficulty
have no extra direct effects once those parents are known. These are modeling
assumptions, not empirical claims.

Writing D1-D3, M, S, T, A, P, R, and E for the variables:

```text
Pr(D1,D2,D3,M,S,T,A,P,R,E)
 = Pr(D1)Pr(D2)Pr(D3)Pr(M)Pr(S)Pr(T)Pr(A)
   × Pr(P | D1,D2,D3,M,T,A)
   × Pr(R | S,T,A)
   × Pr(E | P,R)
```

## Handcrafted CPTs

All parameters are deliberately chosen for a demonstration. No CPT is fitted to
data. The code enumerates every parent-state combination into an ordinary
`TabularCPD`; the formulas below define all entries without hiding unspecified
cases. All ten complete tables are committed in `docs/cpts/` and can be regenerated
with `python main.py model --output docs/cpts`.

Root priors, in the state orders above:

| Variable | Prior probabilities |
| --- | --- |
| Each Difficulty | 0.50, 0.50 |
| Mastery | 0.30, 0.40, 0.30 |
| StressNow | 0.40, 0.40, 0.20 |
| DaysRemaining | 0.20, 0.40, 0.40 |
| Action | 1/3, 1/3, 1/3 |

The Action prior is only a computational placeholder. Each candidate action is
explicitly fixed when it is evaluated. Since Action has no parents, conditioning
on it gives the same predictive distribution as intervening on it under this
model; a learned student action policy is not being confused with a decision.

For ordered three-state CPTs, define:

```text
sigmoid(z) = 1 / (1 + exp(-z))
q1 = sigmoid(8 × (score - threshold1))
q2 = sigmoid(8 × (score - threshold2))
Pr(low) = 1 - q1
Pr(medium) = q1 - q2
Pr(high) = q2
```

The thresholds are ordered, so every entry is positive and each parent
configuration sums to one. The slope of 8 gives smooth transitions rather than
certainty at a threshold. This is a compact, hand-parameterized CPT specification,
not logistic regression trained on data.

### Preparedness CPT

```text
score = mastery_score - 0.07 × number_of_hard_concepts + time_bonus + learning_gain
threshold1 = 0.35; threshold2 = 0.65
```

| Component | Values |
| --- | --- |
| Mastery score | low 0.25; medium 0.53; high 0.83 |
| Time bonus | urgent -0.08; soon 0; plenty +0.08 |
| Learning gain | rest 0; light +0.18; intense +0.48 |

Mastery has the largest baseline effect. Each hard concept subtracts the same
small amount to avoid assuming one topic dominates the exam. More time represents
room for consolidation; it is not a count of future sessions. Intense study gives
a larger learning gain, while the sigmoid produces diminishing returns when the
student is already well prepared. This CPT has 216 parent configurations and
648 probabilities (3 outcomes per configuration).

### StressAfter CPT

```text
score = current_stress_score + cramming_load + action_load
threshold1 = 0.20; threshold2 = 0.55
```

| Component | Values |
| --- | --- |
| Current stress score | low -0.25; medium 0.05; high 0.40 |
| Cramming load | urgent +0.12; soon +0.06; plenty 0 |
| Action load | rest -0.30; light +0.03; intense +0.40 |

Close deadlines add pressure. Recovery lowers predicted stress; a five-hour block
raises it. This CPT has 27 parent configurations and 81 probabilities. StressNow
is observed, while StressAfter is uncertain; they are different variables.

### ExamSuccess CPT

```text
Pr(pass | preparedness, stress) = max(0.01, base_pass - stress_penalty)
Pr(fail | preparedness, stress) = 1 - Pr(pass | preparedness, stress)
```

| Preparedness | Low stress | Medium stress | High stress |
| --- | ---: | ---: | ---: |
| low | 0.12 | 0.07 | 0.01 |
| medium | 0.62 | 0.57 | 0.46 |
| high | 0.96 | 0.91 | 0.80 |

Stress lowers predicted performance even when knowledge is strong. The floor of
0.01 avoids an impossible pass event. None of the model's CPTs use 0 or 1.

## Inference task

This is **belief updating/predictive inference**, followed by expected-utility
maximization. It is not an MPE or MAP query.

For each candidate action `a`, query the **joint distribution**:

```text
X = {ExamSuccess, StressAfter}
e = {Difficulty1, Difficulty2, Difficulty3, Mastery, StressNow, DaysRemaining, Action=a}
Y = {Preparedness}
Pr(ExamSuccess, StressAfter | e)
```

The implementation calls pgmpy's built-in `VariableElimination.query`. The hidden
Preparedness variable is summed out. ExamSuccess and StressAfter are dependent,
so the six joint outcomes are retained. In this particular graph the query can
also be written:

```text
Pr(E,R | e) = Pr(R | S,T,A) × sum_P Pr(E | P,R) Pr(P | D1,D2,D3,M,T,A)
```

Tests compare every outcome to this separate enumeration and compare variable
elimination with `BeliefPropagation`, the junction-tree method demonstrated in
the inference slides. The main program uses variable elimination throughout.

## Actions and utility

| Action | Concrete calendar behavior |
| --- | --- |
| rest | Zero study hours; replace today's planner block with a transparent all-day recovery note |
| light | One-hour review; allocate more minutes to hard concepts |
| intense | Five-hour protected study block, with short breaks within the topic allocations |

The intensive block is a study commitment, rather than an optional reminder.
The program cannot enforce attendance. A one-hour review assigns concept weights
of 2 for hard and 1 for easy; the five-hour block uses the same proportions.
Breaks are included in the calendar duration, so allocations are block minutes,
not five hours of uninterrupted work.

```text
U(E,R,a) = 100 × I(E=pass) - w × stress_cost(R) - 1.2 × hours(a)
stress_cost(low)=0; stress_cost(medium)=9; stress_cost(high)=28
default w = 1
EU(a | e) = sum_E sum_R Pr(E,R | e, Action=a) × U(E,R,a)
chosen_action = argmax_a EU(a | e), restricted to actions that fit today
```

This utility depends explicitly on **both queried variables**. A pass earns 100
units. High stress costs more than medium stress. Study time has a modest
opportunity cost, preventing an almost-mastered student from always receiving a
five-hour block. `stress_weight` expresses student preference; increasing it can
make recovery optimal. It is not a CPT probability.

## Worked decision

For the balanced student, the inputs are one hard concept, two easy concepts,
medium mastery, medium stress, and five days remaining. Under light review:

```text
preparedness score = 0.53 - 0.07 + 0 + 0.18 = 0.64
stress score       = 0.05 + 0.06 + 0.03 = 0.14
```

Summing the six joint outcomes gives approximately 71.6% pass probability, 3.6%
high-stress probability, and EU 66.22. Rest gives EU 52.77 and intensive study
61.00. Thus the planner selects light review if a one-hour slot exists. Topic
allocation is 30 minutes of Bayesian networks and 15 minutes each of search and
expected utility. A calendar occupied until 11:00 moves that block to 11:00-12:00.

## Scheduling and replanning

The planner checks half-hour start times within the student's local study window,
after the current time and ending at least 30 minutes before the exam. It respects
busy timed events, all-day events, and ongoing events that began before today.
Transparent events do not block time. The current planner event is excluded
from availability checking so that it can be replaced.

Each action's utility is computed even if it cannot fit, and infeasible actions
are labeled in the report. The highest-utility feasible action wins. Exact ties
favor fewer hours. Rest is always feasible. The rest marker does not erase
lectures or other personal events. The same student/course/exam/day produces a
stable event ID, so repeated writes update a single planner-owned event.

## Sensitivity and limitations

Run `python main.py sensitivity` to vary stress weight (0.5, 1, 1.5, 2) and the
hard-concept readiness penalty (0.05, 0.07, 0.09), changing one parameter at a time.
The saved CSV contains all action utilities. This makes the effect of subjective
numbers visible, as recommended in the Bayes-net lecture.

The struggling student's recommendation is sensitive: raising the hard-concept
penalty from 0.07 to 0.09 changes intensive study to rest because predicted
learning benefits no longer outweigh the modeled costs. The balanced and
advanced scenarios keep their default choices across this CPT range. This is a
reason to calibrate the model with real observations before relying on it;
the default demonstrations alone do not establish that the policy is robust.

The model is small enough to explain, but has limitations: handcrafted and
uncalibrated probabilities, binary concept difficulty, aggregate mastery,
independent observed roots, no explicit completion/quiz model, and no multi-day
lookahead. It replans daily from actual supplied observations; it is not a
dynamic Bayesian network or a global optimizer across courses. Multiple exams
are planned sequentially. The scheduler checks the selected calendar, so
commitments in other Google calendars must be copied into it or supplied there.
Five-hour actions require a contiguous slot. All-day exams are interpreted as
starting at local midnight; use timed exam events for same-day planning.
