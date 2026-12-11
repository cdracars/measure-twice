"""The Measure Twice guide: walks you through the lessons one exercise at a time.

Usage: ./scripts/guide [command]

  (no command)   show your current exercise and re-run its tests every time
                 you save. Keys (then Enter): h hint · e edit · r read the
                 lesson README · o full output · d done (checklists) · n next
                 step, once this one is done · b back a step · q quit.
                 In VS Code's terminal (and Codespaces) each step opens the
                 lesson README and the file you edit; --no-open, or setting
                 GUIDE_NO_OPEN=1, turns that off. The VS Code guide panel
                 starts it with GUIDE_PANEL=1, which keeps this screen brief.
  start [langs]  choose your languages, strongest first: start php python ts rust
  status         what you've done and what's next
  hint           show the next hint for the current exercise
  done           confirm the current checklist exercise
  next, back     move to the next exercise (once this one is done) or back one
  check          run the current exercise's tests once
  doctor         check your toolchains are installed and new enough
  verify         (for course authors) check every guided exercise; add
                 --structure to only check that each exercise finds its tests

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
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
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


SEPARATOR = "-" * 70


def parse_python(output: str) -> list[TestResult]:
    """unittest -v: one 'name (...) ... ok' line per test, then a block per failure."""
    details: dict[str, tuple[str, str]] = {}
    for block in output.split("=" * 70)[1:]:
        header = re.match(r"\s*(?:FAIL|ERROR): (test\w*)", block)
        parts = block.split(SEPARATOR)
        if not header or len(parts) < 2 or header[1] in details:
            continue
        traceback = parts[1]
        lines = [line for line in traceback.splitlines() if line.strip()]
        message = lines[-1].strip() if lines else ""
        places = re.findall(r'File "([^"]*/[^"/]*test[^"/]*\.py)", line (\d+)', traceback)
        location = f"{places[-1][0]}:{places[-1][1]}" if places else ""
        details[header[1]] = (message, location)
    return [
        TestResult(m[1], m[2] == "ok", *details.get(m[1], ("", "")))
        for m in re.finditer(r"^(test\w*) \(.*\) \.\.\. (\w+)", output, re.MULTILINE)
    ]


def parse_ts(junit_xml: str) -> list[TestResult]:
    """JUnit XML from Node's test runner. Suites are skipped; only test cases count."""
    try:
        tree = ET.fromstring(junit_xml)
    except ET.ParseError:
        return []
    results = []
    for case in tree.iter("testcase"):
        failure = case.find("failure")
        if failure is None:
            results.append(TestResult(case.get("name", ""), True))
            continue
        text = failure.text or ""
        message = failure.get("message") or next(
            (line.strip() for line in text.splitlines() if line.strip()), ""
        )
        places = re.findall(r"file://(\S+?\.test\.ts):(\d+):\d+", text)
        location = f"{places[-1][0]}:{places[-1][1]}" if places else ""
        results.append(TestResult(case.get("name", ""), False, message, location))
    return results


