"""The Measure Twice guide: walks you through the lessons one exercise at a time.

Usage: ./scripts/guide [command]

  (no command)   show your current exercise and re-run its tests every time
                 you save. Keys (then Enter): h hint · e edit · r read the
                 lesson README · o full output · d done (checklists) · n next
                 step, once this one is done · b back a step · q quit.
                 A finished step stays on screen until you press n.
                 In VS Code's terminal (and Codespaces) each step opens the
                 lesson README and the file you edit; --no-open, or setting
                 GUIDE_NO_OPEN=1, turns that off. The VS Code guide panel
                 starts it with GUIDE_PANEL=1, which keeps this screen brief.
  start [langs]  choose your languages, strongest first: start php python ts rust
  status         what you've done and what's next
  hint           show the next hint for the current exercise
  done           confirm the current checklist exercise, then use next
  next, back     move to the next exercise (once this one is done) or back one
  check          run the current exercise's tests once
  doctor         check your toolchains are installed and new enough
  verify         (for course authors) check every guided exercise; add
                 --structure to only check that each exercise finds its tests

Done means you finished a step once; the check shows whether it passes now.
If the tests can't run, the guide says why with a code such as runner.compile,
and nothing is recorded.

Exercises live in lessons/*/guide.toml. Your progress is kept in
.guide-progress.json, which git ignores. Works with any editor. In VS Code,
the Explorer only shows the lesson folders of the languages you chose
(.vscode/settings.json, which git also ignores).
"""

from __future__ import annotations

import sys

