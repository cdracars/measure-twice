# First-five candidate acceptance, 2026-12-11 UTC

The candidate adds 24 guided steps across lessons 01–05. Exercise stubs and
lesson tests remain unchanged. The original learner checkout was not used.
No solutions branch was read and no exercise was solved.

## Source and runtime identity

- Baseline: `5f9d6be0592af0aa73862a80b2ec1fd30fb882ad` (onboarding PR #4).
- Fresh Codespace created at `dc438438a67d23b98dd73e47322d7e059793b4ba`, then
  updated to the corrected candidate and reinstalled/reloaded in place.
- Broad journey source: `c2d6c4d1852adf8d945cebecc288a06059ef4551`.
  Review corrections were reinstalled and reloaded at
  `9ec6714c1f9cfaad0cd58f5c17f5b757cf071234`.
- Actual VS Code Server registered the packaged panel version 0.2.0 using its
  attached remote CLI. Reload also exercised the installer's already-registered
  path. Tests using a mock CLI are separate evidence.
- Runtime: Python 3.13.5, Node 22.24.0, PHP 8.4.28 and cargo 1.100.1, on the
  default two-core Codespaces machine. This does not qualify minimum versions.

## Browser acceptance matrix

| Requirement | Action and observed result | Status |
| --- | --- | --- |
| First use | Created candidate Codespace, accepted folder trust, saw installed panel and chose Python | Passed |
| First step | Expected six TODO failures; file buttons opened existing tests/stub and rendered lesson README | Passed |
| Completion and Next | Confirmed reading step; completion stayed visible with You practised and Next up; explicit Next moved to weight calculation | Passed |
| New lesson entries | Opened 03 Spool, 04 Material and 05 Bad input using disposable position fixtures; purpose, task, paths and real stub failures agreed | Passed |
| Learner-authored empty group | At 03.5, no consume tests existed; panel requested at least three, without awarding completion/red evidence; hint button revealed the state-transition hint | Passed |
| Historical completion | Seeded historical done for an unchanged failing stub; panel said Completed earlier / Latest check failing and retained history | Passed |
| Revised count | Real engine projected a labeled synthetic report of three green enclosure cases with earlier completion; installed panel showed More tests requested and kept Next | Passed, synthetic report |
| Revisited reading | Real engine projected a labeled synthetic green reading report; installed panel showed Passing without intentional-red copy | Passed, synthetic report |
| Ending and review | Seeded all 24 Python completions; five finite receipts appeared, 06–10 remained explicitly unguided; terminal button and documented back command reopened a finished step | Passed |
| Reload | Reloaded installed candidate; completed-route view and receipts remained consistent | Passed |
| Language isolation | With 24 seeded Python completions, adding TypeScript showed 24/48 and its first reading step remained unfinished | Passed |
| Theme | Inspected dark and Light Modern in the browser; repaired pale light-theme success text and added contrast regression coverage | Passed within inspected themes |

Seeded progress tests above validate UI/history rules, not earned learner
completion or learning outcomes. Those fixtures are confined to the owned
Codespace and are removed from the prepared starting state after testing.

The earlier onboarding run additionally exercised actual missing-tool advice,
retry, malformed progress, moving the bad file aside, quit/reopen and retained
hints. See [onboarding acceptance](2026-12-onboarding-acceptance.md).

Actual lesson 03 entry, with an explicitly seeded position and real failing
starter tests (71d6a96):

![Spool lesson in the installed guide panel](evidence/first-five-spool.png)

Historical completion fixture against unchanged failing code (c2d6c4d):

![Completed earlier, latest check failing](evidence/first-five-history.png)

Review-correction display fixtures at `9ec6714` (synthetic reports, not solved
exercises or learner outcomes):

![Earlier completion with more tests requested](evidence/first-five-more-tests.png)

![Revisited reading step with green results](evidence/first-five-reading-green.png)

## Automated checks

- 164 guide tests pass on Windows (five platform skips). The accidental
  collection of a helper as a test was removed, eliminating its old warning.
- 49 panel tests pass, including real activation/state-to-view execution with
  a stand-in VS Code API and execution of the inline checklist/disclosure script.
- 11 installer/package tests pass on WSL. These mock CLI lifecycle failures;
  real installation is separately covered above.
- Real Codespaces structure verification: **24 exercises, zero problems**, with
  PHP, Python, TypeScript and Rust actually executed. Learner-authored names are
  explicitly declared; enough real tests are still required for completion.
- Guide, panel and installer suites also passed together inside Codespaces
  before the final selector regression was added. Subsequent exact-source CI
  reruns cover that additional regression.
- Python lint/format and TypeScript checking pass locally. The exact-source
  [CI lint job at 9ec6714](https://github.com/cdracars/measure-twice/actions/runs/48717977938)
  passes, including structure, guide/panel/installer tests, PHP syntax and Rust
  lint/format. Existing exercise jobs fail on intentional unsolved TODOs; they
  were not weakened.

## Standards

Independent review of `5f9d6be..dc43843` found a high-impact lesson 05 exclusion
bug and three documented-rule issues. Corrections now use positive learner
groups, prevent read confirmation after an observed runner error, keep check
status in Python, and supply the missing glossary terms. Regressions cover
natural accepted/rejected/verdict names and cross-group leakage. The reviewer
sampled some large diff sections and did not run the suites or Codespace.

Low-priority maintainability judgments about repeated completion-card branches
and phrase-based grouping remain design trade-offs, not passed correctness
checks. Progress keys are still positional: released 01/02 order is unchanged;
future reordering requires migration.

## Spec

The Antigravity review failed on quota and is not a passing review. With Cody's
approval, a fresh Claude Sonnet review examined `5f9d6be..1dfe01a`. It found no
hard blocker, but requested correction of misleading feedback for old lesson
02 completions with three passing tests. The engine now emits `needs-tests`,
retains history and navigation, and displays the current count without claiming
the tests fail. A revisited reading step with green tests now reports passing.
Engine and renderer regressions cover both cases and an empty learner group.

The review also identified the limits of the red observation: a failing starter
can satisfy it even if newly added tests pass. Lesson 04/05 instructions and the
authoring reference now state that explicitly and ask learners to inspect each
new failure. Test grouping still requires the documented function-name marker;
unprefixed names cannot reliably be assigned to a function. This is a known
authoring contract, not semantic coverage analysis.

The reviewer used source inspection and two small repros, not a full suite or
browser rerun. The real browser viewport was 1280×800 with a 297 CSS-pixel guide
sidebar. Terminal Done/Next/quit/resume transitions have regression coverage;
the browser evidence does not establish a complete keyboard-only learner run.

## Limits

No human newcomer study, solution-branch verification, complete learner green
run, local Docker creation, macOS install or minimum-runtime qualification was
performed. High-contrast support has structural tests but no live theme run.
The root README opens as source Markdown on first creation; the guide opens
lesson READMEs as rendered previews. Source checks do not establish mastery.
