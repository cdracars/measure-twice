# Opening mission pilot

Cody authorized this pilot on 2026-12-11 after reviewing Measure Twice's purpose:
help AI-assisted programmers understand, test and judge the code they ship.
Retain the current course as the foundation. Park the requested side-by-side
language workbench in docs/ideas.md.

## Audience and delivery

Someone who reads code and knows a programming language, before creating a
Codespace. Deliver a static browser mission in `try/`, with no account, install,
runtime download, external requests or new package dependency. This is a bounded
guided code review with numeric test inputs and finite patch choices, not a
general code editor, a PHP interpreter or a replacement for lessons 01–05.

## Progression

| Stage | Learner task | Observable result |
| --- | --- | --- |
| Predict | Inspect a small JavaScript rule and two green tests; predict a 120 g job with 100 g left | Execute the rule and see the stock go negative |
| Investigate | Supply a test with remaining grams, required grams and expected decision | A valid counterexample exposes the shipped rule; a mistaken expectation is explained |
| Repair | Choose a condition, then run the suite | Existing tests, learner case and an exact-fit boundary run against the chosen rule |
| Transfer | Predict both the decision and remaining stock for a changed job before executing | A wrong prediction gets guidance and new amounts, without revealing the attempted result |
| Continue | Read what was practised and choose the existing course | Explicit link to the candidate course, Codespaces setup, replay and a local-first route |

The requirement: with non-negative whole grams and a positive job size, accept
when enough filament remains, including an exact fit. Refusal leaves inventory
unchanged. These input limits are stated in the mission and validated at its
boundary. Numeric parsing must reject empty, fractional and out-of-range inputs.

## Experience and acceptance

- A meaningful decision is available on first load. Target: within 90 seconds;
  this is a usability goal, not a measured result.
- Show the actual selected JavaScript predicate and execute that same predicate.
  Visual stock and decisions derive from its result. No simulated test outcome.
- Show expected versus actual results in text as well as color. A green suite
  cannot unlock the ending without the changed-case prediction.
- Hints have no penalty; wrong choices invite investigation. No scores, timer,
  streak, account, analytics, persistent reward or course-progress writes.
- Keyboard-operable forms, visible focus, polite live feedback, responsive at
  360 px and desktop widths, and reduced-motion support. No horizontal page
  overflow. Code may scroll within its own region.
- Refresh deliberately starts the short mission over; say so. Do not imply that
  this proves mastery or that the browser mission backs up full course progress.
- Keep existing lessons, tests, guide keys and saved progress unchanged. Do not
  read the solutions branch or solve existing exercise stubs.

## Asset manifest

`try/index.html`: mission, instructions and inline spool illustration.
`try/style.css`: responsive workshop layout.
`try/mission-model.js`: finite code patches, input contract and executed checks.
`try/app.js`: browser journey and accessible feedback.
`try/mission.test.js`: behavioral checks for the mission's public model.
These are original course assets, separate from learner exercise answers.
`try/icon.svg` reuses the existing guide-panel icon, and `.nojekyll` permits a
plain static Pages deployment. Only `try/` is published to the pilot site;
repository metadata, learner files and the guide itself are excluded.

Verify the real journey, including a passing but unhelpful test, wrong expected
answer, inadequate patch, exact-fit repair, wrong transfer prediction and replay.
Record browser evidence separately from automated checks and learner outcomes.