# Keep this before imports that need a newer Python (notably tomllib).
if sys.version_info < (3, 12):  # noqa: UP036 - diagnose old Python before newer imports
    import json
    from pathlib import Path

    message = (
        "The guide needs Python 3.12 or newer. Use the dev container/Codespaces,"
        " or install Python 3.12+ in macOS, Linux or WSL."
    )
    print("[runtime.python / bootstrap] " + message, file=sys.stderr)
    try:
        target = Path(__file__).resolve().parent.parent / ".guide-state.json"
        # Bootstrap cannot safely decide whether an existing state belongs to
        # a running guide. Keep it intact; the terminal still reports this error.
        if target.exists():
            sys.exit(1)
        temporary = target.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                {
                    "version": 1,
                    "status": "problems",
                    "problems": [message],
                    "error": {"code": "runtime.python", "stage": "bootstrap"},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    except OSError:
        pass
    sys.exit(1)

import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRESS_FILE = ROOT / ".guide-progress.json"
STATE_FILE = ROOT / ".guide-state.json"  # what the VS Code guide panel shows
VSCODE_SETTINGS = ROOT / ".vscode" / "settings.json"

LANGUAGES = ("php", "python", "ts", "rust")
LANGUAGE_NAMES = {"php": "PHP", "python": "Python", "ts": "TypeScript", "rust": "Rust"}
LANGUAGE_ALIASES = {
    "php": "php",
    "python": "python",
    "py": "python",
    "ts": "ts",
    "typescript": "ts",
    "rust": "rust",
    "rs": "rust",
}
KINDS = ("check", "tests-first", "confirm", "read")
TEST_TIMEOUT = 300  # seconds


# Test results, parsed from each language's test runner output.


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a test case, despite the name

    name: str
    passed: bool
    message: str = field(default="", compare=False)
    location: str = field(default="", compare=False)


def parse_php(output: str) -> list[TestResult]:
    """Lines like '  ok    name' and '  FAIL  name', with the message indented below."""
    results = []
    lines = output.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^  (ok|FAIL) +(.+)$", line)
        if not match:
            continue
        message = ""
        if (
            match[1] == "FAIL"
            and index + 1 < len(lines)
            and lines[index + 1].startswith("        ")
        ):
            message = lines[index + 1].strip()
        results.append(TestResult(match[2].strip(), match[1] == "ok", message))
    return results


RUST_TEST_LINE = re.compile(r"^test (.+?)(?: - should panic)? \.\.\. (\w+)", re.MULTILINE)


def parse_rust(output: str) -> list[TestResult]:
    """cargo test: 'test name ... ok' lines, then a '---- name stdout ----' block per failure."""
    details: dict[str, tuple[str, str]] = {}
    blocks = re.finditer(
        r"^---- (.+?) stdout ----\n(.*?)(?=^---- |^failures:\s*$|\Z)",
        output,
        re.MULTILINE | re.DOTALL,
    )
    for block in blocks:
        panic = re.search(r"panicked at (.+?):(\d+):\d+:\n(.*)", block[2], re.DOTALL)
        if not panic:
            continue
        message_lines = []
        for line in panic[3].splitlines():
            if not line.strip() or line.startswith(("note:", "stack backtrace:")):
                break
            message_lines.append(line.strip())
        details[block[1]] = (" ".join(message_lines), f"{panic[1]}:{panic[2]}")
    return [
        TestResult(m[1], m[2] == "ok", *details.get(m[1], ("", "")))
        for m in RUST_TEST_LINE.finditer(output)
        if m[2] != "ignored"  # a skipped test says nothing either way
    ]


def normalize(name: str) -> str:
    """Lowercase, with _ and - as spaces, and Python's test_ prefix dropped."""
    text = re.sub(r"[_\-\s]+", " ", name.lower()).strip()
    return text.removeprefix("test ")


def readable(name: str) -> str:
    """A test name as a sentence: underscores become spaces, test_ goes."""
    text = re.sub(r"_+", " ", name).strip()
    return text.removeprefix("test ")


def matches(name: str, phrase: str) -> bool:
    return normalize(phrase) in normalize(name)


# Exercises, from lessons/*/guide.toml.

Hint = str | dict[str, str]


def hint_text(hint: Hint, language: str) -> str:
    """A hint may be one text for every language, or a table by language with a default."""
    if isinstance(hint, str):
        return hint.strip()
    return (hint.get(language) or hint.get("default", "")).strip()


@dataclass(frozen=True)
class Exercise:
    lesson: str
    number: int
    title: str
    task: str
    kind: str  # "check", "tests-first", "confirm", or "read" (a checklist before any code)
    tests: tuple[str, ...] | str  # phrases matched against test names, or "all"
    exclude: tuple[str, ...]
    min_tests: int
    hints: tuple[Hint, ...]
    checklist: tuple[str, ...]
    lesson_title: str = ""
    lesson_intro: str = ""  # what the lesson teaches and why, shown as it starts
    learned: str = ""
    files: dict[str, dict[str, str]] = field(default_factory=dict, compare=False)
    purpose: str = ""  # one line on why the lesson matters
    learner_tests: bool = False  # required test-name groups may be learner-authored

    @property
    def key(self) -> str:
        return f"{self.lesson[:2]}.{self.number}"


def phrases(value: object) -> bool:
    """A list of test-name phrases, each with something to match."""
    return isinstance(value, list) and all(isinstance(v, str) and normalize(v) for v in value)


def schema_problem(item: dict) -> str | None:
    """Why a step in guide.toml can't be used, if it can't."""
    kind = item.get("kind", "check")
    tests = item.get("tests", "all")
    min_tests = item.get("min_tests", 1)
    learner_tests = item.get("learner_tests", False)
    if kind not in KINDS:
        return f"unknown kind {kind!r}"
    if tests != "all" and not (phrases(tests) and tests):
        return 'tests must be "all" or a list of phrases, none empty'
    if not phrases(item.get("exclude", [])):
        return "exclude must be a list of phrases, none empty"
    if type(min_tests) is not int or min_tests < 1:
        return "min_tests must be a whole number, 1 or more"
    if type(learner_tests) is not bool:
        return "learner_tests must be true or false"
    if learner_tests and (kind != "tests-first" or tests == "all"):
        return 'learner_tests needs kind = "tests-first" and a list of test phrases'
    return None


def load_exercises(root: Path) -> list[Exercise]:
    exercises = []
    for path in sorted((root / "lessons").glob("*/guide.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        lesson = path.parent.name
        purpose = data.get("purpose", "")
        if not isinstance(purpose, str):
            raise TypeError(f"{lesson}/guide.toml: purpose must be text")
        for number, item in enumerate(data["exercise"], start=1):
            problem = schema_problem(item)
            if problem:
                raise ValueError(f"{lesson}/guide.toml, exercise {number}: {problem}")
            tests = item.get("tests", "all")
            exercises.append(
                Exercise(
                    lesson=lesson,
                    number=number,
                    title=item["title"],
                    task=item["task"].strip(),
                    kind=item.get("kind", "check"),
                    tests=tests if tests == "all" else tuple(tests),
                    exclude=tuple(item.get("exclude", ())),
                    min_tests=item.get("min_tests", 1),
                    hints=tuple(item.get("hints", ())),
                    checklist=tuple(item.get("checklist", ())),
                    lesson_title=data.get("title", lesson),
                    lesson_intro=data.get("intro", "").strip(),
                    learned=item.get("learned", ""),
                    files=data.get("files", {}),
                    purpose=purpose.strip(),
                    learner_tests=item.get("learner_tests", False),
                )
            )
    return exercises


def lesson_count(root: Path) -> int:
    return len([p for p in (root / "lessons").glob("*") if p.is_dir()])


@dataclass(frozen=True)
class Evaluation:
    selected: list[TestResult]
    passed: bool
    enough: bool


def evaluate(exercise: Exercise, results: list[TestResult]) -> Evaluation:
    def wanted(result: TestResult) -> bool:
        if any(matches(result.name, phrase) for phrase in exercise.exclude):
            return False
        if exercise.tests == "all":
            return True
        return any(matches(result.name, phrase) for phrase in exercise.tests)

    def order(result: TestResult) -> tuple[int, str]:
        """The step's phrase order, then by name, so the list stays put between runs."""
        phrases = () if exercise.tests == "all" else exercise.tests
        first = next(
            (i for i, phrase in enumerate(phrases) if matches(result.name, phrase)), len(phrases)
        )
        return first, normalize(result.name)

    selected = sorted((r for r in results if wanted(r)), key=order)
    passed = bool(selected) and all(r.passed for r in selected)
    return Evaluation(selected, passed, enough=len(selected) >= exercise.min_tests)


def counts_as_red(evaluation: Evaluation) -> bool:
    """Enough tests, and at least one failing: what writing tests first looks like."""
    return evaluation.enough and not evaluation.passed


def is_complete(exercise: Exercise, evaluation: Evaluation, seen_red: bool) -> bool:
    if exercise.kind in ("confirm", "read"):
        return False  # the learner confirms it with `done`
    if not (evaluation.passed and evaluation.enough):
        return False
    return seen_red or exercise.kind != "tests-first"


# Progress through the course.


class ProgressLoadError(ValueError):
    """Saved progress could not be read safely; leave it for the learner to recover."""


@dataclass
class Progress:
    languages: list[str] = field(default_factory=list)
    done: set[str] = field(default_factory=set)
    hints: dict[str, int] = field(default_factory=dict)
    seen_red: set[str] = field(default_factory=set)
    at: str | None = None  # the step the learner moved to with next or back

    @classmethod
    def load(cls, path: Path) -> Progress:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()
        except (OSError, UnicodeError, ValueError) as error:
            raise ProgressLoadError(str(error)) from error
        if not isinstance(data, dict):
            raise ProgressLoadError("Expected a JSON object.")
        for name in ("languages", "done", "seen_red"):
            values = data.get(name, [])
            if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
                raise ProgressLoadError(f"{name} must be a list of strings.")
        if any(language not in LANGUAGES for language in data.get("languages", [])):
            raise ProgressLoadError("languages contains an unknown language.")
        hints = data.get("hints", {})
        if not isinstance(hints, dict) or any(
            type(count) is not int or count < 0 for count in hints.values()
        ):
            raise ProgressLoadError("hints must map step names to non-negative integers.")
        if data.get("at") is not None and not isinstance(data["at"], str):
            raise ProgressLoadError("at must be a step name or null.")
        return cls(
            languages=data.get("languages", []),
            done=set(data.get("done", [])),
            hints=data.get("hints", {}),
            seen_red=set(data.get("seen_red", [])),
            at=data.get("at"),
        )

    def save(self, path: Path) -> None:
        data = {
            "languages": self.languages,
            "done": sorted(self.done),
            "hints": self.hints,
            "seen_red": sorted(self.seen_red),
            "at": self.at,
        }
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False
            ) as output:
                temporary = Path(output.name)
                output.write(json.dumps(data, indent=2) + "\n")
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


Step = tuple[Exercise, str]


def step_key(exercise: Exercise, language: str) -> str:
    return f"{exercise.key}:{language}"


def steps(exercises: list[Exercise], languages: list[str]) -> list[Step]:
    """Each lesson in every language before the next lesson, as the README suggests."""
    lessons = sorted({e.lesson for e in exercises})
    return [
        (e, lang)
        for lesson in lessons
        for lang in languages
        for e in exercises
        if e.lesson == lesson
    ]


def current_step(exercises: list[Exercise], progress: Progress) -> Step | None:
    """The step the learner moved to, else the first one not done yet."""
    all_steps = steps(exercises, progress.languages)
    for step in all_steps:
        if step_key(*step) == progress.at:
            return step
    return next((s for s in all_steps if step_key(*s) not in progress.done), None)


def all_steps_done(exercises: list[Exercise], progress: Progress) -> bool:
    return all(step_key(*s) in progress.done for s in steps(exercises, progress.languages))


def neighbour(exercises: list[Exercise], progress: Progress, step: Step, by: int) -> Step | None:
    """The step `by` places after this one (before, if negative), in course order."""
    all_steps = steps(exercises, progress.languages)
    keys = [step_key(*s) for s in all_steps]
    if step_key(*step) not in keys:
        return None
    index = keys.index(step_key(*step)) + by
    return all_steps[index] if 0 <= index < len(keys) else None


def move(exercises: list[Exercise], progress: Progress, by: int) -> str | None:
    """Move to the next step (by=1) or back one (by=-1). Returns why not, if it can't.

    Learners move on themselves: the guide stops on a finished step, so they can
    read what passed before going on. Going back never undoes a step.
    """
    step = current_step(exercises, progress)
    if step is None:  # everything is done
        all_steps = steps(exercises, progress.languages)
        if by > 0 or not all_steps:
            return "Every guided step is done."
        progress.at = step_key(*all_steps[-1])
        progress.save(PROGRESS_FILE)
        return None
    if by > 0 and step_key(*step) not in progress.done:
        return "Finish this step first. Its tests, or d for a checklist, decide when it's done."
    target = neighbour(exercises, progress, step, by)
    if target is None and by < 0:
        return "This is the first step."
    # Past the last step, fall back to the first one not done (or all done).
    progress.at = step_key(*target) if target else None
    progress.save(PROGRESS_FILE)
    return None


def parse_languages(text: str) -> list[str]:
    languages = []
    for word in re.split(r"[\s,]+", text.strip().lower()):
        if not word:
            continue
        if word not in LANGUAGE_ALIASES:
            raise ValueError(f"unknown language: {word} (use php, python, ts, rust)")
        languages.append(LANGUAGE_ALIASES[word])
    return list(dict.fromkeys(languages))


# Toolchains.

TOOLS = {
    "php": ("PHP", (8, 3), "https://www.php.net/downloads"),
    "python": ("Python", (3, 12), "https://www.python.org/downloads/"),
    "ts": ("Node.js", (22, 18), "https://nodejs.org/"),
    "rust": ("Rust", (1, 85), "https://rustup.rs/"),
}


def version_command(language: str) -> list[str]:
    return {
        "php": [os.environ.get("PHP", "php"), "--version"],
        "python": [sys.executable, "--version"],
        "ts": ["node", "--version"],
        "rust": ["cargo", "--version"],
    }[language]


def version_in(text: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(part) for part in match.groups()) if match else None


def tool_problem(language: str, version_output: str | None) -> str | None:
    """What's wrong with a language's toolchain, given its --version output (None: missing)."""
    name, minimum, link = TOOLS[language]
    wanted = ".".join(str(n) for n in minimum)
    if version_output is None:
        return f"{name} isn't installed. You need {wanted} or newer: {link}"
    version = version_in(version_output)
    if version is None or version[: len(minimum)] < minimum:
        found = ".".join(str(n) for n in version) if version else "an unknown version"
        return f"{name} {found} is too old. You need {wanted} or newer: {link}"
    return None


def doctor(languages: list[str]) -> list[str]:
    problems = []
    for language in languages:
        try:
            done = subprocess.run(
                version_command(language), capture_output=True, text=True, check=False
            )
            output: str | None = done.stdout + done.stderr
        except FileNotFoundError:
            output = None
        problem = tool_problem(language, output)
        if problem:
            problems.append(problem)
    return problems


# Running the tests.


@dataclass(frozen=True)
class RunnerError:
    """The tests couldn't run to the end, so their results say nothing about the code."""

    code: str  # runner.missing, .timeout, .compile, .discovery or .incomplete
    message: str
    stage: str = "tests"

    @property
    def label(self) -> str:
        return f"[{self.code} / {self.stage}]"


@dataclass(frozen=True)
class RunReport:
    """One run of one lesson's tests. The results count only when there's no error."""

    results: list[TestResult]
    output: str  # everything the runner printed
    exit_code: int | None = None
    error: RunnerError | None = None


RUNNER_MESSAGES = {
    "runner.missing": (
        "The test runner couldn't start. Run ./scripts/guide doctor to check your setup."
    ),
    "runner.timeout": "The tests took too long and were stopped. Look for a loop that never ends.",
    "runner.compile": "The code or its tests don't compile, so the tests didn't run.",
    "runner.discovery": "The tests couldn't be loaded. Check imports, names and file locations.",
    "runner.incomplete": "The test run stopped before it finished, so its results don't count.",
}


def runner_error(code: str) -> RunnerError:
    stages = {
        "runner.missing": "spawn",
        "runner.timeout": "execute",
        "runner.compile": "compile",
        "runner.discovery": "discover",
        "runner.incomplete": "report",
    }
    return RunnerError(code, RUNNER_MESSAGES[code], stages[code])


# unittest's text output drops a test whose subtests fail, so Python reports as JSON.
PYTHON_RUNNER = r"""
import json, sys, traceback, unittest

records, setup_errors = {}, []


class Result(unittest.TextTestResult):
    def keep(self, test, status, err=None):
        test = getattr(test, "test_case", test)  # a subtest counts as its test
        if not isinstance(test, unittest.TestCase):  # setUpClass, setUpModule and friends
            if status == "failed":
                setup_errors.append(str(test))
            return
        previous = records.get(id(test))
        if previous and previous["status"] == "failed":
            return
        message = location = ""
        if err:
            message = traceback.format_exception_only(err[0], err[1])[-1].strip().split("\n")[0]
            for frame in traceback.extract_tb(err[2]):
                if frame.filename.replace("\\", "/").rsplit("/", 1)[-1].startswith("test"):
                    location = f"{frame.filename}:{frame.lineno}"
        records[id(test)] = {
            "name": test._testMethodName, "status": status,
            "message": message, "location": location,
        }

    def addSuccess(self, test):
        super().addSuccess(test)
        self.keep(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.keep(test, "failed", err)

    def addError(self, test, err):
        super().addError(test, err)
        self.keep(test, "failed", err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.keep(test, "failed", err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if not hasattr(test, "test_case"):
            self.keep(test, "skipped")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.keep(test, "skipped")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.keep(test, "failed")


loader = unittest.TestLoader()
suite = loader.discover(".")
load_errors = [str(error) for error in loader.errors]
outcome = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
with open(sys.argv[1], "w", encoding="utf-8") as report:
    json.dump({"tests": list(records.values()), "load_errors": load_errors,
               "setup_errors": setup_errors}, report)
sys.exit(0 if outcome.wasSuccessful() else 1)
"""

# Node's JUnit report shows an empty describe() as a passing test, so use our own.
TS_REPORTER = r"""
export default async function* guideReporter(source) {
  for await (const event of source) {
    if (event.type !== "test:pass" && event.type !== "test:fail") continue;
    const data = event.data;
    const error = data.details?.error;
    const cause = error?.cause;
    yield JSON.stringify({
      name: data.name,
      passed: event.type === "test:pass",
      suite: data.details?.type === "suite",
      skipped: data.skip !== undefined || data.todo !== undefined,
      failureType: error?.failureType ?? "",
      message: String(cause?.message ?? error?.message ?? ""),
      stack: String(cause?.stack ?? ""),
    }) + "\n";
  }
  yield JSON.stringify({ done: true }) + "\n";
}
"""


def python_report(text: str, exit_code: int) -> tuple[list[TestResult], str | None]:
    """The Python runner's JSON: (results, error code)."""
    try:
        report = json.loads(text)
    except ValueError:
        return [], "runner.incomplete"
    if not isinstance(report, dict) or any(
        not isinstance(report.get(key), list) for key in ("tests", "load_errors", "setup_errors")
    ):
        return [], "runner.incomplete"
    if any(not isinstance(error, str) for error in report["load_errors"] + report["setup_errors"]):
        return [], "runner.incomplete"
    for item in report["tests"]:
        if (
            not isinstance(item, dict)
            or any(
                not isinstance(item.get(key), str)
                for key in ("name", "status", "message", "location")
            )
            or item["status"] not in ("passed", "failed", "skipped")
        ):
            return [], "runner.incomplete"
    if report["load_errors"]:
        broken = any(
            word in error
            for error in report["load_errors"]
            for word in ("SyntaxError", "IndentationError", "TabError")
        )
        return [], "runner.compile" if broken else "runner.discovery"
    results = [
        TestResult(t["name"], t["status"] == "passed", t["message"], t["location"])
        for t in report["tests"]
        if t["status"] != "skipped"
    ]
    if report["setup_errors"]:
        return results, "runner.incomplete"
    return results, consistency_error(results, exit_code)


def ts_report(
    text: str, output: str, exit_code: int, test_files: list[str]
) -> tuple[list[TestResult], str | None]:
    """The Node reporter's JSON lines: (results, error code)."""
    try:
        entries = [json.loads(line) for line in text.splitlines() if line.strip()]
    except ValueError:
        return [], "runner.incomplete"
    if not entries or not isinstance(entries[-1], dict) or entries[-1].get("done") is not True:
        return [], "runner.incomplete"
    for item in entries[:-1]:
        if (
            not isinstance(item, dict)
            or any(
                not isinstance(item.get(key), str)
                for key in ("name", "failureType", "message", "stack")
            )
            or any(type(item.get(key)) is not bool for key in ("passed", "suite", "skipped"))
        ):
            return [], "runner.incomplete"
    files = {Path(f).name for f in test_files}
    results: list[TestResult] = []
    error = None
    for entry in entries[:-1]:
        if re.split(r"[\\/]", entry["name"])[-1] in files:  # Node's entry for a whole file
            if entry["passed"]:
                continue
            missing = "does not provide an export" in output or "ERR_MODULE_NOT_FOUND" in output
            broken = "SyntaxError" in output and not missing
            return results, "runner.compile" if broken else "runner.discovery"
        kind = entry["failureType"]
        if kind == "testTimeoutFailure":
            error = "runner.timeout"
        elif kind in ("hookFailed", "cancelledByParent", "testAborted"):
            error = "runner.incomplete"
        if entry["suite"]:
            if not entry["passed"] and kind != "subtestsFailed":
                error = error or "runner.incomplete"
            continue
        if entry["skipped"]:
            continue
        places = re.findall(r"file://(\S+?\.test\.ts):(\d+):\d+", entry["stack"])
        location = f"{places[-1][0]}:{places[-1][1]}" if places else ""
        message = "" if entry["passed"] else entry["message"]
        results.append(TestResult(entry["name"], entry["passed"], message, location))
    return results, error or consistency_error(results, exit_code)


def consistency_error(results: list[TestResult], exit_code: int) -> str | None:
    """A finished run has tests, and exits 0 exactly when none of them failed."""
    if not results:
        return "runner.discovery"
    if (exit_code == 0) != all(r.passed for r in results):
        return "runner.incomplete"
    return None


PHP_COMPLETE = "@@guide-tests-complete@@"


def php_report(output: str, exit_code: int) -> tuple[list[TestResult], str | None]:
    """The lessons' tiny runner: it runs to the end, or says 'N failed' and exits 1."""
    results = parse_php(output)
    failed = sum(1 for r in results if not r.passed)
    summary = re.findall(r"^(\d+) failed$", output, re.MULTILINE)
    finished_green = exit_code == 0 and PHP_COMPLETE in output and failed == 0
    finished_red = exit_code == 1 and failed > 0 and summary[-1:] == [str(failed)]
    if finished_green or finished_red:
        return results, None if results else "runner.discovery"
    broken = "Parse error" in output or "Fatal error" in output
    return results, "runner.compile" if broken else "runner.incomplete"


def rust_report(output: str, exit_code: int) -> tuple[list[TestResult], str | None]:
    """cargo test: every test binary announces its tests and then its result."""
    results = parse_rust(output)
    if "could not compile" in output:
        return results, "runner.compile"
    announced = [int(n) for n in re.findall(r"^running (\d+) tests?$", output, re.MULTILINE)]
    summaries = len(re.findall(r"^test result: ", output, re.MULTILINE))
    if not announced:
        return results, "runner.discovery"
    if summaries != len(announced) or len(RUST_TEST_LINE.findall(output)) != sum(announced):
        return results, "runner.incomplete"
    return results, consistency_error(results, exit_code)


def kill_tree(process: subprocess.Popen) -> None:
    """Stop the runner and anything it started, such as a test binary stuck in a loop."""
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False
        )
    process.kill()


def run_command(command: list[str], cwd: Path) -> tuple[int | None, str, str | None]:
    """Run a test command: (exit code, everything it printed, error code)."""
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "RUST_BACKTRACE": "0",
        "CARGO_TERM_COLOR": "never",
    }
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=os.name == "posix",
        )
    except OSError as error:
        return None, f"Couldn't run {command[0]}: {error}\n", "runner.missing"
    try:
        stdout, stderr = process.communicate(timeout=TEST_TIMEOUT)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        try:
            stdout, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""
        return process.returncode, stdout + stderr, "runner.timeout"
    except BaseException:  # Ctrl-C: don't leave the tests running
        kill_tree(process)
        raise
    return process.returncode, stdout + stderr, None