def parse_rust(output: str) -> list[TestResult]:
    """cargo test: 'test name ... ok' lines, then a '---- name stdout ----' block per failure."""
    details: dict[str, tuple[str, str]] = {}
    blocks = re.finditer(
        r"^---- (\S+) stdout ----\n(.*?)(?=^---- |^failures:\s*$|\Z)",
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
        for m in re.finditer(r"^test (\S+) \.\.\. (\w+)", output, re.MULTILINE)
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

    @property
    def key(self) -> str:
        return f"{self.lesson[:2]}.{self.number}"


def load_exercises(root: Path) -> list[Exercise]:
    exercises = []
    for path in sorted((root / "lessons").glob("*/guide.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        lesson = path.parent.name
        for number, item in enumerate(data["exercise"], start=1):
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
                )
            )
    return exercises


def lesson_count(root: Path) -> int:
    return len([p for p in (root / "lessons").iterdir() if p.is_dir()])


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


def run_tests(lesson: str, language: str) -> tuple[list[TestResult], str]:
    """Run one lesson's tests in one language: (results, output to show the learner)."""
    lesson_dir = ROOT / "lessons" / lesson
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "RUST_BACKTRACE": "0"}

    def run(command: list[str], cwd: Path = ROOT) -> str:
        try:
            done = subprocess.run(
                command,
                cwd=cwd,
                env=env,
                capture_output=True,
                check=False,
                text=True,
                timeout=300,
            )
        except FileNotFoundError:
            return f"Couldn't run {command[0]}. Run ./scripts/guide doctor to check your setup.\n"
        except subprocess.TimeoutExpired:
            return "The tests took more than 5 minutes and were stopped.\n"
        return done.stdout + done.stderr

    if language == "php":
        output = run([os.environ.get("PHP", "php"), str(lesson_dir / "php" / "test.php")])
        return parse_php(output), output
    if language == "python":
        output = run([sys.executable, "-m", "unittest", "-v"], cwd=lesson_dir / "python")
        return parse_python(output), output
    if language == "rust":
        output = run(["cargo", "test", "--manifest-path", str(lesson_dir / "rust" / "Cargo.toml")])
        return parse_rust(output), output
    with tempfile.TemporaryDirectory() as temp:
        junit = Path(temp) / "junit.xml"
        test_files = sorted(str(p) for p in (lesson_dir / "ts").glob("*.test.ts"))
        output = run(
            [
                "node",
                "--test",
                "--test-reporter=spec",
                "--test-reporter-destination=stdout",
                "--test-reporter=junit",
                f"--test-reporter-destination={junit}",
                *test_files,
            ]
        )
        xml = junit.read_text(encoding="utf-8") if junit.exists() else ""
        return parse_ts(xml), output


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


def header(exercise: Exercise, language: str, progress: Progress, exercises: list[Exercise]) -> str:
    all_steps = steps(exercises, progress.languages)
    done = sum(1 for s in all_steps if step_key(*s) in progress.done)
    in_lesson = [e for e in exercises if e.lesson == exercise.lesson]
    lesson_number = int(exercise.lesson[:2])
    return "\n".join(
        [
            bold(
                f"Lesson {lesson_number} of {lesson_count(ROOT)} · {exercise.lesson_title}"
                f" · {LANGUAGE_NAMES[language]}"
            ),
            dim(f"Guided so far {progress_bar(done, len(all_steps))}"),
            "",
            bold(f"Step {exercise.number} of {len(in_lesson)}: {exercise.title}"),
        ]
    )


def next_action(exercise: Exercise, language: str, panel: bool = False) -> str:
    """What to do right now, in one line: which file to change, and that saving re-runs."""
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
    lines.append(bold(next_action(exercise, language)))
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
    exercise: Exercise, evaluation: Evaluation, seen_red: bool, panel: bool = False
) -> tuple[str, str]:
    """What the test results mean for this step, and how it reads: bad, good or quiet."""
    if not evaluation.selected:
        action = 'click "Full test output"' if panel else "press o"
        return "bad", f"No tests for this step ran. The code may not compile: {action} to see why."
    if not evaluation.enough:
        return "bad", (
            f"Found {len(evaluation.selected)} test(s) for this step;"
            f" write at least {exercise.min_tests}."
        )
    if exercise.kind == "tests-first" and evaluation.passed and not seen_red:
        return "bad", (
            "These pass, but I never saw them fail. Break the code on purpose,"
            " save, watch the tests go red, then fix it."
        )
    if exercise.kind == "confirm" and evaluation.passed:
        action = 'click "Done with this step"' if panel else "press d"
        return "good", f"Tests pass. Work through the checklist, then {action}."
    if exercise.kind == "read" and not evaluation.passed:
        return "quiet", "These fail because there's no code yet. That's expected for now."
    return "quiet", ""


