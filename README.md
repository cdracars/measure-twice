---
ontology: true
type: reference
domain: measure-twice
status: active
summary: Measure Twice course setup and learning workflow.
tags: [course, learning]
relatedTo: [docs/adr/0002-solutions-on-a-branch.md]
---

# Measure Twice

*Measure twice, cut once: write the test, then the code.*

A hands-on course for programmers who can get software built, often with AI
writing most of it, but want to understand what they're shipping. You'll
practise test-driven development, domain modeling, and software architecture
in **PHP, Python, TypeScript, and Rust** by building **Jig**, a manager for a
maker's workshop: 3D printers and other machines, the jobs running on them,
the materials they use up, and a log of what happened.

**Start here:** lessons **01–05** have a guided workshop path, from your first
test to a spool that protects its inventory from bad input. Lessons 06–10
continue through their READMEs; the architecture track is planned. See
[CURRICULUM.md](CURRICULUM.md) for the plan.

## Who it's for

- You can read code and get things working, but you lean on AI or copy-paste
  more than you'd like.
- You know at least one of the four languages reasonably well. The course
  uses the one you know as a reference point for the ones you don't.
- You want the habits that make AI-written code safe to accept: tests first,
  clear models, deliberate structure, and critical review.

No 3D printer needed. Every lesson explains the workshop details it uses.

## How it works

Each lesson is one problem. **Start with just the language you know best**,
so the problem is clear before the syntax gets in the way. Comparing languages
is optional. If you select several, the guide repeats each lesson in every
selected language before moving to the next lesson, strongest first. You get
a stub (a function left for you to write) and a set of failing tests.

1. **Red:** run the tests, read why they fail.
2. **Green:** write the simplest code that passes.
3. **Refactor:** make it clean while the tests keep you safe.
4. **Your test:** add a test of your own.

Early lessons give you the tests. Later lessons give you a requirement and
expect you to write the tests yourself. That progression *is* the TDD
lesson.

### Your first workshop route

| Lesson | What you'll build | What you'll practise |
| --- | --- | --- |
| [01 Filament math](lessons/01-filament-math/README.md) | Length and weight calculations | Reading tests, small functions, red → green → refactor |
| [02 Nozzle temperature](lessons/02-nozzle-temperature/README.md) | Material and temperature decisions | Boundary values and writing your first tests |
| [03 Spool](lessons/03-spool/README.md) | A spool that tracks remaining filament | Objects, encapsulation and testing changes in state |
| [04 Material](lessons/04-material/README.md) | A closed set of materials and verdicts | Types that rule out invalid choices |
| [05 Bad input](lessons/05-bad-input/README.md) | Parsers and a spool that refuses an oversized job | Errors, strict input and leaving state unchanged on failure |

These are focused exercises building toward Jig, rather than one integrated
application yet. Work in one language first. Stop at any step; return to the
same workspace to keep your code, hints and guide position.

## Setup

### Try an opening mission first

[Try the opening mission](https://cdracars.github.io/measure-twice/), a short,
interactive code review: a green test
suite lets an oversized job start. Predict the result, supply a missing case,
choose a repair, and see what happens to the spool. It needs no account or
language installation when served as a static page. It uses JavaScript and
finite patch choices; the full course below is where you write your own code.

For a local preview, run `python -m http.server 8000 --bind 127.0.0.1` from this repository and
open `http://localhost:8000/try/`. Stop the server with Ctrl+C. The GitHub file
view does not run the mission; use the hosted link above.

### The quick way: nothing to install

Open the course in a GitHub Codespace: VS Code in your browser with PHP 8.4,
Python, Node.js, Rust and Composer set up for you.

> [!NOTE]
> **The first start is slow.** A new codespace installs four languages'
> toolchains before it opens, which takes several minutes. The page may sit on
> "Setting up your codespace" for a while: that's normal, so leave it running.
> Reopen the same codespace next time to keep your work and guide progress.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/cdracars/measure-twice?quickstart=1)

VS Code may first ask **"Do you trust the authors of the files in this
folder?"** If it does, trust this course folder to continue: the guide runs
each lesson's tests, and Restricted Mode keeps terminals switched off.

Once it opens, the **Measure Twice** panel in the sidebar asks which
languages you'll work in. Pick **one language, your strongest**, then click
**Start the guide**. It takes you through each step: what to do, which
tests pass, and buttons for hints and for opening the files. The guide runs in
a terminal behind it, re-running your tests every time you save.