def run_tests(lesson: str, language: str) -> RunReport:
    """Run one lesson's tests in one language."""
    lesson_dir = ROOT / "lessons" / lesson

    def report(
        results: list[TestResult], output: str, exit_code: int | None, code: str | None
    ) -> RunReport:
        return RunReport(results, output, exit_code, runner_error(code) if code else None)

    with tempfile.TemporaryDirectory() as temp:
        report_file = Path(temp) / "report"
        test_files: list[str] = []
        cwd = ROOT
        if language == "php":
            tests = lesson_dir / "php" / "test.php"
            wrapper = f'require $argv[1]; echo "\\n{PHP_COMPLETE}\\n";'
            command = [os.environ.get("PHP", "php"), "-r", wrapper, "--", str(tests)]
        elif language == "python":
            tests = cwd = lesson_dir / "python"
            command = [sys.executable, "-c", PYTHON_RUNNER, str(report_file)]
        elif language == "rust":
            tests = lesson_dir / "rust" / "Cargo.toml"
            command = ["cargo", "test", "--no-fail-fast", "--manifest-path", str(tests)]
        else:
            tests = lesson_dir / "ts"
            test_files = sorted(str(p) for p in tests.glob("*.test.ts"))
            reporter = Path(temp) / "reporter.mjs"
            reporter.write_text(TS_REPORTER, encoding="utf-8")
            command = [
                "node",
                "--test",
                "--test-reporter=spec",
                "--test-reporter-destination=stdout",
                f"--test-reporter={reporter.as_uri()}",
                f"--test-reporter-destination={report_file}",
                *test_files,
            ]
        # With no test file named, Node would go looking for every test in the course.
        if not tests.exists() or (language == "ts" and not test_files):
            return report([], f"No tests found at {tests}\n", None, "runner.discovery")
        exit_code, output, code = run_command(command, cwd)
        if code or exit_code is None:
            return report([], output, exit_code, code or "runner.incomplete")
        data = report_file.read_text(encoding="utf-8") if report_file.exists() else ""
    if language == "php":
        results, code = php_report(output, exit_code)
        output = output.replace(f"\n{PHP_COMPLETE}\n", "")
    elif language == "python":
        results, code = python_report(data, exit_code)
    elif language == "rust":
        results, code = rust_report(output, exit_code)
    else:
        results, code = ts_report(data, output, exit_code, test_files)
    return report(results, output, exit_code, code)