def report(exercise: Exercise, evaluation: Evaluation, seen_red: bool) -> str:
    tone, notice = step_notice(exercise, evaluation, seen_red)
    if not evaluation.selected:
        return red(notice)
    passing = sum(1 for r in evaluation.selected if r.passed)
    count = f"  {passing} of {len(evaluation.selected)} passing"
    lines = [green(count) if evaluation.passed else bold(count)]
    lines.extend(describe_result(r) for r in evaluation.selected)
    if notice:
        lines.append({"bad": red, "good": green, "quiet": dim}[tone](f"  {notice}"))
    return "\n".join(lines)


def finished(exercise: Exercise, next_step: Step | None) -> str:
    lines = [green(bold(f"✓ Done: {exercise.title}"))]
    if exercise.learned:
        lines.append(f"  You practised: {exercise.learned}")
    if next_step:
        upcoming, language = next_step
        lines.append(dim(f"  Next up: {upcoming.title} ({LANGUAGE_NAMES[language]})"))
    return "\n".join(lines)


def all_done_message() -> str:
    return (
        green(bold("You've finished every guided step."))
        + "\nThe later lessons aren't guided yet: continue with their READMEs and"
        " ./scripts/check."
    )


# Commands.


@dataclass
class Run:
    complete: bool
    text: str
    output: str
    evaluation: Evaluation | None = None
    seen_red: bool = False


def check_step(exercise: Exercise, language: str, progress: Progress) -> Run:
    """Run the tests for a step, record what happened, and say what it means."""
    results, output = run_tests(exercise.lesson, language)
    evaluation = evaluate(exercise, results)
    key = step_key(exercise, language)
    if counts_as_red(evaluation):
        progress.seen_red.add(key)
    seen_red = key in progress.seen_red
    complete = is_complete(exercise, evaluation, seen_red)
    if complete:
        progress.done.add(key)
    progress.save(PROGRESS_FILE)
    text = report(exercise, evaluation, seen_red)
    return Run(complete, text, output, evaluation, seen_red)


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
    results = None
    if run is not None and run.evaluation is not None:
        tone, notice = step_notice(exercise, run.evaluation, run.seen_red, panel=True)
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
    return {
        "version": 1,
        "status": "testing" if run is None else "ready",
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
            "number": exercise.number,
            "of": len([e for e in exercises if e.lesson == exercise.lesson]),
            "title": exercise.title,
            "kind": exercise.kind,
            "intro": exercise.lesson_intro
            if exercise.lesson_intro and not lesson_started(exercise, progress)
            else None,
            "task": exercise.task,
            "next": next_action(exercise, language, panel=True),
            "how_this_works": None if progress.done else PANEL_HOW_THIS_WORKS,
            "checklist": list(exercise.checklist),
            # A finished step stays on screen until the learner presses Next.
            "done": key in progress.done,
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
    }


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
        publish(end or {"version": 1, "status": "all-done" if finished_all else "stopped"})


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
    if run is None or run.evaluation is None:
        lines.append(dim("Running the tests..."))
    else:
        passing = sum(1 for r in run.evaluation.selected if r.passed)
        failing = len(run.evaluation.selected) - passing
        counts = [green(f"✓ {passing} passing")] if passing else []
        counts += [red(f"✗ {failing} failing")] if failing else []
        lines.append("  ".join(counts) or red("No tests for this step ran: press o to see why."))
    return "\n".join(lines)


