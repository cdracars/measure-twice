# Opening mission acceptance, 2026-12-11

Source: `8ea92f1d62b92f610139b7125b3b0f4d0c1dee0e`, based on the reviewed
first-five candidate `5930183`. Owning repository: cdracars/measure-twice.
No existing exercise stubs, lesson tests, guide state or solutions were changed.

## Delivery

The public pilot is <https://cdracars.github.io/measure-twice/>. GitHub Pages
serves the root of `gh-pages`, an exported `try/` subtree. The API reported
deployment `6366edf5c69820a3508a987d709278163d5bfb20` **built**, with no build
error. That tree contains only the static mission. No repo metadata, learner
code, credentials or full-course progress files are published by this export.
The course PR stack remains unmerged; this site is a pilot deployment.

To update deliberately, start from a reviewed, committed source revision:

```sh
git subtree split --prefix=try HEAD
# Inspect the returned commit/tree before publishing it:
git push origin <returned-commit>:refs/heads/gh-pages
```

Use a normal fast-forward push. Do not force-push over another publisher.
GitHub Pages Settings uses `gh-pages` at `/`. No npm build or server is needed.
Changes outside `try/` do not change the deployed subtree. Check the Pages
build's commit and repeat the hosted journey after publishing.

## Browser observations

T3's real Chromium browser exercised the local server and the public HTTPS
site. Desktop sizes included 1067×667 and 1280×900; mobile CSS viewport 360×800.
Viewport emulation is not a physical-device or mobile-browser qualification.

| Journey | Observed result |
| --- | --- |
| First load | Executed JS condition visible beside the prediction on desktop; mobile places code and decision before the full bench |
| Wrong initial prediction | Explained actual behavior; job started and balance became −20 g; spool drawing emptied |
| Harmless passing test | 100/25, expect start: green result, Repair remained locked |
| Wrong expectation | 60/90, expect start: green result accurately described as endorsing the bug, Repair remained locked |
| Counterexample | 60/90, expect refuse: red result, Repair unlocked |
| Changed case inputs | Editing stock after a valid counterexample re-locked Repair until another run |
| Original patch | New case still failed and the next stage remained locked |
| Strict repair | `>` refused overdraw but failed the 80/80 exact-fit test |
| Correct repair | `>=` passed all four checks and refused overdraw without changing stock |
| Wrong transfer | Incorrect 45/60 prediction did not reveal its result; a new 90/40 case appeared |
| Correct transfer | Predicted start/50 for 90/40; actual balance 50 g, ending unlocked |
| Refusal transfer | Public run predicted refuse/45 for 45/60; actual stock stayed 45 g |
| Changed prediction | Editing an already correct prediction re-locked the ending until checked again |
| Replay | Returned to first stage, original rule, two starter tests and unselected radio choices |
| Mobile forms | Supplied counterexample, selected repair and ran all tests at 360 px; no horizontal page overflow (345 px content width) |
| Missing input | Native required validation rejected incomplete case/empty expected-outcome choice |
| Keyboard | Tab/Enter submitted the initial prediction; complete keyboard-only and screen-reader audits remain pending |
| Continuation | Pinned README page opened successfully with Codespaces/local instructions; anchors remain stable after feature-branch deletion |

Hosted browser resources were same-origin CSS and JS. The observed public run
reported no console errors. No account, runtime download or course setup was
needed to run the mission. This does not measure human time-to-first-decision.

![Hosted desktop opening](evidence/opening-mission-desktop.png)

![Hosted mobile repair](evidence/opening-mission-mobile.png)

## Standards

Independent Claude Sonnet review found no documented-rule violations. Its
strongest correctness concern was feedback describing a red test while a wrong
expectation had produced green. Corrected that branch and exercised the exact
case in the browser. Also bound the documented local server to loopback, pinned
course links, derived spool geometry from stock, invalidated edited inputs and
centralized expectation checks. Code display tolerates arrow whitespace; there
is no minification step. Review was static plus four model tests, with some
large-file sampling; it did not include the final hosted layout.

## Spec

Independent Claude Sonnet review requested stronger transfer practice,
distinct continuation routes, active expectation choice, visible consequences,
mobile ordering and actual no-install delivery. These were implemented and
checked as recorded above. Transfer now asks for decision and remaining stock,
and a wrong answer changes the numbers without exposing the attempted result.
The review itself used source/model checks, not the browser or a human learner.

The side-by-side language workbench remains explicitly deferred in
`docs/ideas.md`, including familiar PHP, idiomatic target code, aligned scrolling,
mobile switching and deliberate answer reveal. No comparison UI was built.

## Automated checks and limits

- Four mission-model behavior tests pass. CI now runs them in the lint job.
- 164 guide tests pass locally on Windows (five platform skips); 49 panel tests
  pass. Python lint/format, TypeScript checking and JS syntax pass.
- Exact source `8ea92f1` [CI lint passes](https://github.com/cdracars/measure-twice/actions/runs/48815126509),
  including four-runtime structure, guide/panel/mission/installer checks and
  language lint. Existing exercise jobs remain red on intentionally unsolved
  stubs, with checks preserved.
- No learner study, measured engagement gain, mastery assessment, Safari/Firefox
  run, physical mobile run or full accessibility audit was performed. This is
  a finite code-review mission, not a general editor or PHP execution engine.
