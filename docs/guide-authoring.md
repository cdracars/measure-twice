# Authoring a guided lesson

Read AGENTS.md, CURRICULUM.md, GLOSSARY.md and the ADRs first. Keep the lesson
README, its existing stubs/tests and `guide.toml` consistent in every supported
language. Learners write exercise code and their own requested tests.

## Lesson and step fields

Each guide has a `title`, `intro`, one-sentence workshop `purpose`, `[files]`
entries for each language's `edit` and `tests` paths, and ordered `[[exercise]]`
steps. A step has a title, task, test selection and `learned` feedback. The
learner sees the latter as **You practised**, not as a mastery claim.

- `read`: a checklist before code; intentional test failures are expected.
- `check`: the selected tests must pass and meet `min_tests` (default 1).
- `tests-first`: also requires an observed failed selected run. This is a
  practice aid, not proof of development order or test quality.
- `confirm`: a checklist confirmed manually while its selected tests pass.

Both checklist kinds wait for explicit Next after confirmation. Provide a
checklist for them and three progressive hints for coding steps, including
language-specific text when syntax differs. Hints carry no penalty.

`tests` is `"all"` or a list of case-insensitive test-name substrings; underscores
and hyphens normalize to spaces. `exclude` removes matching names. Select test
cases, not class/describe headings. Prefer positive function-specific phrases;
broad exclusions such as `"accepted"` can hide legitimate learner tests. Test
the selection against natural new case names as well as the shipped suite.
Names outside that contract can land in another group; the guide cannot infer
which function an arbitrary test exercises. State the required naming rule.

A red observation means an adequately sized selected group had a failing run.
It does not establish that each newly added test failed, or failed for the right
reason: a starter failure or a typo can supply the red. Ask learners to inspect
their own new failures. Do not describe this as enforced test-first reasoning.

Keep historical completion separate from current results. `needs-tests` means
the selected group is below the current threshold, including an older completed
step revisited after requirements change; it must not claim passing tests fail.

When required test-name groups are **learner-authored**, declare the exception
explicitly. A group may start empty (lesson 03), or with one shipped example
whose name differs from the names requested for the learner's cases (lesson 05):

```toml
kind = "tests-first"
learner_tests = true
tests = ["consum"]
min_tests = 3
```

Only `verify --structure` permits those declared phrases to have no matches yet.
It still checks guide schema, file paths and runner completion. Full verification
requires enough real passing tests. A numerical threshold cannot establish
distinct cases or good assertions; state the cases and ask the learner to review
them. Do not change supplied tests to obtain green results.

## Preserve progress and qualify changes

Saved keys currently contain lesson number, **step position** and language.
Do not insert or reorder released steps without an explicit progress migration.
Adding a guide for a new lesson preserves existing keys, but increases the total
guided-step count. Completion history does not mean the code is still correct:
the engine separately reports the latest check status.

Run the guide tests, panel tests and `./scripts/guide verify --structure` with all
four toolchains. A complete report may contain failures from later unfinished
steps; those do not block the current selection. A runner error never establishes
test-first red or automatic completion. Check code and stage in terminal and panel.

Follow the repository's solutions-branch authorization before full reference
verification. Record that check as unperformed when access was not authorized;
synthetic passing reports qualify guide transitions, not exercise solutions.
Finally install the actual candidate extension and walk the lesson in Codespaces
or a supported Dev Container. Unit tests alone do not establish that journey.