# Showing things on screen.

COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def bold(text: str) -> str:
    return paint(text, "1")


def green(text: str) -> str:
    return paint(text, "32")


def red(text: str) -> str:
    return paint(text, "31")


def dim(text: str) -> str:
    return paint(text, "2")


def cyan(text: str) -> str:
    return paint(text, "36")


def clear_screen() -> None:
    if sys.stdout.isatty():
        print("\033[2J\033[H", end="")


def relative(path_and_line: str) -> str:
    """A path inside the repository, shown from the repository root (clickable in most terminals)."""
    prefix = str(ROOT) + os.sep
    return path_and_line.removeprefix(prefix).replace(os.sep, "/")


def progress_bar(done: int, total: int, width: int = 20) -> str:
    fraction = done / total if total else 0
    filled = round(fraction * width)
    return "█" * filled + "░" * (width - filled) + f" {round(fraction * 100):3d}%"


def tail(text: str, lines: int = 60) -> str:
    kept = text.rstrip().splitlines()
    if len(kept) <= lines:
        return "\n".join(kept)
    return "\n".join([dim(f"... ({len(kept) - lines} earlier lines hidden)"), *kept[-lines:]])


def describe_result(result: TestResult) -> str:
    """One line for a passing test; a failing one adds its message and location."""
    if result.passed:
        return f"  {green('✓')} {readable(result.name)}"
    lines = [f"  {red('✗')} {readable(result.name)}"]
    if result.message:
        lines.append(f"      {result.message}")
    if result.location:
        lines.append(dim(f"      at {relative(result.location)}"))
    return "\n".join(lines)


def coverage(exercises: list[Exercise]) -> str:
    """How much of the course the guide covers."""
    guided = len({e.lesson for e in exercises})
    total = max(lesson_count(ROOT), guided)
    return f"{guided} of the course's {total} lessons are guided"


def header(exercise: Exercise, language: str, progress: Progress, exercises: list[Exercise]) -> str:
    all_steps = steps(exercises, progress.languages)
    done = sum(1 for s in all_steps if step_key(*s) in progress.done)
    in_lesson = [e for e in exercises if e.lesson == exercise.lesson]
    lesson_number = int(exercise.lesson[:2])
    return "\n".join(
        [
            bold(f"Lesson {lesson_number} · {exercise.lesson_title} · {LANGUAGE_NAMES[language]}"),
            dim(f"Guided steps {progress_bar(done, len(all_steps))} · {coverage(exercises)}"),
            "",
            bold(f"Step {exercise.number} of {len(in_lesson)}: {exercise.title}"),
        ]
    )


def next_action(
    exercise: Exercise,
    language: str,
    panel: bool = False,
    done: bool = False,
    status: str | None = None,
) -> str:
    """What to do right now, in one line: which file to change, and that saving re-runs."""
    if done:
        move_on = 'click "Next step"' if panel else "press n, then Enter,"
        if status == "needs-tests":
            return (
                "Next: your earlier completion is kept. The current guide requests more tests."
                f" Add them and save, or {move_on} to move on."
            )
        if status in ("failing", "unavailable"):
            return (
                "Next: this step stays recorded as done, but its check isn't passing now."
                f" Fix it and save, or {move_on} to move on."
            )
        return f"Next: {move_on} when you're ready to move on."
    files = exercise.files.get(language, {})

    def path(kind: str, otherwise: str) -> str:
        return f"lessons/{exercise.lesson}/{files[kind]}" if files.get(kind) else otherwise

    edit, tests = path("edit", "the stub"), path("tests", "the tests file")
    confirm_action = (
        ' Click "Done with this step" when it\'s done.' if panel else " Press d when it's done."
    )
    if exercise.kind == "read":
        return f"Next: open {tests} and work through the checklist. No code yet.{confirm_action}"
    if exercise.kind == "confirm":
        return "Next: work through the checklist, saving as you go." + confirm_action
    if exercise.kind == "tests-first":
        return (
            f"Next: write the tests in {tests} first and save. Watch them fail,"
            f" then make them pass in {edit}."
        )
    if exercise.min_tests > 1:
        return f"Next: add your test to {tests}, then save. The tests re-run here."
    return (
        f"Next: read the tests in {tests}, then write the code in {edit} and save."
        " The tests re-run here."
    )


