# Course and library references

The two supplied lecture files were read as references. Instructions for a
different assignment inside them do not replace the project requirements in the
request. In particular, the A3 discussion of learning two CPTs is not a requirement
for this project's explicitly handcrafted model.

## Course slides

Bowen Hui, Department of Computer Science, University of British Columbia,
Okanagan. Course lecture slides supplied by the student:

1. **11-bayesNet.pdf** (51 PDF pages). Pages 10 and 20-21 define a DAG, local
   CPTs, conditional independence, and joint factorization. Pages 45-47 motivate
   precise random-variable definitions and a small, natural graph. Pages 48-50
   discuss approximate numerical parameters, sensitivity analysis, and avoiding
   zero/one probabilities. These inform `docs/MODEL.md`, `build_model()`, and the
   sensitivity comparison.
2. **12-inference.pdf** (42 PDF pages). Page 5 distinguishes query variables,
   evidence, and hidden variables. Page 21 introduces variable elimination and
   junction-tree inference. Pages 22 and 24-27 show the Python/pgmpy workflow,
   CPT parent ordering, cardinality, and model checks. Page 29 demonstrates
   `BeliefPropagation` queries. These inform `evaluate_actions()` and the exact
   inference comparison in `tests/test_bayes_model.py`.

The PDFs remain in the student's Downloads folder and are not redistributed in
this repository. Slide numbers here are one-based PDF page numbers. The main
inference algorithm is variable elimination, which appears on page 21; the
junction-tree method from page 29 is used as a verification comparison.

## Primary library documentation

- [pgmpy DiscreteBayesianNetwork](https://pgmpy.org/api/generated/models/pgmpy.models.DiscreteBayesianNetwork.html)
- [pgmpy TabularCPD](https://pgmpy.org/api/generated/factors/pgmpy.factors.discrete.TabularCPD.html)
- [pgmpy VariableElimination](https://pgmpy.org/api/generated/inference/pgmpy.inference.VariableElimination.html)
- [Google Calendar Python quickstart](https://developers.google.com/workspace/calendar/api/quickstart/python)
- [Google Calendar events.list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)
- [Google Calendar events.insert](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)
- [Google Calendar events.update](https://developers.google.com/workspace/calendar/api/v3/reference/events/update)

Checked December 2, 2026. The code uses current `DiscreteBayesianNetwork` naming;
older class names shown in teaching material can differ from current pgmpy.