def watch_loop(exercises: list[Exercise], progress: Progress, open_files: bool) -> int:
    files: dict[Path, float] = {}
    shown: str | None = None
    last = Run(False, "", "")
    opened: str | None = None
    files_open = False
    keys = "h hint · e edit · r README · o full output · d done · n next · b back · q quit  (then Enter)"
    while True:
        step = current_step(exercises, progress)
        if step is None:
            print(all_done_message())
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
            if last.complete:
                # Stay on the finished step until the learner presses n.
                progress.at = shown
                progress.save(PROGRESS_FILE)
            clear_screen()
            if brief:
                print(brief_screen(exercise, language, progress, exercises, last))
            else:
                print(describe(exercise, language, progress, exercises, files_open))
                print(last.text)
            publish(panel_state(exercise, language, progress, exercises, last, files_open))
            if shown in progress.done:
                upcoming = neighbour(exercises, progress, step, 1)
                print("\n" + finished(exercise, upcoming))
                print(bold("Press n, then Enter, for the next step."))
            print("\n" + dim(f"Save a file to re-run · {keys}"))
        key = read_key(0.5)
        if key == "q":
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
            # Pressing d is the learner moving on, so a confirmed step goes straight on.
            if confirm(exercise, language, progress):
                move(exercises, progress, 1)
            shown = None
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


def confirm(exercise: Exercise, language: str, progress: Progress) -> bool:
    """Mark a checklist or reading step done. Returns whether it was."""
    if exercise.kind not in ("confirm", "read"):
        print("This step finishes by itself when its tests pass.")
        return False
    if exercise.kind == "confirm":
        results, _ = run_tests(exercise.lesson, language)
        if not evaluate(exercise, results).passed:
            print(red("Get the tests passing first, then confirm."))
            return False
    progress.done.add(step_key(exercise, language))
    progress.save(PROGRESS_FILE)
    upcoming = neighbour(load_exercises(ROOT), progress, (exercise, language), 1)
    print(finished(exercise, upcoming))
    return True


def status(exercises: list[Exercise], progress: Progress) -> None:
    if not progress.languages:
        print("Not started yet. Run ./scripts/guide")
        return
    all_steps = steps(exercises, progress.languages)
    done = sum(1 for s in all_steps if step_key(*s) in progress.done)
    print(bold(f"Guided so far {progress_bar(done, len(all_steps))}"))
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


def verify(exercises: list[Exercise], structure_only: bool) -> int:
    """For course authors: every exercise finds its tests, and (on solutions) passes."""
    problems = []
    cache: dict[tuple[str, str], list[TestResult]] = {}
    for exercise in exercises:
        for language in LANGUAGES:
            if language not in exercise.files:
                continue
            if (exercise.lesson, language) not in cache:
                cache[exercise.lesson, language] = run_tests(exercise.lesson, language)[0]
            results = cache[exercise.lesson, language]
            where = f"{exercise.key} {exercise.title} [{language}]"
            if exercise.tests != "all":
                for phrase in exercise.tests:
                    if not any(matches(r.name, phrase) for r in results):
                        problems.append(f"{where}: no test matches {phrase!r}")
            evaluation = evaluate(exercise, results)
            if not structure_only and not (evaluation.passed and evaluation.enough):
                count = len(evaluation.selected)
                problems.append(f"{where}: tests don't pass, or too few ({count})")
    for problem in problems:
        print(red(problem))
    print(f"{len(exercises)} exercises checked, {len(problems)} problem(s)")
    return 1 if problems else 0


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
        return verify(load_exercises(ROOT), structure_only="--structure" in args)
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
    if command == "watch":
        try:
            return watch(load_exercises(ROOT), progress, open_files)
        except KeyboardInterrupt:
            return 0
    exercises = load_exercises(ROOT)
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
        print(all_done_message())
        return 0
    exercise, language = step
    if command == "hint":
        show_hint(exercise, language, progress)
        return 0
    if command == "done":
        if confirm(exercise, language, progress):
            move(exercises, progress, 1)
        return 0
    if command == "check":
        print(describe(exercise, language, progress, exercises))
        run = check_step(exercise, language, progress)
        print(run.text)
        if run.complete:
            print("\n" + finished(exercise, neighbour(exercises, progress, step, 1)))
        return 0 if run.complete else 1

    print(f"Unknown command: {command}\n")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
