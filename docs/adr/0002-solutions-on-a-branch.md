---
ontology: true
type: decision
domain: course-ci
status: active
summary: Preserve unsolved course exercises while validating authoring and solution branches appropriately.
tags: [ci, course, testing]
relatedTo: [../../CURRICULUM.md]
---

# 2. Solutions on a branch

Date: 2026-10-16

## Status

Accepted. Amended 2026-12-14 for explicit course-authoring validation.

## Context

Learners should see stubs and failing tests, not answers. But every test must
be provably passable, or a learner can get stuck on a broken exercise.

## Decision

- `main` holds the course: lesson text, stubs, and tests. Its tests fail on
  purpose.
- The `solutions` branch is `main` with every stub implemented.
- CI runs formatting, linting, and type checks on every branch.
- In the canonical `cdracars/measure-twice` repository, pushes to `main` and
  the explicitly designated `feat/learner-baseline-pilot` branch use the
  `course-authoring` job. Same-repository PRs from designated branches to
  `main` use it too. That job runs guide tooling tests, guide structure
  validation, guide panel tests and opening mission tests without solving stubs.
- Other branches, forks and PRs keep the complete exercise suite and PHP 8.3
  checks. In particular, `solutions` must always be green. The allowlist lives
  in `scripts/ci_mode.py`; adding a course-authoring branch is an explicit,
  reviewed change. A branch prefix or a PR targeting `main` alone is insufficient.
- This amendment fixes authoring PRs failing on intentionally unfinished
  exercises. It does not weaken learner tests or mark stubs as solved.
- When a lesson is added to `main`, `main` is merged into `solutions` and the
  new stubs are implemented there.

## Consequences

- A learner working on their own branch or fork gets real test results in CI.
- Answers are public but one deliberate step away.
- `solutions` can fall behind `main`. A lesson isn't marked **ready** in
  `CURRICULUM.md` until `solutions` passes it.
