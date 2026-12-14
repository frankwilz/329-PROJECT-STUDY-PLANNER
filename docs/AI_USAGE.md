# AI ASSISTANCE FOR CPSC 329 PROJECT

- Used OpenAI Codex to help build the Python study planner. Codex proposed the
  Bayesian network, selected the initial CPTs and utility weights, and wrote the
  inference, scheduling, and Google Calendar code.
- Used Codex to create synthetic student scenarios, automated tests, the HTML
  demo, and the project documentation. I supplied the project brief, course
  slides, grading rubric, and campus photo.

## prompts

- Use exam success and stress to choose among intensive study, light review, and rest.
  Connect it to a calendar API and show how the decision changes across
  student scenarios.
- Use the supplied campus photo as the HTML background and make the results
  easier to navigate.

## verification

- Ran 36 automated tests in a clean copy of the project. Checked the joint
  probabilities against direct enumeration and a second exact inference
  method. See the [test cases and inputs](TESTING.md).
- Reproduced the offline calendar demo. The planner saved an 11 a.m. review
  after the sample lecture and reused the same event ID during replanning.
- Checked the HTML on desktop and mobile. Tested Google Calendar requests
  with simulated responses. Live Google account verification is pending.