def lesson_started(exercise: Exercise, progress: Progress) -> bool:
    """Any step of this lesson done, in any language."""
    return any(key.startswith(f"{exercise.lesson[:2]}.") for key in progress.done)


HOW_THIS_WORKS = (
    "How this works: the ✗ lines below are tests failing on purpose, because the code"
    " isn't written yet. That's red.\n"
    "Read the lesson README and the tests, write the code, and save. When every test"
    " passes (green), the step is done and you can move on.\n"
    "Stuck? Type h and press Enter for a hint."
)
PANEL_HOW_THIS_WORKS = HOW_THIS_WORKS.replace(
    "Type h and press Enter for a hint.", 'Click "Show a hint" for a hint.'
)


FILES_OPEN = "The README, the tests and the file you edit are open in tabs in your editor."


def describe(
    exercise: Exercise,
    language: str,
    progress: Progress,
    exercises: list[Exercise],
    files_open: bool = False,
    run: Run | None = None,
) -> str:
    lines = [header(exercise, language, progress, exercises), ""]
    if exercise.lesson_intro and not lesson_started(exercise, progress):
        lines.extend([exercise.lesson_intro, ""])
    lines.extend([exercise.task, ""])
    files = exercise.files.get(language, {})
    if files:
        lines.append(f"Read   lessons/{exercise.lesson}/README.md")
        lines.append(f"Tests  lessons/{exercise.lesson}/{files.get('tests', '')}")
        lines.append(f"Edit   lessons/{exercise.lesson}/{files.get('edit', '')}")
        lines.append("")
    done = step_key(exercise, language) in progress.done
    status = check_status(exercise, run) if run else None
    lines.append(bold(next_action(exercise, language, done=done, status=status)))
    if files_open:
        lines.append(dim(FILES_OPEN))
    lines.append("")
    if not progress.done:
        lines.extend([dim(HOW_THIS_WORKS), ""])
    if exercise.checklist:
        lines.append("Checklist:")
        lines.extend(f"  [ ] {item}" for item in exercise.checklist)
        lines.append("")
    shown = progress.hints.get(step_key(exercise, language), 0)
    for number, hint in enumerate(exercise.hints[:shown], start=1):
        lines.append(cyan(f"Hint {number}: {hint_text(hint, language)}"))
    if shown:
        lines.append("")
    return "\n".join(lines)


def step_notice(
    exercise: Exercise,
    evaluation: Evaluation,
    seen_red: bool,
    panel: bool = False,
    done: bool = False,
) -> tuple[str, str]:
    """What the test results mean for this step, and how it reads: bad, good or quiet."""
    passing = evaluation.passed and evaluation.enough
    if done and exercise.kind != "read" and evaluation.enough and not passing:
        return "bad", (
            "You finished this step before, so it stays done, but its tests aren't passing now."
        )
    if not evaluation.selected:
        if exercise.kind == "tests-first":
            return "quiet", (
                f"No tests for this step yet: write at least {exercise.min_tests}, then save."
            )
        action = 'click "Full test output"' if panel else "press o"
        return "bad", f"No tests for this step ran: {action} to see why."
    if not evaluation.enough:
        history = "Your earlier completion is kept. " if done else ""
        return "quiet", (
            history + f"Found {len(evaluation.selected)} test(s) for this step;"
            f" write at least {exercise.min_tests}."
        )
    if exercise.kind == "tests-first" and evaluation.passed and not seen_red:
        return "bad", (
            "These pass, but I haven't observed a failing run for this group."
            " Check each new test reaches the intended behavior; inspect its failure"
            " before implementing it. A failing run alone doesn't establish that."
        )
    if exercise.kind == "confirm" and evaluation.passed and not done:
        action = 'click "Done with this step"' if panel else "press d"
        return "good", f"Tests pass. Work through the checklist, then {action}."
    if exercise.kind == "read" and not evaluation.passed:
        return "quiet", "These fail because there's no code yet. That's expected for now."
    return "quiet", ""


def report(exercise: Exercise, evaluation: Evaluation, seen_red: bool, done: bool = False) -> str:
    tone, notice = step_notice(exercise, evaluation, seen_red, done=done)
    colour = {"bad": red, "good": green, "quiet": dim}[tone]
    if not evaluation.selected:
        return colour(notice)
    passing = sum(1 for r in evaluation.selected if r.passed)
    count = f"  {passing} of {len(evaluation.selected)} passing"
    lines = [green(count) if evaluation.passed else bold(count)]
    lines.extend(describe_result(r) for r in evaluation.selected)
    if notice:
        lines.append(colour(f"  {notice}"))
    return "\n".join(lines)


def error_report(error: RunnerError) -> str:
    return red(f"{error.label} {error.message}") + "\nNothing was recorded. Press o for the output."


def finished(exercise: Exercise, next_step: Step | None, status: str | None = None) -> str:
    if status == "needs-tests":
        lines = [bold(f"Recorded as done earlier: {exercise.title} (more tests requested)")]
    elif status in ("failing", "unavailable"):
        lines = [bold(f"Recorded as done earlier: {exercise.title} (not passing right now)")]
    else:
        lines = [green(bold(f"✓ Done: {exercise.title}"))]
    if exercise.learned:
        lines.append(f"  You practised: {exercise.learned}")
    if next_step:
        upcoming, language = next_step
        where = f"{upcoming.lesson_title or upcoming.lesson}, {LANGUAGE_NAMES[language]}"
        lines.append(dim(f"  Next up: {upcoming.title} ({where})"))
    return "\n".join(lines)


def all_done_message(exercises: list[Exercise]) -> str:
    return (
        green(bold("You've finished every guided step."))
        + f"\n{coverage(exercises)}. This records what you did, not mastery."
        "\nCarry on with the later lessons' READMEs and ./scripts/check."
        "\nTo revisit a step: ./scripts/guide back"
    )


# Commands.


@dataclass
class Run:
    complete: bool
    text: str
    output: str
    evaluation: Evaluation | None = None
    seen_red: bool = False
    error: RunnerError | None = None


def check_status(exercise: Exercise, run: Run | None) -> str:
    """How the step's tests stand now, whatever was finished before."""
    if run is not None and run.error:
        return "unavailable"
    if run is None or run.evaluation is None:
        return "testing"
    if run.evaluation.passed and run.evaluation.enough:
        return "passing"
    if exercise.kind == "read":
        return "reading"  # its failures are meant to be there
    if not run.evaluation.enough:
        return "needs-tests"
    return "failing"


def check_step(exercise: Exercise, language: str, progress: Progress) -> Run:
    """Run the tests for a step, record what happened, and say what it means."""
    tests = run_tests(exercise.lesson, language)
    key = step_key(exercise, language)
    seen_red = key in progress.seen_red
    if tests.error:  # nothing is learned about the code, so nothing is recorded
        text = error_report(tests.error)
        return Run(False, text, tests.output, None, seen_red, tests.error)
    evaluation = evaluate(exercise, tests.results)
    if counts_as_red(evaluation):
        progress.seen_red.add(key)
    seen_red = key in progress.seen_red
    complete = is_complete(exercise, evaluation, seen_red)
    if complete:
        progress.done.add(key)
        progress.at = key  # stay on the finished step until the learner says next
    progress.save(PROGRESS_FILE)
    text = report(exercise, evaluation, seen_red, done=key in progress.done)
    return Run(complete, text, tests.output, evaluation, seen_red)


# The VS Code guide panel (extensions/guide-panel) shows what the guide is doing.
# The guide stays in charge: it writes its state to STATE_FILE, and the panel's
# buttons type the same keys into the guide's terminal that a learner would.


def ancestor_pids(limit: int = 4) -> list[int]:
    """This process and its parents, so the panel can find the guide's terminal."""
    pids = [os.getpid(), os.getppid()]
    while len(pids) < limit + 1:
        try:
            stat = Path(f"/proc/{pids[-1]}/stat").read_text()
        except OSError:
            break
        parent = int(stat.rsplit(")", 1)[1].split()[1])
        if parent <= 1:
            break
        pids.append(parent)
    return pids


