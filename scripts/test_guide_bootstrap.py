"""Exercise startup through the public CLI, using only disposable course roots."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import guide


class StartupCLITest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for name in ("guide", "guide.py"):
            shutil.copyfile(guide.ROOT / "scripts" / name, self.scripts / name)
        self.progress = self.root / ".guide-progress.json"
        self.state = self.root / ".guide-state.json"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.environment = {
            **os.environ,
            "PATH": str(self.bin),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def invoke(self, *arguments, prefix=None):
        return subprocess.run(
            [*(prefix or [sys.executable]), str(self.scripts / "guide.py"), *arguments],
            cwd=self.bin,  # Resolving progress must not depend on the caller's directory.
            env=self.environment,
            input="",
            capture_output=True,
            encoding="utf-8",
            timeout=15,
            check=False,
        )

    def assert_problem(self, result, code, stage="startup"):
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        state = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual("problems", state["status"])
        self.assertEqual({"code": code, "stage": stage}, state["error"])
        self.assertIn(f"[{code} / {stage}]", result.stderr)
        self.assertTrue(state["problems"])
        for message in state["problems"]:
            self.assertIsInstance(message, str)
            self.assertIn(message, result.stderr)
        return state

    def test_help_needs_neither_readable_progress_nor_lesson_manifests(self):
        self.progress.write_bytes(b"{broken")
        manifest = self.root / "lessons" / "01-example" / "guide.toml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("[broken", encoding="utf-8")
        for command in ("help", "-h", "--help"):
            with self.subTest(command=command):
                result = self.invoke(command)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertIn("Usage:", result.stdout)
                self.assertEqual(b"{broken", self.progress.read_bytes())
                self.assertFalse(self.state.exists())

    def test_damaged_progress_is_preserved_for_every_progress_command(self):
        damaged = b'{"languages": ["python"], "done": ['
        self.progress.write_bytes(damaged)
        for command in (
            (),
            ("watch",),
            ("start", "python"),
            ("status",),
            ("hint",),
            ("done",),
            ("next",),
            ("back",),
            ("check",),
        ):
            with self.subTest(command=command):
                state = self.assert_problem(self.invoke(*command), "progress.load")
                self.assertIn("backup", state["problems"][0])
                self.assertIn("left unchanged", state["problems"][0])
                self.assertIn(str(self.progress), state["problems"][0])
                self.assertEqual(damaged, self.progress.read_bytes())
                self.assertFalse((self.root / ".vscode").exists())

    def test_valid_json_with_invalid_progress_fields_reports_recovery(self):
        values = [
            None,
            [],
            {"languages": "python"},
            {"languages": ["unknown"]},
            {"done": [None]},
            {"seen_red": {}},
            {"hints": []},
            {"hints": {"01.1:python": -1}},
            {"hints": {"01.1:python": True}},
            {"at": []},
        ]
        for value in values:
            with self.subTest(value=value):
                contents = json.dumps(value).encode("utf-8")
                self.progress.write_bytes(contents)
                self.assert_problem(self.invoke("status"), "progress.load")
                self.assertEqual(contents, self.progress.read_bytes())

    def test_non_utf8_progress_reports_recovery(self):
        self.progress.write_bytes(b"\xff\xfe")
        self.assert_problem(self.invoke("status"), "progress.load")
        self.assertEqual(b"\xff\xfe", self.progress.read_bytes())

    def test_unreadable_progress_reports_recovery(self):
        self.progress.mkdir()  # A directory is unreadable as progress even under root.
        self.assert_problem(self.invoke("status"), "progress.load")
        self.assertTrue(self.progress.is_dir())

    def test_doctor_still_checks_setup_with_damaged_progress(self):
        self.progress.write_bytes(b"{broken")
        result = self.invoke("doctor")
        self.assert_problem(result, "progress.load")
        self.assertIn("PHP isn't installed", result.stderr)
        self.assertIn("Node.js isn't installed", result.stderr)
        self.assertEqual(b"{broken", self.progress.read_bytes())

    def test_missing_toolchains_have_the_same_terminal_and_state_identity(self):
        self.progress.write_text('{"languages": ["php"]}', encoding="utf-8")
        for command in ("doctor", "check", "hint", "done"):
            with self.subTest(command=command):
                state = self.assert_problem(self.invoke(command), "toolchain.check")
                self.assertIn("PHP isn't installed", state["problems"][0])

    @unittest.skipUnless(os.name == "posix", "POSIX guide process ownership")
    def test_second_terminal_diagnostics_preserve_the_running_guide_and_its_guard(self):
        owner = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(owner.wait)
        self.addCleanup(owner.terminate)
        running = json.dumps(
            {"version": 1, "status": "ready", "pids": [owner.pid], "step": {"title": "Reading"}}
        ).encode()
        self.state.write_bytes(running)
        self.progress.write_text('{"languages": ["php"]}', encoding="utf-8")

        result = self.invoke("doctor")
        self.assertEqual(1, result.returncode)
        self.assertIn("[toolchain.check / startup]", result.stderr)
        self.assertEqual(running, self.state.read_bytes())

        self.progress.write_bytes(b"{broken")
        result = self.invoke("status")
        self.assertIn("[progress.load / startup]", result.stderr)
        self.assertEqual(running, self.state.read_bytes())
        self.assertEqual(b"{broken", self.progress.read_bytes())

        self.progress.write_text('{"languages": ["php"]}', encoding="utf-8")
        result = self.invoke("watch")
        self.assertEqual(1, result.returncode)
        self.assertIn("already running", result.stdout)
        self.assertEqual(running, self.state.read_bytes())

    @unittest.skipUnless(os.name == "posix", "POSIX watch startup")
    def test_watch_keeps_toolchain_problems_instead_of_publishing_stopped(self):
        self.progress.write_text('{"languages": ["php"]}', encoding="utf-8")
        state = self.assert_problem(self.invoke(), "toolchain.check")
        self.assertIn("PHP isn't installed", state["problems"][0])

    def test_start_doctor_and_status_remain_usable_without_watch_support(self):
        result = self.invoke("start", "python")
        self.assertEqual(0, result.returncode, result.stderr)
        saved = self.progress.read_bytes()
        for command in ("doctor", "status"):
            with self.subTest(command=command):
                result = self.invoke(command)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual(saved, self.progress.read_bytes())

    def test_unsupported_watch_fails_before_any_setup_or_test_execution(self):
        # Run the public entry point with only the platform probe substituted.
        # This also exercises the native Windows path when the suite runs there.
        prefix = [
            sys.executable,
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]); import guide; "
                "guide.interactive_supported = lambda: False; "
                "sys.exit(guide.main([]))"
            ),
            str(self.scripts),
        ]
        result = subprocess.run(
            prefix,
            cwd=self.bin,
            env=self.environment,
            input="",
            capture_output=True,
            encoding="utf-8",
            timeout=15,
            check=False,
        )
        state = self.assert_problem(result, "platform.unsupported")
        self.assertIn("WSL", state["problems"][0])
        self.assertFalse(self.progress.exists())

    @unittest.skipUnless(os.name == "nt", "native Windows refusal")
    def test_native_windows_watch_refuses_without_a_platform_mock(self):
        self.assert_problem(self.invoke(), "platform.unsupported")

    def test_old_python_guard_runs_before_tomllib_import(self):
        prefix = [
            sys.executable,
            "-c",
            (
                "import sys, runpy; sys.version_info = (3, 10, 0); "
                "sys.modules['tomllib'] = None; runpy.run_path(sys.argv[1], run_name='__main__')"
            ),
        ]
        self.progress.write_bytes(b"do not read or overwrite")
        self.assert_problem(self.invoke(prefix=prefix), "runtime.python", "bootstrap")
        self.assertEqual(b"do not read or overwrite", self.progress.read_bytes())

        original = b'{"version":1,"status":"ready","pids":[123]}'
        self.state.write_bytes(original)
        retry = self.invoke(prefix=prefix)
        self.assertIn("[runtime.python / bootstrap]", retry.stderr)
        self.assertEqual(original, self.state.read_bytes())

    @unittest.skipUnless(os.name == "posix", "POSIX shell launcher")
    def test_wrapper_reports_missing_and_old_python_without_tracebacks(self):
        shell = shutil.which("sh")
        self.assertIsNotNone(shell)
        for command in ("dirname", "mv", "rm"):
            (self.bin / command).symlink_to(shutil.which(command))
        for old_python in (False, True):
            with self.subTest(old_python=old_python):
                if old_python:
                    python = self.bin / "python3"
                    python.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
                    python.chmod(0o755)
                result = subprocess.run(
                    [shell, str(self.scripts / "guide"), "help"],
                    cwd=self.bin,
                    env=self.environment,
                    capture_output=True,
                    encoding="utf-8",
                    timeout=15,
                    check=False,
                )
                self.assert_problem(result, "runtime.python", "bootstrap")
                self.assertFalse(self.progress.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX shell launcher")
    def test_wrapper_passes_arguments_from_another_working_directory(self):
        (self.bin / "python3").symlink_to(sys.executable)
        (self.bin / "dirname").symlink_to(shutil.which("dirname"))
        result = subprocess.run(
            [shutil.which("sh"), str(self.scripts / "guide"), "help"],
            cwd=self.bin,
            env=self.environment,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Usage:", result.stdout)


class ProgressSaveTest(unittest.TestCase):
    def test_failed_replace_preserves_saved_progress_and_removes_temporary_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "progress.json"
            path.write_bytes(b"original saved progress")
            with (
                mock.patch.object(Path, "replace", side_effect=OSError("interrupted")),
                self.assertRaises(OSError),
            ):
                guide.Progress(languages=["python"]).save(path)
            self.assertEqual(b"original saved progress", path.read_bytes())
            self.assertEqual([path], list(path.parent.iterdir()))


if __name__ == "__main__":
    unittest.main()
