# First five guided lessons

Cody authorized a polished usable first release on 2026-12-10, building on the
onboarding candidate `5f9d6be`. Target: lessons 01–05, one selected language to
start, with all four existing language variants supported by the guide.

## Progression and assets

| Lesson | Prerequisite | Capability / workshop purpose | Exercise assets |
| --- | --- | --- | --- |
| 01 Filament math | Read a small function and a test | Convert filament length and weight for job estimates | Existing lesson README, stubs and teammate tests; guide.toml |
| 02 Nozzle temperature | Functions and red/green/refactor | Make boundary decisions and write enclosure tests | Existing lesson README/stubs/tests; guide.toml |
| 03 Spool | Functions and boundary cases | Encapsulate inventory and test changes in state | Existing lesson README/stubs/tests; new guide.toml |
| 04 Material | Spool data and boundary decisions | Replace free-form strings with a closed set | Existing lesson README/stubs/tests; new guide.toml |
| 05 Bad input | Objects, typed materials and tests | Reject invalid input and protect inventory on failure | Existing lesson README/stubs/tests; new guide.toml |

Files in each lesson README remain the authoritative asset manifest; the guide
files must point to those exact existing files. No new binary assets are needed.

## Release behavior

- Preserve lesson 01/02 exercise order and keys; append guides for 03–05.
- Keep learner-owned test/code tasks and progressive hints. Use scaffolding and
  prompts, never solve learner stubs or edit lesson tests to obtain green runs.
- Show workshop purpose, current step/action, available hints and completion
  feedback in a readable narrow VS Code sidebar. Keep keyboard terminal parity.
- Historical completion and current check status must be distinguishable.
  Infrastructure failures must never count as a passing check or test-first red.
- Expose the existing "You practised" feedback and a concrete next step; manual
  confirmations wait for Next so the learner can read it. Hints are unpenalized.
- Show actual guided coverage and an honest ending/return point. Completion is
  recorded activity, not mastery. No XP, streak penalties, accounts or backend.
- Derive any visible lesson receipts from existing completion; add no reward
  persistence. Existing progress and language distinctions must survive.
- Lesson 02's enclosure practice now requests five cases (four materials and an
  unknown). Earlier three-test completion stays recorded and navigable; show
  "More tests requested" separately from the existing tests' pass/fail results.

## Acceptance

Run guide/renderer/extension/installer regressions, lint and guide structure
checks. Verify new guide test selectors against real stub test output in all
four languages where available. Exercise actual Codespaces installation, first
run, hints, completion/next, resume, historical-done/current-red and new lesson
entry points using clearly labeled disposable state. Do not read the solutions
branch. Synthetic passing reports verify state transitions, not exercise
solutions or learner outcomes. Record unexercised boundaries explicitly.

Independent Standards and Spec reviews plus real browser inspection are required
before calling this candidate ready. Publish a dependent feature PR, keep the
onboarding PR reviewable, and do not merge without Cody's instruction.