def journey(exercises: list[Exercise], progress: Progress, active: str | None = None) -> dict:
    """The guided lessons and how far the learner is in each, in their languages."""
    all_steps = steps(exercises, progress.languages)
    lessons = []
    for lesson in sorted({e.lesson for e in exercises}):
        own = [s for s in all_steps if s[0].lesson == lesson]
        first = next(e for e in exercises if e.lesson == lesson)
        lessons.append(
            {
                "number": int(lesson[:2]),
                "title": first.lesson_title,
                "purpose": first.purpose or None,
                "done": sum(1 for s in own if step_key(*s) in progress.done),
                "total": len(own),
                "active": lesson == active,
            }
        )
    return {
        "guided_lessons": len(lessons),
        "total_lessons": lesson_count(ROOT),
        "lessons": lessons,
    }


def panel_state(
    exercise: Exercise,
    language: str,
    progress: Progress,
    exercises: list[Exercise],
    run: Run | None,
    files_open: bool,
) -> dict:
    """Everything the panel shows for the current step, as plain JSON-ready data."""
    all_steps = steps(exercises, progress.languages)
    files = exercise.files.get(language, {})
    lesson_dir = f"lessons/{exercise.lesson}"
    key = step_key(exercise, language)
    hints_shown = progress.hints.get(key, 0)
    done = key in progress.done
    status = check_status(exercise, run)
    upcoming = neighbour(exercises, progress, (exercise, language), 1)
    error = run.error if run else None
    results = None
    if error:
        results = {
            "ran": False,
            "passing": 0,
            "failing": [],
            "tests": [],
            "notice": f"{error.label} {error.message} Nothing was recorded.",
            "tone": "bad",
        }
    elif run is not None and run.evaluation is not None:
        tone, notice = step_notice(exercise, run.evaluation, run.seen_red, panel=True, done=done)
        results = {
            "ran": bool(run.evaluation.selected),
            "passing": sum(1 for r in run.evaluation.selected if r.passed),
            "failing": [
                {"name": readable(r.name), "message": r.message}
                for r in run.evaluation.selected
                if not r.passed
            ],
            # Every test in the step, in a stable order, so a fixed one turns green in place.
            "tests": [
                {"name": readable(r.name), "passed": r.passed, "message": r.message}
                for r in run.evaluation.selected
            ],
            "notice": notice,
            "tone": tone,
        }
    state = {
        "version": 1,
        "status": "testing" if status == "testing" else "ready",
        "pids": ancestor_pids(),
        "lesson": {
            "number": int(exercise.lesson[:2]),
            "of": lesson_count(ROOT),
            "title": exercise.lesson_title,
        },
        "language": LANGUAGE_NAMES[language],
        "progress": {
            "done": sum(1 for s in all_steps if step_key(*s) in progress.done),
            "total": len(all_steps),
        },
        "step": {
            "key": key,
            "number": exercise.number,
            "of": len([e for e in exercises if e.lesson == exercise.lesson]),
            "title": exercise.title,
            "kind": exercise.kind,
            "intro": exercise.lesson_intro
            if exercise.lesson_intro and not lesson_started(exercise, progress)
            else None,
            "task": exercise.task,
            "next": next_action(exercise, language, panel=True, done=done, status=status),
            "how_this_works": None if progress.done else PANEL_HOW_THIS_WORKS,
            "checklist": list(exercise.checklist),
            # A finished step stays on screen until the learner presses Next.
            "done": done,
            "check_status": status,
            "learned": exercise.learned or None,
            "purpose": exercise.purpose or None,
            "next_up": {
                "title": upcoming[0].title,
                "language": LANGUAGE_NAMES[upcoming[1]],
                "lesson_title": upcoming[0].lesson_title,
            }
            if upcoming
            else None,
            "first": neighbour(exercises, progress, (exercise, language), -1) is None,
        },
        "files": {
            "readme": f"{lesson_dir}/README.md",
            "tests": f"{lesson_dir}/{files['tests']}" if files.get("tests") else None,
            "edit": f"{lesson_dir}/{files['edit']}" if files.get("edit") else None,
        },
        "files_open": files_open,
        "hints": {
            "shown": [hint_text(h, language) for h in exercise.hints[:hints_shown]],
            "total": len(exercise.hints),
        },
        "results": results,
        "journey": journey(exercises, progress, exercise.lesson),
    }
    if error:
        state["error"] = {"code": error.code, "stage": error.stage}
    return state


def publish(state: dict) -> None:
    """Write the panel's state. The guide works the same if this fails."""
    try:
        temp = STATE_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        temp.replace(STATE_FILE)
    except OSError:
        pass


def setup_problem(code: str, stage: str, problems: list[str]) -> dict:
    """Use the same error identity in stderr and the panel's state."""
    for problem in problems:
        print(f"[{code} / {stage}] {problem}", file=sys.stderr)
    state = {
        "version": 1,
        "status": "problems",
        "problems": problems,
        "error": {"code": code, "stage": stage},
    }
    # A diagnostic command in another terminal does not own a running guide's
    # panel state. Replacing its PIDs would also disable the one-guide guard.
    if not running_guide():
        publish(state)
    return state


def ensure_ready(progress: Progress, report_problems: bool = True) -> bool:
    """Languages chosen and toolchains working, asking on the first run."""
    if not progress.languages:
        print(bold("Welcome to Measure Twice."))
        print("Which languages will you work in? List your strongest first.")
        print("For example: php python ts rust")
        try:
            answer = input("> ")
        except EOFError:
            answer = ""
        try:
            languages = parse_languages(answer)
        except ValueError as error:
            print(red(str(error)))
            return False
        if not languages:
            print("No languages chosen. Run ./scripts/guide start php python ts rust")
            return False
        progress.languages = languages
        progress.save(PROGRESS_FILE)
    message = show_only_languages(VSCODE_SETTINGS, progress.languages)
    if message:
        print(dim(message))
    problems = doctor(progress.languages)
    if problems and report_problems:
        setup_problem("toolchain.check", "startup", problems)
        print("Fix these, then run ./scripts/guide again.", file=sys.stderr)
    return not problems


def show_only_languages(path: Path, languages: list[str]) -> str | None:
    """Hide the lesson folders of languages not chosen from VS Code's Explorer.

    Uses files.exclude in the workspace settings. An entry the learner set to
    false is their choice and stays. Returns a message when something changed.
    """
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError):
        return f"Couldn't read {relative(str(path))}, so every language's folders stay visible."
    excludes = settings.get("files.exclude", {}) if isinstance(settings, dict) else None
    if not isinstance(excludes, dict):
        return f"{relative(str(path))} isn't as expected, so every language's folders stay visible."
    before = dict(excludes)
    for language in LANGUAGES:
        pattern = f"lessons/*/{language}"
        if excludes.get(pattern) is False:
            continue
        if language in languages:
            excludes.pop(pattern, None)
        else:
            excludes[pattern] = True
    if excludes == before:
        return None
    if excludes:
        settings["files.exclude"] = excludes
    else:
        settings.pop("files.exclude", None)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    if not any(excludes.values()):
        return "VS Code's Explorer now shows every language's lesson folders."
    names = [LANGUAGE_NAMES[lang] for lang in languages]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"VS Code's Explorer now shows only the {listed} lesson folders."


def watched_files(lesson: str, language: str) -> dict[Path, float]:
    folder = ROOT / "lessons" / lesson / language
    return {
        path: path.stat().st_mtime
        for path in folder.rglob("*")
        if path.is_file() and not {"target", "__pycache__", "node_modules"} & set(path.parts)
    }


def wait_until_quiet(lesson: str, language: str, files: dict[Path, float]) -> dict[Path, float]:
    """Editors often save in bursts; wait until nothing has changed for a moment."""
    while True:
        time.sleep(0.3)
        latest = watched_files(lesson, language)
        if latest == files:
            return latest
        files = latest


