# Five-minute demonstration

1. **Show the model.** Open `docs/MODEL.md`: ten variables, three concept
   difficulties, two query variables, and hidden Preparedness. Explain the DAG
   and identify the observed evidence. CPT numbers are handcrafted, not learned.
2. **Run `python main.py demo`.** Open `output/demo/report.html`. Point out that
   every action has a predicted pass probability, stress probability, and EU.
   The struggling student gets five hours, balanced student gets one hour, and
   advanced student gets rest.
3. **Isolate concept difficulty.** Scroll to the final two report cards. All
   inputs except the concept difficulties stay fixed. The chosen action changes
   from light review to intensive study.
4. **Explain one calculation.** Open `output/demo/balanced/plan.json`.
   Each action has six outcomes. Multiply probability by utility and add them.
   Light review's EU is 66.22, compared with 52.77 for rest and 61.00 for intense.
5. **Show adaptation and constraints.** `output/demo/replanning.json` changes
   intensive study to rest from updated observations. Only one event remains.
   Run the command below to show that a lecture pushes review to 11:00.
6. **Show the calendar.** Import an `.ics` file for an offline illustration, or
   use the Google setup to read a real `Exam:` event, preview, and write a session.
   Clearly distinguish local/mock demonstrations from the live API connection.
7. **Show verification and sensitivity.** Run `python -m pytest -q` and
   `python main.py sensitivity`. Increasing the stress weight can switch a
   struggling student to rest. Explain why the numbers are assumptions.

```bash
python main.py plan --profile examples/balanced.json --calendar-file examples/calendar.json --date 2026-12-02
```

Likely questions:

- **Why not always study intensely?** Diminishing readiness gains, stress, and
  time cost reduce expected utility for prepared students.
- **Is this a dynamic Bayesian network?** No. It is a one-day Bayesian decision
  model that replans from new observations. It does not simulate unobserved learning.
- **What gets queried?** The joint distribution of ExamSuccess and StressAfter,
  given observed inputs and a fixed candidate action.
- **Why use a joint distribution?** Stress and success are dependent; the
  calculation evaluates all outcome combinations explicitly.
- **What if no study block fits?** Infeasible actions are shown, and the best
  feasible action is chosen. Rest is always possible.
- **What is left before submission?** Author details, personal review of the
  assumptions and write-up, any required assistance acknowledgement, and the live
  Google Calendar demonstration after providing OAuth credentials.