The codespace runs on your own GitHub account, not the course's. Check the
"paid for by" notice before creating it. Personal accounts include a monthly
allowance. Without a payment method, usage stops when that allowance runs out;
with a payment method, review your budgets before starting. See
[GitHub's Codespaces billing guidance](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces).

### Your first steps in the panel

1. Open the lesson README and tests using the panel's file buttons.
2. Read the first checklist. **Six failing tests are expected:** the exercise
   code is deliberately unfinished. They do not mean setup failed.
3. Click **Done with this step** when you've read the tests.
4. On **Weight from a length**, open the file to edit, write your code, and
   save. The guide re-runs the tests. Use **Show a hint** if you're stuck, or
   **Full test output** to see the details.
5. When the step passes, click **Next step** when you're ready. You can stop
   before finishing the lesson.

The panel starts the guide for you. Leave its **Measure Twice guide** terminal
open; don't start a second copy in another terminal. If a required tool is
missing, follow the panel's installation advice and then retry from the panel.
If installation changed PATH, close the old **Measure Twice guide** terminal
before retrying so the guide starts in a fresh shell.

If the panel itself is missing after setup, open a VS Code terminal in the
course folder and run `bash .devcontainer/install-guide-panel.sh`. This
registers the extension through VS Code. If it succeeds but the icon is still
missing, open the Command Palette and run **Developer: Reload Window**.
Installer errors include a code, the failing stage and a retry command; keep
those details if you ask for help. Optional tool/cache warmup warnings do not
prevent panel installation; retry those commands when that lesson needs them.

### Stop and return without losing your work

**Stop** the codespace between sessions. Use the badge above to resume a
matching codespace, or choose your existing one at
[github.com/codespaces](https://github.com/codespaces). If offered a new one,
check that your original still exists before creating another.

**Deleting a codespace deletes its local files.** Before deleting, commit and
push your exercise code to your own branch/fork, and download
`.guide-progress.json` separately if you want to preserve the guide's place,
hints and completion history. That file is ignored by Git: a code commit
alone does not back it up. GitHub can also delete inactive codespaces; keep a
backup before a long break. Stopped codespaces still consume storage allowance.

For a learning branch, run `git switch -c my-work` once before committing.
Publish it to your own fork when GitHub prompts. Exercise tests run in CI on
learner branches and forks; unfinished exercises will still fail intentionally.
Explicit course-authoring refs use tooling and structure checks instead
([ADR 0002](docs/adr/0002-solutions-on-a-branch.md)).

### A container on your own machine

The same setup runs on your own machine with VS Code's Dev Containers
extension and Docker: open the folder, then choose *Reopen in Container*. The
configuration is in `.devcontainer/`.

### On your own machine

For the terminal guide, use macOS, Linux, or **WSL on Windows**, with Git and
a POSIX shell. On Windows, clone and run inside WSL using its Linux tools;
Git Bash with native Windows Python cannot operate the interactive guide.

**Python 3.12+ is always needed for the guide.** For a Python-only start, it
is the only language runtime you need. For another chosen language, install
that runtime as well; you don't need all four to begin.

| Language | Install | Check |
| --- | --- | --- |
| PHP 8.3+ | <https://www.php.net/downloads> or your package manager | `php --version` |
| Python 3.12+ | <https://www.python.org/downloads/> | `python3 --version` |
| Node.js 22.18+ (runs TypeScript directly) | <https://nodejs.org/> | `node --version` |
| Rust (stable) | <https://rustup.rs/> | `cargo --version` |

Then:

```sh
git clone https://github.com/cdracars/measure-twice
cd measure-twice
git switch -c my-work          # keep your answers on your own branch
./scripts/guide start python   # or your strongest language: php, ts, or rust
./scripts/guide doctor         # check the selected language's tools
./scripts/guide                # first read the tests; then write your code
```

Stage 1 TypeScript tests need only Node. `npm ci` installs the TypeScript
type checker (`npm run typecheck`) and Vitest, needed for lesson 10.

Stage 1 uses each chosen language's built-in test tools. From stage 2,
lessons use real test and web frameworks and need PHP 8.4.1+; each lesson
lists what to install. See
[ADR 0003](docs/adr/0003-realistic-tools-from-stage-2.md).

Keep the clone and tools in the same environment: a Windows Node installation
does not install Node inside WSL. Use `./scripts/guide doctor` after selecting
languages to check the tools the guide will actually use.

## Start with the guide

The easiest way in is the guide, a small program that walks you through the
lessons one step at a time.

In a codespace, or the dev container on your own machine, you use it through
the **Measure Twice** panel in VS Code's sidebar. The panel shows your step,
which tests pass and fail, and buttons for hints, for confirming a checklist,
for the full test output, and for opening the lesson's files. The guide itself
runs in the "Measure Twice guide" terminal behind it; leave that terminal open.

Outside the panel, use a supported POSIX terminal:

```sh
./scripts/guide
```

The rest of this section is about that terminal version.

The first time, it asks which languages you'll use (strongest first) and
checks they're installed. In VS Code, the Explorer then shows only those
languages' lesson folders. To change the selection later, quit the running
guide first (`q` then Enter in the **Measure Twice guide** terminal), run
`./scripts/guide start python ts` with your new list, then
restart the guide. The panel has no language-change button yet. Every time you
save a file it re-runs that step's tests and shows what failed: expected,
got, and where. When the step passes, it says so and waits: press `n` when
you're ready for the next step, or `b` to go back and look at an earlier one.

Keep it running in a terminal next to your editor; any editor works. In VS
Code's terminal, including a Codespace, each new step opens the lesson README,
the tests, and the file you edit for you. Elsewhere, the guide prints their paths. To
stop it opening files, run `./scripts/guide --no-open` or set
`GUIDE_NO_OPEN=1`. While it's running, type a letter and press Enter:

| Key | Does |
| --- | --- |
| `h` | Show the next hint. Each step has three, from a nudge to nearly the answer. |
| `e` | Open the file you edit, in `$EDITOR` or VS Code |
| `r` | Open the lesson README, which explains the problem, in `$EDITOR` or VS Code |
| `o` | Show the full test output |
| `d` | Confirm a checklist step, such as a refactor; read the feedback, then use `n` |
| `n` | Go to the next step, once this one is done |
| `b` | Go back a step. Done steps stay done. |
| `q` | Quit. Your progress is saved. |

`./scripts/guide status` shows where you are; `./scripts/guide help` lists
the rest. Some steps make you write the tests yourself, and the guide only
counts them once it has observed a failing run. That observation helps you
practise test-first work; it does not prove how the code was written.

Lessons 01–05 are guided. The panel shows your workshop route and a short
"You practised" note when a step is complete. Recorded completion is your
history: returning to a step also checks whether its tests pass **now**.
Hints are available without penalties. For lessons 06–10, follow the lesson
README as described below.

## Your first 15 minutes without the guide

This walks through lesson 01 by hand, in one language. Pick the one you know
best; the examples use PHP.

1. **Open the project.** Open the `measure-twice` folder in your editor
   (`code .` for VS Code) and keep a terminal open in the same folder.

2. **Read the lesson.** Open `lessons/01-filament-math/README.md`. It explains
   the problem, gives the formula, and lists the file you edit for each
   language.

3. **Red: watch it fail.**

   ```sh
   ./scripts/check 01 php
   ```

   Every test fails with a `TODO: implement …` message. That's the starting
   point: the tests exist, the code doesn't yet.

4. **Green: make it pass.** Open `lessons/01-filament-math/php/filament.php`,
   replace the `throw` line with your code, and run the check again. Read
   which test still fails and what it expected, change the code, and repeat
   until the summary says `passed: 1`. Read the test file as much as you like,
   but don't change the existing tests: they're the spec.

5. **Refactor.** With everything green, make the code clearer: name the
   in-between values, remove repetition. Re-run the check after each change.

6. **Add a test of your own.** The lesson README suggests one. Work out the
   expected value by hand before you run it.

7. **Save your progress.**

   ```sh
   git add -A
   git commit -m "Lesson 01 in PHP"
   ```

8. **Continue or compare.** Continue to lesson 02 in the same language, or
   optionally repeat with `./scripts/check 01 python`, `ts`, or `rust`, filling
   in the comparison table. The first Rust run needs time to compile.

Stuck? Re-read the failing test's message first: it says what was expected
and what came back. After that, ask an AI assistant (see below), or look at
the [`solutions`](https://github.com/cdracars/measure-twice/tree/solutions) branch as a last resort.

If you fork this repository and push your branch, CI runs your tests on
GitHub too.

## Running the tests

```sh
./scripts/check              # every lesson, every language
./scripts/check 01           # one lesson
./scripts/check 01 rust      # one lesson, one language
```

## Solutions

Reference solutions live on the [`solutions`](https://github.com/cdracars/measure-twice/tree/solutions) branch.
Try first. Struggling with a failing test is where the learning happens.

## Using an AI assistant

Go ahead, but make it a tutor, not a ghostwriter. This repo's
[AGENTS.md](AGENTS.md) asks AI coding assistants to give hints before answers
and to explain rather than write your exercise code. If you want the answer,
ask for it explicitly, and then write it again yourself without looking.

## Layout

```text
lessons/NN-name/     one lesson: README.md plus php/ python/ ts/ rust/
scripts/check        test runner
scripts/guide        the guided way through the lessons (lessons/*/guide.toml)
extensions/          the guide panel for VS Code, installed by the dev container
CURRICULUM.md        the stages and what each lesson covers
GLOSSARY.md          workshop and course vocabulary
docs/adr/            decisions about how this course is built, and why
```

## Course authors

Before expanding the mission, use the [learner baseline pilot kit](docs/pilot/README.md):
an independent checkpoint, facilitator protocol and empty results templates.
It adds no analytics and contains no completed participant research.

Course authors: see [Authoring a guided lesson](docs/guide-authoring.md) for
selection rules, progress compatibility and acceptance checks.

## License

[MIT](LICENSE)