def read_key(timeout: float) -> str | None:
    """A line typed by the learner, or None. Works where select() supports stdin."""
    try:
        import select

        ready, _, _ = select.select([sys.stdin], [], [], timeout)
    except (OSError, ValueError, ImportError):
        time.sleep(timeout)
        return None
    if not ready:
        return None
    line = sys.stdin.readline()
    return line.strip().lower()[:1] if line else "q"


def open_in_editor(path: Path) -> None:
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    command = editor.split() if editor else (["code"] if shutil.which("code") else None)
    if command is None:
        print(f"Open this file in your editor: {relative(str(path))}")
        print(dim("(Set EDITOR, or install VS Code's `code` command, to open it with e.)"))
        return
    subprocess.run([*command, str(path)], check=False)


def lesson_files(exercise: Exercise, language: str) -> list[Path]:
    """The file the learner edits, its tests, then the lesson README.

    VS Code shows the last file it opens, and the README is where to start.
    """
    lesson_dir = ROOT / "lessons" / exercise.lesson
    files = exercise.files.get(language, {})
    named = [lesson_dir / files[k] for k in ("edit", "tests") if files.get(k)]
    return [*named, lesson_dir / "README.md"]


def can_open_in_vscode() -> bool:
    """Inside VS Code's own terminal, where `code` opens files in the same window."""
    if os.environ.get("GUIDE_NO_OPEN", "") not in ("", "0"):
        return False
    return os.environ.get("TERM_PROGRAM") == "vscode" and shutil.which("code") is not None


