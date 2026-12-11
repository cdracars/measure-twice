# Newcomer setup fixes

Implementation scope approved by Cody on 2026-12-10 after the setup council.
Baseline: `deaadff52389451a9cbf77c093d39f36c6e3c4dc` on `main`.

## Problem and expected behavior

A newcomer should reach the first guided exercise, understand its intentional
failures, get actionable setup errors, and return to the same workspace.

- Preserve missing-tool and startup problems through guide state and panel
  refresh. A retry must run the guide again rather than hide the cause.
- Keep a stable error code and failing stage visible through the affected
  startup wrapper, terminal and panel boundaries.
- Describe panel actions with button names. Explain that selecting several
  languages repeats each lesson before advancing; recommend one to start.
- Document POSIX/WSL support honestly. An unsupported native Windows watch
  must exit with guidance rather than silently ignore keyboard input.
- Preserve LF launchers without changing byte-sensitive lesson fixtures.
- Help and setup diagnosis must remain available with damaged progress;
  commands requiring that progress must preserve its bytes and report recovery
  instructions instead of silently resetting it.
- Install the panel with a supported extension registration mechanism at a
  lifecycle stage where the VS Code CLI exists. Optional dependency warmup
  must not prevent essential panel installation. Installation must be retryable.
- Give one start path, first-use instructions, and explicit stop/resume/backup
  guidance. Correct the Codespaces resume link and billing description.

## Boundaries

No exercise implementations, lesson test changes, solution-branch access,
gamification, language removal, selective toolchain installation, persistent
rewards, stable-ID migration or course redesign. No extension marketplace
publication is included. Cody subsequently required real browser onboarding
runs. Use the candidate branch in a fresh Codespace when an authenticated
session is available; record any access or billing gate instead of treating
fixture tests as browser acceptance.

Existing learner workspaces and progress remain untouched. Implementation and
tests use a separate integration clone and disposable fixtures. Changes are
reviewed against this baseline before publication on a feature branch.

## Validation and remaining acceptance

Automated checks must cover the actual extension state-to-view route, missing
tools and retry, stale running state, startup diagnostics, preservation of bad
progress, panel wording, and packaging/installation success and failure.
Run guide and panel suites, relevant lint/syntax checks, and guide structure
verification where the required toolchains exist. Report unavailable checks.

Source and mocked CLI checks do not establish installed-extension acceptance.
A fresh Codespace and local Dev Container still need a real journey through
panel installation, language selection, expected initial red tests, hints,
quit/reopen and recovery. Learners write their own exercise code.

The existing CI also runs unfinished exercise suites on feature branches.
Report those expected failures separately; do not change exercise tests or
weaken their checks to produce a green onboarding PR.
