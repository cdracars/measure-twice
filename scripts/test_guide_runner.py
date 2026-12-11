"""The runner contract and the finish-then-Next flow, on disposable course roots.

Python and Node run for real. PHP and cargo output is synthetic unless noted.
Nothing here touches the course's lessons or the learner's progress.
"""

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import guide
from guide import Exercise, Progress, RunReport, TestResult

LESSON = "03-spool"


def step(**overrides) -> Exercise:
    fields = {
        "lesson": LESSON,
        "number": 1,
        "title": "First",
        "task": "Do it.",
        "kind": "check",
        "tests": "all",
        "exclude": (),
        "min_tests": 1,
        "hints": ("one", "two", "three"),
        "checklist": (),
        "lesson_title": "Spool",
        "learned": "keeping state together",
    }
    fields.update(overrides)
    return Exercise(**fields)


def results(**named: bool) -> RunReport:
    return RunReport([TestResult(name, passed) for name, passed in named.items()], "", 0)


class CourseCase(unittest.TestCase):
    """A throwaway course root, with the guide's paths pointed into it."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "lessons" / LESSON).mkdir(parents=True)
        for name, value in (
            ("ROOT", self.root),
            ("PROGRESS_FILE", self.root / "progress.json"),
            ("STATE_FILE", self.root / "state.json"),
        ):
            patch = mock.patch.object(guide, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, relative: str, text: str) -> None:
        path = self.root / "lessons" / LESSON / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


PY_HEAD = "import os\nimport sys\nimport unittest\n\n\nclass T(unittest.TestCase):\n"


class PythonRunnerTest(CourseCase):
    def run_python(self, test_source: str) -> RunReport:
        self.write("python/test_x.py", test_source)
        return guide.run_tests(LESSON, "python")

    def code(self, report: RunReport) -> str | None:
        return report.error and report.error.code

    def test_a_finished_run_keeps_passes_failures_exit_code_and_output(self):
        report = self.run_python(
            PY_HEAD + "    def test_a(self):\n        pass\n"
            "    def test_b(self):\n        self.assertEqual(1, 2)\n"
        )
        self.assertIsNone(report.error)
        self.assertEqual(1, report.exit_code)
        self.assertEqual([True, False], [r.passed for r in report.results])
        self.assertIn("AssertionError: 1 != 2", report.results[1].message)
        self.assertIn("test_x.py:", report.results[1].location)
        self.assertIn("Ran 2 tests", report.output)

    def test_failing_subtests_fail_their_test_and_are_not_a_runner_error(self):
        report = self.run_python(
            PY_HEAD + "    def test_group(self):\n        for n in (1, 2, 3):\n"
            "            with self.subTest(n=n):\n                self.assertEqual(1, n)\n"
            "    def test_other(self):\n        '''A docstring.'''\n"
        )
        self.assertIsNone(report.error)
        self.assertEqual(
            [("test_group", False), ("test_other", True)],
            [(r.name, r.passed) for r in report.results],
        )

    def test_a_skipped_test_is_neither_red_nor_green(self):
        report = self.run_python(
            PY_HEAD + "    @unittest.skip('later')\n    def test_a(self):\n        pass\n"
            "    def test_b(self):\n        pass\n"
        )
        self.assertIsNone(report.error)
        self.assertEqual(["test_b"], [r.name for r in report.results])

    def test_broken_code_is_a_compile_error(self):
        self.assertEqual("runner.compile", self.code(self.run_python("def broken(:\n")))

    def test_a_bad_import_is_a_discovery_error(self):
        report = self.run_python("import no_such_module\n")
        self.assertEqual("runner.discovery", self.code(report))
        self.assertEqual([], report.results)
        self.assertIn("no_such_module", report.output)

    def test_no_tests_is_a_discovery_error(self):
        self.assertEqual("runner.discovery", self.code(self.run_python("")))

    def test_a_failed_class_setup_is_incomplete_even_when_other_tests_pass(self):
        report = self.run_python(
            PY_HEAD + "    @classmethod\n    def setUpClass(cls):\n        raise ValueError\n"
            "    def test_a(self):\n        pass\n\n\n"
            "class U(unittest.TestCase):\n    def test_b(self):\n        pass\n"
        )
        self.assertEqual("runner.incomplete", self.code(report))

    def test_a_run_that_dies_part_way_is_incomplete(self):
        report = self.run_python(
            PY_HEAD + "    def test_a(self):\n        pass\n"
            "    def test_b(self):\n        os._exit(0)\n"
        )
        self.assertEqual("runner.incomplete", self.code(report))
        self.assertEqual([], report.results)
        self.assertEqual(0, report.exit_code)

    def test_a_hung_run_times_out_and_keeps_its_output(self):
        with mock.patch.object(guide, "TEST_TIMEOUT", 3):
            report = self.run_python(
                "import sys, time\nprint('before', file=sys.stderr, flush=True)\ntime.sleep(60)\n"
            )
        self.assertEqual("runner.timeout", self.code(report))
        self.assertIn("before", report.output)

    def test_a_missing_runner_is_reported(self):
        self.write("python/test_x.py", "")
        with mock.patch.object(guide.subprocess, "Popen", side_effect=FileNotFoundError("x")):
            report = guide.run_tests(LESSON, "python")
        self.assertEqual("runner.missing", self.code(report))

    def test_missing_test_files_are_a_discovery_error(self):
        for language in guide.LANGUAGES:
            with self.subTest(language=language):
                self.assertEqual("runner.discovery", guide.run_tests(LESSON, language).error.code)


TS_HEAD = 'import assert from "node:assert/strict";\nimport { describe, test } from "node:test";\n'


@unittest.skipUnless(shutil.which("node"), "needs Node")
class NodeRunnerTest(CourseCase):
    def run_ts(self, test_source: str) -> RunReport:
        self.write("ts/x.test.ts", test_source)
        return guide.run_tests(LESSON, "ts")

    def test_passes_and_failures_with_message_and_location(self):
        report = self.run_ts(
            TS_HEAD + 'describe("g", () => {\n  test("a", () => {});\n'
            '  test("b", () => assert.ok(false, "nope"));\n});\n'
        )
        self.assertIsNone(report.error)
        self.assertEqual([("a", True), ("b", False)], [(r.name, r.passed) for r in report.results])
        self.assertEqual("nope", report.results[1].message)
        self.assertIn("x.test.ts:", report.results[1].location)

    def test_an_empty_describe_and_skipped_tests_are_not_tests(self):
        report = self.run_ts(
            TS_HEAD + 'describe("consume", () => {});\ntest("a", () => {});\n'
            'test.skip("b", () => {});\ntest.todo("c");\n'
        )
        self.assertIsNone(report.error)
        self.assertEqual(["a"], [r.name for r in report.results])

    def test_load_failures(self):
        cases = {
            "const (\n": "runner.compile",
            'import { gone } from "./x.ts";\n': "runner.discovery",
            'import { gone } from "./nowhere.ts";\n': "runner.discovery",
        }
        self.write("ts/x.ts", "export const here = 1;\n")
        for source, code in cases.items():
            with self.subTest(source=source):
                report = self.run_ts(TS_HEAD + source + 'test("a", () => {});\n')
                self.assertEqual(code, report.error.code)

    def test_a_broken_hook_is_incomplete(self):
        report = self.run_ts(
            'import { before, describe, test } from "node:test";\ntest("ok", () => {});\n'
            'describe("g", () => {\n  before(() => { throw new Error("boom"); });\n'
            '  test("inside", () => {});\n});\n'
        )
        self.assertEqual("runner.incomplete", report.error.code)

    def test_a_process_that_exits_part_way_does_not_count(self):
        report = self.run_ts(TS_HEAD + 'test("a", () => {});\ntest("b", () => process.exit(0));\n')
        self.assertIsNotNone(report.error)


class PhpOutputTest(unittest.TestCase):
    def code(self, output: str, exit_code: int) -> str | None:
        return guide.php_report(output, exit_code)[1]

    def test_complete_runs(self):
        green = f"  ok    a\n\n{guide.PHP_COMPLETE}\n"
        self.assertIsNone(self.code(green, 0))
        self.assertIsNone(self.code("  ok    a\n  FAIL  b\n        no\n\n1 failed\n", 1))

    def test_partial_and_broken_runs(self):
        self.assertEqual("runner.incomplete", self.code("  ok    a\n", 0))  # exit() mid-test
        self.assertEqual("runner.compile", self.code("  ok    a\nFatal error: x\n", 255))
        self.assertEqual("runner.compile", self.code("Parse error: syntax error\n", 255))
        self.assertEqual("runner.incomplete", self.code("  FAIL  b\n\n2 failed\n", 1))
        self.assertEqual("runner.discovery", self.code(f"\n{guide.PHP_COMPLETE}\n", 0))


class RustOutputTest(unittest.TestCase):
    RED = (
        "running 0 tests\n\ntest result: ok. 0 passed\n\nrunning 3 tests\n"
        "test a ... ok\ntest b - should panic ... FAILED\ntest c ... ignored, later\n\n"
        "test result: FAILED. 1 passed; 1 failed; 1 ignored\n"
    )

    def test_a_complete_run_leaves_out_ignored_tests(self):
        found, error = guide.rust_report(self.RED, 101)
        self.assertIsNone(error)
        self.assertEqual([("a", True), ("b", False)], [(r.name, r.passed) for r in found])

    def test_broken_runs(self):
        cases = {
            "error[E0425]: x\nerror: could not compile `y`\n": "runner.compile",
            "error: failed to parse manifest\n": "runner.discovery",
            "running 2 tests\ntest a ... ok\n": "runner.incomplete",  # the binary crashed
        }
        for output, code in cases.items():
            with self.subTest(code=code):
                self.assertEqual(code, guide.rust_report(output, 101)[1])


class RecordingTest(CourseCase):
    """What a run is allowed to write into the learner's progress."""

    def check(self, exercise: Exercise, report: RunReport, progress: Progress) -> guide.Run:
        with mock.patch.object(guide, "run_tests", return_value=report):
            return guide.check_step(exercise, "python", progress)

    def test_a_runner_error_records_nothing_even_with_partial_successes(self):
        passing = [TestResult("a", True), TestResult("b", False)]
        for code in guide.RUNNER_MESSAGES:
            for kind in ("check", "tests-first"):
                with self.subTest(code=code, kind=kind):
                    progress = Progress(languages=["python"])
                    broken = RunReport(passing, "raw", 1, guide.runner_error(code))
                    run = self.check(step(kind=kind, tests=("a",)), broken, progress)
                    self.assertFalse(run.complete)
                    self.assertEqual(
                        (set(), set(), None), (progress.done, progress.seen_red, progress.at)
                    )
                    self.assertFalse(guide.PROGRESS_FILE.exists())
                    self.assertIn(guide.runner_error(code).label, run.text)
                    self.assertEqual("raw", run.output)

    def test_later_steps_failing_tests_do_not_block_this_one(self):
        progress = Progress(languages=["python"])
        report = RunReport([TestResult("now", True), TestResult("later", False)], "", 1)
        self.assertTrue(self.check(step(tests=("now",)), report, progress).complete)
        self.assertEqual("03.1:python", progress.at)

    def test_done_stays_done_when_it_fails_now_and_says_so(self):
        exercise = step()
        progress = Progress(languages=["python"], done={"03.1:python"}, at="03.1:python")
        run = self.check(exercise, results(a=False), progress)
        self.assertIn("03.1:python", progress.done)
        state = guide.panel_state(exercise, "python", progress, [exercise], run, False)
        self.assertEqual((True, "failing"), (state["step"]["done"], state["step"]["check_status"]))
        self.assertEqual("bad", state["results"]["tone"])
        self.assertIn("isn't passing now", state["step"]["next"])
        self.assertIn("Recorded as done", guide.finished(exercise, None, "failing"))

    def test_done_with_an_unavailable_runner(self):
        exercise = step()
        progress = Progress(languages=["python"], done={"03.1:python"})
        broken = RunReport([TestResult("a", True)], "", 1, guide.runner_error("runner.compile"))
        run = self.check(exercise, broken, progress)
        state = guide.panel_state(exercise, "python", progress, [exercise], run, False)
        self.assertEqual("ready", state["status"])
        self.assertEqual("unavailable", state["step"]["check_status"])
        self.assertEqual({"code": "runner.compile", "stage": "compile"}, state["error"])
        self.assertEqual(([], False), (state["results"]["tests"], state["results"]["ran"]))
        self.assertTrue(state["step"]["done"])

    def test_check_status_values(self):
        progress = Progress(languages=["python"])

        def status(kind, report):
            exercise = step(kind=kind)
            run = report and self.check(exercise, report, progress)
            state = guide.panel_state(exercise, "python", progress, [exercise], run, False)
            return state["step"]["check_status"]

        self.assertEqual("testing", status("check", None))
        self.assertEqual("reading", status("read", results(a=False)))
        self.assertEqual("failing", status("check", results(a=False)))
        self.assertEqual("passing", status("check", results(a=True)))

    def test_learner_written_groups_say_there_are_no_tests_yet(self):
        exercise = step(kind="tests-first", tests=("consume",), learner_tests=True, min_tests=3)
        run = self.check(exercise, results(other=True), Progress(languages=["python"]))
        self.assertFalse(run.complete)
        self.assertIn("No tests for this step yet", run.text)