def open_in_vscode(paths: list[Path]) -> bool:
    """Open files in the VS Code window this terminal belongs to; False if that didn't work."""
    try:
        done = subprocess.run(
            ["code", "--reuse-window", *(str(p) for p in paths)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def running_guide() -> int | None:
    """The process ID of another guide that's already running, if there is one."""
    if os.name != "posix":  # os.kill(pid, 0) only checks on POSIX; on Windows it kills
        return None
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        pid = int(state["pids"][0])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None
    if state.get("status") in ("stopped", "all-done") or pid == os.getpid():
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    return pid


def watch(exercises: list[Exercise], progress: Progress, open_files: bool = True) -> int:
    if running_guide():
        print("The guide is already running in another terminal. Switch to that one,")
        print("or quit it there (q, then Enter) before starting it here.")
        return 1
    end: dict | None = None
    try:
        # Tell the panel straight away, so it can find this terminal and show the
        # guide starting while the toolchains are checked.
        status = "starting" if progress.languages else "setup"
        publish({"version": 1, "status": status, "pids": ancestor_pids()})
        if not ensure_ready(progress, report_problems=False):
            if progress.languages:  # a toolchain is missing: the panel shows what to fix
                end = setup_problem("toolchain.check", "startup", doctor(progress.languages))
            return 1
        return watch_loop(exercises, progress, open_files)
    finally:
        finished_all = bool(progress.languages) and all_steps_done(exercises, progress)
        if end is None:
            end = {"version": 1, "status": "all-done" if finished_all else "stopped"}
            if finished_all:
                end["journey"] = journey(exercises, progress)
        publish(end)


def panel_mode() -> bool:
    """Started by the VS Code panel, which shows the step, so the terminal can be brief."""
    return os.environ.get("GUIDE_PANEL") == "1"


def interactive_supported() -> bool:
    return os.name == "posix"


PANEL_NOTE = "The Measure Twice panel shows this step. Keep this terminal open: it runs your tests."


def brief_screen(
    exercise: Exercise,
    language: str,
    progress: Progress,
    exercises: list[Exercise],
    run: Run | None,
) -> str:
    """The terminal's screen when the panel is showing the step."""
    lines = [header(exercise, language, progress, exercises), "", dim(PANEL_NOTE), ""]
    if run is not None and run.error:
        lines.append(red(f"{run.error.label} {run.error.message}"))
    elif run is None or run.evaluation is None:
        lines.append(dim("Running the tests..."))
    else:
        passing = sum(1 for r in run.evaluation.selected if r.passed)
        failing = len(run.evaluation.selected) - passing
        counts = [green(f"✓ {passing} passing")] if passing else []
        counts += [red(f"✗ {failing} failing")] if failing else []
        lines.append("  ".join(counts) or red("No tests for this step ran yet."))
    return "\n".join(lines)


KEYS = (
    "h hint · e edit · r README · o full output · d done · n next · b back · q quit  (then Enter)"
)


def show_checked(
    exercise: Exercise,
    language: str,
    progress: Progress,
    exercises: list[Exercise],
    run: Run,
    files_open: bool,
) -> None:
    """The screen and the panel once a step's tests have run, or it's been confirmed."""
    clear_screen()
    if panel_mode():
        print(brief_screen(exercise, language, progress, exercises, run))
    else:
        print(describe(exercise, language, progress, exercises, files_open, run))
        print(run.text)
    publish(panel_state(exercise, language, progress, exercises, run, files_open))
    if step_key(exercise, language) in progress.done:
        upcoming = neighbour(exercises, progress, (exercise, language), 1)
        print("\n" + finished(exercise, upcoming, check_status(exercise, run)))
        wanted = "the next step" if upcoming else "the end of the guided steps"
        print(bold(f"Press n, then Enter, for {wanted}."))
    print("\n" + dim(f"Save a file to re-run · {KEYS}"))


def watch_loop(exercises: list[Exercise], progress: Progress, open_files: bool) -> int:
    files: dict[Path, float] = {}
    shown: str | None = None
    last = Run(False, "", "")
    opened: str | None = None
    files_open = False
    while True:
        step = current_step(exercises, progress)
        if step is None:
            print(all_done_message(exercises))
            return 0
        exercise, language = step
        latest = watched_files(exercise.lesson, language)
        if latest != files or step_key(*step) != shown:
            if shown == step_key(*step):
                latest = wait_until_quiet(exercise.lesson, language, latest)
            files, shown = latest, step_key(*step)
            if opened != shown:
                files_open = (
                    open_files
                    and can_open_in_vscode()
                    and open_in_vscode(lesson_files(exercise, language))
                )
                opened = shown
            brief = panel_mode()
            clear_screen()
            if brief:
                print(brief_screen(exercise, language, progress, exercises, None))
            else:
                print(describe(exercise, language, progress, exercises, files_open))
                print(dim("Running the tests..."))
            publish(panel_state(exercise, language, progress, exercises, None, files_open))
            last = check_step(exercise, language, progress)
            show_checked(exercise, language, progress, exercises, last, files_open)
        key = read_key(0.5)
        if key == "q":
            print("Your place is saved. Run ./scripts/guide to pick up here.")
            return 0
        if key == "h":
            show_hint(exercise, language, progress)
            publish(panel_state(exercise, language, progress, exercises, last, files_open))
        elif key == "e":
            edit = exercise.files.get(language, {}).get("edit")
            if edit:
                open_in_editor(ROOT / "lessons" / exercise.lesson / edit)
        elif key == "r":
            open_in_editor(ROOT / "lessons" / exercise.lesson / "README.md")
        elif key == "o":
            print(tail(last.output))
        elif key == "d":
            # The finished step stays up, so the learner reads it before pressing n.
            run = confirm(exercise, language, progress, last)
            if run is not None:
                last = run
                if run.complete:
                    show_checked(exercise, language, progress, exercises, run, files_open)
                else:
                    publish(panel_state(exercise, language, progress, exercises, run, files_open))
        elif key in ("n", "b"):
            problem = move(exercises, progress, 1 if key == "n" else -1)
            if problem:
                print(problem)
            else:
                shown = None


def show_hint(exercise: Exercise, language: str, progress: Progress) -> None:
    key = step_key(exercise, language)
    shown = progress.hints.get(key, 0)
    if shown >= len(exercise.hints):
        print("No more hints. The lesson README and the solutions branch are next.")
        return
    progress.hints[key] = shown + 1
    progress.save(PROGRESS_FILE)
    text = hint_text(exercise.hints[shown], language)
    print(cyan(f"Hint {shown + 1} of {len(exercise.hints)}: {text}"))


def confirm(
    exercise: Exercise, language: str, progress: Progress, last: Run | None = None
) -> Run | None:
    """Mark a checklist or reading step done. Returns None for any other step.

    The run's `complete` says whether it was marked; the step stays current.
    """
    if exercise.kind not in ("confirm", "read"):
        print("This step finishes by itself when its tests pass.")
        return None
    key = step_key(exercise, language)
    if exercise.kind == "confirm":
        run = check_step(exercise, language, progress)
        if check_status(exercise, run) != "passing":
            print(run.text if run.error else red("Get the tests passing first, then confirm."))
            return run
    else:
        run = last or Run(False, "", "")
        if run.error:
            print(run.text)
            return run
    progress.done.add(key)
    progress.at = key
    progress.save(PROGRESS_FILE)
    if exercise.kind == "confirm" and run.evaluation:
        run = replace(run, text=report(exercise, run.evaluation, run.seen_red, done=True))
    return replace(run, complete=True)


def status(exercises: list[Exercise], progress: Progress) -> None:
    if not progress.languages:
        print("Not started yet. Run ./scripts/guide")
        return
    all_steps = steps(exercises, progress.languages)
    done = sum(1 for s in all_steps if step_key(*s) in progress.done)
    print(bold(f"Guided steps {progress_bar(done, len(all_steps))}"))
    print(dim(coverage(exercises)))
    current = current_step(exercises, progress)
    heading = None
    for exercise, language in all_steps:
        title = f"Lesson {int(exercise.lesson[:2])} · {exercise.lesson_title} · {LANGUAGE_NAMES[language]}"
        if title != heading:
            print("\n" + title)
            heading = title
        key = step_key(exercise, language)
        if key in progress.done:
            mark = green("✓")
        elif current and key == step_key(*current):
            mark = bold("→")
        else:
            mark = dim("·")
        print(f"  {mark} {exercise.title}")
    print(dim("\n✓ means you finished it once; ./scripts/guide check shows how it stands now."))
    if current:
        print(dim("Resume with ./scripts/guide"))


def file_problems(exercise: Exercise) -> list[str]:
    """Paths in [files] that don't point at a file inside the lesson."""
    lesson_dir = (ROOT / "lessons" / exercise.lesson).resolve()
    if not exercise.files:
        return ["no [files] listed"]
    problems = []
    for language, files in exercise.files.items():
        if language not in LANGUAGES:
            problems.append(f"unknown language {language!r} in [files]")
            continue
        for kind in ("edit", "tests"):
            name = files.get(kind)
            path = (lesson_dir / name).resolve() if name else None
            if path is None or not path.is_relative_to(lesson_dir) or not path.is_file():
                problems.append(f"[{language}] {kind} file is missing: {name!r}")
    return problems


def verify(exercises: list[Exercise], structure_only: bool) -> int:
    """For course authors: every exercise finds its tests, and (on solutions) passes."""
    paths = [f"{e.lesson}: {problem}" for e in exercises for problem in file_problems(e)]
    problems = list(dict.fromkeys(paths))
    cache: dict[tuple[str, str], RunReport] = {}
    for exercise in exercises:
        for language in LANGUAGES:
            if language not in exercise.files:
                continue
            where = f"{exercise.key} {exercise.title} [{language}]"
            if (exercise.lesson, language) not in cache:
                cache[exercise.lesson, language] = run_tests(exercise.lesson, language)
            tests = cache[exercise.lesson, language]
            if tests.error:
                problems.append(f"{where}: {tests.error.label} {tests.error.message}")
                continue
            # Required learner-authored names may not exist yet, even when a
            # separate starter example already matches another phrase.
            if structure_only and exercise.learner_tests:
                continue
            if exercise.tests != "all":
                for phrase in exercise.tests:
                    if not any(matches(r.name, phrase) for r in tests.results):
                        problems.append(f"{where}: no test matches {phrase!r}")
            evaluation = evaluate(exercise, tests.results)
            if structure_only:
                if not evaluation.selected:
                    problems.append(f"{where}: selects no tests")
            elif not (evaluation.passed and evaluation.enough):
                count = len(evaluation.selected)
                problems.append(f"{where}: tests don't pass, or too few ({count})")
    for problem in problems:
        print(red(problem))
    print(f"{len(exercises)} exercises checked, {len(problems)} problem(s)")
    return 1 if problems else 0


def course_exercises() -> list[Exercise] | None:
    """The course's exercises, or None after saying what's wrong with a guide.toml."""
    try:
        return load_exercises(ROOT)
    except (OSError, ValueError, TypeError, KeyError) as error:
        setup_problem("lesson.config", "startup", [f"Can't load the guided lessons: {error}"])
        return None


def main(argv: list[str]) -> int:
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # quiet exit when piped into head
    open_files = "--no-open" not in argv
    argv = [arg for arg in argv if arg != "--no-open"]
    command, args = (argv[0], argv[1:]) if argv else ("watch", [])

    if command in ("help", "-h", "--help"):
        print(__doc__)
        return 0
    if command == "verify":
        exercises = course_exercises()
        if exercises is None:
            return 1
        return verify(exercises, structure_only="--structure" in args)
    try:
        progress = Progress.load(PROGRESS_FILE)
    except ProgressLoadError as error:
        setup_problem(
            "progress.load",
            "startup",
            [
                (
                    f"Cannot read saved progress at {PROGRESS_FILE}: {error} "
                    "The file has been left unchanged. Copy it to a backup, then repair its JSON "
                    "or move it aside to start fresh. Run ./scripts/guide doctor to check setup."
                )
            ],
        )
        if command != "doctor":
            return 1
        # Doctor remains usable even when saved progress cannot select languages.
        tool_problems = doctor(list(LANGUAGES))
        for problem in tool_problems:
            print(f"[toolchain.check / startup] {problem}", file=sys.stderr)
        if not tool_problems:
            print("Toolchains are available; repair saved progress before continuing.")
        return 1
    if command == "doctor":
        languages = progress.languages or list(LANGUAGES)
        problems = doctor(languages)
        if problems:
            setup_problem("toolchain.check", "startup", problems)
        else:
            names = ", ".join(LANGUAGE_NAMES[lang] for lang in languages)
            print(green(f"All set: {names}."))
        return 1 if problems else 0
    if command == "watch" and not interactive_supported():
        setup_problem(
            "platform.unsupported",
            "startup",
            [
                (
                    "The interactive guide needs macOS, Linux or WSL to read your keys. "
                    "On Windows, open this course in WSL or the dev container/Codespaces. "
                    "You can still use python scripts/guide.py help, doctor, status, hint or check."
                )
            ],
        )
        return 1
    if command == "start":
        try:
            languages = parse_languages(" ".join(args))
        except ValueError as error:
            print(red(str(error)))
            return 2
        if not languages:
            print("Name your languages, strongest first: ./scripts/guide start php python ts rust")
            return 2
        progress.languages = languages
        progress.save(PROGRESS_FILE)
        print(f"Languages: {', '.join(LANGUAGE_NAMES[lang] for lang in languages)}")
        message = show_only_languages(VSCODE_SETTINGS, languages)
        if message:
            print(message)
        print("Now run ./scripts/guide")
        return 0
    exercises = course_exercises()
    if exercises is None:
        return 1
    if command == "watch":
        try:
            return watch(exercises, progress, open_files)
        except KeyboardInterrupt:
            return 0
    if command == "status":
        status(exercises, progress)
        return 0

    if not ensure_ready(progress):
        return 1
    if command in ("next", "back"):
        problem = move(exercises, progress, 1 if command == "next" else -1)
        if problem:
            print(problem)
            return 1
        status(exercises, progress)
        return 0
    step = current_step(exercises, progress)
    if step is None:
        print(all_done_message(exercises))
        return 0
    exercise, language = step
    if command == "hint":
        show_hint(exercise, language, progress)
        return 0
    if command == "done":
        run = confirm(exercise, language, progress)
        if run is None:
            return 0
        if not run.complete:
            return 1
        print(finished(exercise, neighbour(exercises, progress, step, 1)))
        print(bold("When you're ready: ./scripts/guide next"))
        return 0
    if command == "check":
        print(describe(exercise, language, progress, exercises))
        run = check_step(exercise, language, progress)
        print(run.text)
        if run.complete:
            print("\n" + finished(exercise, neighbour(exercises, progress, step, 1)))
            print(bold("When you're ready: ./scripts/guide next"))
        return 0 if run.complete else 1

    print(f"Unknown command: {command}\n")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