class NextFlowTest(CourseCase):
    steps = (
        step(kind="read", checklist=("Read",)),
        step(number=2, title="Second", kind="confirm", checklist=("Tidy",)),
        step(number=3, title="Third"),
    )

    def drive(self, progress, keys, report):
        published = []
        output = io.StringIO()
        with (
            mock.patch.object(guide, "ensure_ready", return_value=True),
            mock.patch.object(guide, "publish", side_effect=published.append),
            mock.patch.object(guide, "watched_files", return_value={}),
            mock.patch.object(guide, "wait_until_quiet", return_value={}),
            mock.patch.object(guide, "run_tests", return_value=report),
            mock.patch.object(guide, "read_key", side_effect=[*keys, "q"]),
            redirect_stdout(output),
        ):
            guide.watch(list(self.steps), progress, open_files=False)
        return published, output.getvalue()

    def test_done_stays_with_its_feedback_until_next(self):
        for number in (1, 2):
            with self.subTest(step=number):
                done = {"03.1:python"} if number == 2 else set()
                progress = Progress(languages=["python"], done=done)
                published, text = self.drive(progress, ["d"], results(a=True))
                key = f"03.{number}:python"
                self.assertEqual(key, progress.at)
                self.assertEqual(key, Progress.load(guide.PROGRESS_FILE).at)
                last = [s for s in published if s["status"] == "ready"][-1]["step"]
                self.assertEqual((key, True), (last["key"], last["done"]))
                self.assertEqual("keeping state together", last["learned"])
                self.assertIn('click "Next step"', last["next"])
                self.assertEqual("Second" if number == 1 else "Third", last["next_up"]["title"])
                self.assertIn("You practised: keeping state together", text)
                self.assertIn("Press n, then Enter", text)
                self.assertIn("Your place is saved", text)

    def test_next_moves_on_and_resume_returns_to_the_finished_step(self):
        progress = Progress(languages=["python"])
        self.drive(progress, ["d"], results(a=False))
        resumed, text = self.drive(Progress.load(guide.PROGRESS_FILE), [], results(a=False))
        self.assertIn("Press n, then Enter", text)
        self.assertEqual("reading", resumed[-2]["step"]["check_status"])
        self.assertEqual("quiet", resumed[-2]["results"]["tone"])
        moved = Progress.load(guide.PROGRESS_FILE)
        published, _ = self.drive(moved, ["n"], results(a=False))
        self.assertEqual("03.2:python", published[-2]["step"]["key"])

    def test_a_confirm_step_with_failing_or_unavailable_tests_is_not_done(self):
        broken = RunReport([TestResult("a", True)], "", 1, guide.runner_error("runner.timeout"))
        for report in (results(a=False), broken):
            progress = Progress(languages=["python"], done={"03.1:python"})
            published, _ = self.drive(progress, ["d"], report)
            self.assertEqual({"03.1:python"}, progress.done)
            self.assertNotEqual("passing", published[-2]["step"]["check_status"])

    def test_the_done_command_pins_the_step_and_next_moves(self):
        guide.Progress(languages=["python"]).save(guide.PROGRESS_FILE)
        output = io.StringIO()
        with (
            mock.patch.object(guide, "load_exercises", return_value=list(self.steps)),
            mock.patch.object(guide, "ensure_ready", return_value=True),
            redirect_stdout(output),
        ):
            self.assertEqual(0, guide.main(["done"]))
            self.assertEqual("03.1:python", Progress.load(guide.PROGRESS_FILE).at)
            self.assertEqual(0, guide.main(["next"]))
        self.assertEqual("03.2:python", Progress.load(guide.PROGRESS_FILE).at)
        self.assertIn("./scripts/guide next", output.getvalue())

    def test_read_confirmation_does_not_overwrite_a_runner_error(self):
        broken = RunReport([], "missing", None, guide.runner_error("runner.missing"))
        progress = Progress(languages=["python"])
        published, _ = self.drive(progress, ["d"], broken)
        self.assertEqual(set(), progress.done)
        self.assertEqual("unavailable", published[-2]["step"]["check_status"])
        self.assertFalse(published[-2]["step"]["done"])

    def test_hints_and_completion_belong_to_one_language(self):
        progress = Progress(languages=["python", "ts"], done={"03.1:python"})
        exercise = self.steps[0]
        with redirect_stdout(io.StringIO()):
            guide.show_hint(exercise, "python", progress)
        for language, shown, done in (("python", ["one"], True), ("ts", [], False)):
            state = guide.panel_state(exercise, language, progress, [exercise], None, False)
            self.assertEqual(shown, state["hints"]["shown"])
            self.assertEqual(done, state["step"]["done"])
            self.assertEqual(f"03.1:{language}", state["step"]["key"])


class JourneyTest(CourseCase):
    def test_it_counts_each_guided_lesson_in_the_chosen_languages(self):
        (self.root / "lessons" / "04-material").mkdir()
        (self.root / "lessons" / "06-unguided").mkdir()
        exercises = [
            step(purpose="Keep state together."),
            step(lesson="04-material", lesson_title="Material"),
        ]
        progress = Progress(languages=["python", "ts"], done={"03.1:python", "03.1:rust"})
        journey = guide.journey(exercises, progress, LESSON)
        self.assertEqual((2, 3), (journey["guided_lessons"], journey["total_lessons"]))
        self.assertEqual(
            {
                "number": 3,
                "title": "Spool",
                "purpose": "Keep state together.",
                "done": 1,
                "total": 2,
                "active": True,
            },
            journey["lessons"][0],
        )
        self.assertEqual(
            (None, False), (journey["lessons"][1]["purpose"], journey["lessons"][1]["active"])
        )
        state = guide.panel_state(exercises[0], "python", progress, exercises, None, False)
        self.assertEqual("Keep state together.", state["step"]["purpose"])
        self.assertEqual("TypeScript", state["step"]["next_up"]["language"])
        self.assertIsNone(
            guide.panel_state(exercises[1], "ts", progress, exercises, None, False)["step"][
                "next_up"
            ]
        )
        self.assertIn("2 of the course's 3 lessons", guide.all_done_message(exercises))

    def test_all_done_state_keeps_the_journey(self):
        progress = Progress(languages=["python"], done={"03.1:python"})
        with (
            mock.patch.object(guide, "ensure_ready", return_value=True),
            redirect_stdout(io.StringIO()),
        ):
            guide.watch([step()], progress)
        state = json.loads(guide.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual("all-done", state["status"])
        self.assertEqual(1, state["journey"]["lessons"][0]["done"])


class SchemaAndVerifyTest(CourseCase):
    def toml(self, extra: str, tests_file: str = "python/test_x.py") -> None:
        self.write("python/x.py", "")
        self.write(
            "python/test_x.py", PY_HEAD + "    def test_material(self):\n        self.fail()\n"
        )
        self.write(
            "guide.toml",
            'title = "T"\npurpose = " Why. "\n[files]\n'
            f'python = {{ edit = "python/x.py", tests = "{tests_file}" }}\n'
            f'[[exercise]]\ntitle = "A"\ntask = "B"\n{extra}\n',
        )

    def verify(self, structure=True) -> tuple[int, str]:
        output = io.StringIO()
        with redirect_stdout(output):
            code = guide.verify(guide.load_exercises(self.root), structure)
        return code, output.getvalue()

    def test_a_selector_typo_still_fails(self):
        self.toml('kind = "tests-first"\ntests = ["consme"]')
        code, text = self.verify()
        self.assertEqual(1, code)
        self.assertIn("no test matches 'consme'", text)

    def test_only_an_explicit_learner_group_may_have_no_tests_yet(self):
        self.toml('kind = "tests-first"\ntests = ["consume"]\nlearner_tests = true')
        self.assertEqual(0, self.verify()[0])
        self.assertEqual(1, self.verify(structure=False)[0])
        self.assertEqual("Why.", guide.load_exercises(self.root)[0].purpose)

    def test_the_flag_does_not_excuse_a_runner_error_or_a_bad_path(self):
        flag = 'kind = "tests-first"\ntests = ["consume"]\nlearner_tests = true'
        self.toml(flag, tests_file="python/test_gone.py")
        self.assertIn("tests file is missing", self.verify()[1])
        self.toml(flag, tests_file="../../outside.py")
        self.assertEqual(1, self.verify()[0])
        self.toml(flag)
        self.write("python/test_x.py", "def broken(:\n")
        self.assertIn("[runner.compile / compile]", self.verify()[1])

    def test_invalid_steps_are_refused(self):
        for extra in (
            'kind = "chek"',
            "tests = []",
            'tests = ""',
            'tests = "consume"',
            'tests = [" "]',
            'exclude = [""]',
            "min_tests = 0",
            "min_tests = true",
            'learner_tests = "yes"',
            "learner_tests = true",
            'tests = ["a"]\nlearner_tests = true',
            'kind = "tests-first"\nlearner_tests = true',
        ):
            with self.subTest(extra=extra):
                self.toml(extra)
                with self.assertRaises(ValueError):
                    guide.load_exercises(self.root)

    def test_a_bad_guide_file_is_reported_with_a_code(self):
        self.toml('kind = "chek"')
        errors = io.StringIO()
        with mock.patch("sys.stderr", errors), mock.patch.dict(os.environ, {}):
            self.assertEqual(1, guide.main(["status"]))
        self.assertIn("[lesson.config / startup]", errors.getvalue())


class MalformedReportTest(unittest.TestCase):
    def test_python_report_rejects_wrong_shapes(self):
        cases = [
            None,
            [],
            {},
            {"tests": [], "load_errors": [None], "setup_errors": []},
            {"tests": [{}], "load_errors": [], "setup_errors": []},
        ]
        for data in cases:
            with self.subTest(data=data):
                self.assertEqual(
                    ([], "runner.incomplete"), guide.python_report(json.dumps(data), 0)
                )

    def test_node_report_rejects_wrong_shapes(self):
        for text in ("null", "[]", "{}", "true", '{}\n{"done":true}', 'null\n{"done":true}'):
            with self.subTest(text=text):
                self.assertEqual(([], "runner.incomplete"), guide.ts_report(text, "", 0, []))

    def test_errors_name_the_failing_boundary(self):
        for code, stage in (
            ("missing", "spawn"),
            ("timeout", "execute"),
            ("compile", "compile"),
            ("discovery", "discover"),
            ("incomplete", "report"),
        ):
            self.assertEqual(stage, guide.runner_error("runner." + code).stage)


if __name__ == "__main__":
    unittest.main()
