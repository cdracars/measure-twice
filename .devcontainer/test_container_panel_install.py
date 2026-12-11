"""Disposable tests for dev container guide-panel VSIX packaging and installation.

Installer and post-create tests use temp directories and a labeled mock VS Code
CLI (no live Codespace or system-level installation).
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

DEVCONTAINER_DIR = Path(__file__).resolve().parent
REPO_ROOT = DEVCONTAINER_DIR.parent
EXTENSION_DIR = REPO_ROOT / "extensions" / "guide-panel"
PACKAGER = DEVCONTAINER_DIR / "package_guide_panel.py"
INSTALLER = DEVCONTAINER_DIR / "install-guide-panel.sh"
POST_CREATE = DEVCONTAINER_DIR / "post-create.sh"
DEVCONTAINER_JSON = DEVCONTAINER_DIR / "devcontainer.json"

if str(DEVCONTAINER_DIR) not in sys.path:
    sys.path.insert(0, str(DEVCONTAINER_DIR))

import package_guide_panel

POSIX_ONLY = unittest.skipUnless(
    os.name == "posix",
    "Shell lifecycle tests run under POSIX bash (Linux/WSL/macOS).",
)

MOCK_VSCODE_CLI = """#!/usr/bin/env python3
import json
import os
import sys
import zipfile
from pathlib import Path

state = Path(os.environ["MOCK_VSCODE_STATE_DIR"])
reg = state / "registered.txt"
log = state / "calls.log"
mode = os.environ.get("MOCK_VSCODE_MODE", "ok")

log.parent.mkdir(parents=True, exist_ok=True)
with log.open("a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\\n")

args = sys.argv[1:]
if "--list-extensions" in args:
    if reg.exists():
        print(reg.read_text(encoding="utf-8"), end="")
    raise SystemExit(0)

if "--install-extension" in args:
    vsix = Path(args[args.index("--install-extension") + 1])
    with zipfile.ZipFile(vsix, "r") as archive:
        names = set(archive.namelist())
        if "[Content_Types].xml" not in names or "extension.vsixmanifest" not in names:
            raise SystemExit(3)
        pkg = json.loads(archive.read("extension/package.json").decode("utf-8"))
        spec = f"{pkg['publisher']}.{pkg['name']}@{pkg['version']}"
    if mode == "install-fail":
        print("mock cli: simulated install failure", file=sys.stderr)
        raise SystemExit(1)
    if mode == "silent-no-register":
        raise SystemExit(0)
    reg.write_text(spec + "\\n", encoding="utf-8")
    print(f"Installed {spec}")
    raise SystemExit(0)

raise SystemExit(9)
"""


def write_executable(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class PackageGuidePanelTest(unittest.TestCase):
    def test_packages_real_extension_into_valid_deterministic_vsix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            vsix_one = tmp_path / "one.vsix"
            vsix_two = tmp_path / "two.vsix"

            ext_id, version, fp_one = package_guide_panel.build_vsix(EXTENSION_DIR, vsix_one)
            _, _, fp_two = package_guide_panel.build_vsix(EXTENSION_DIR, vsix_two)

            self.assertEqual(ext_id, "measure-twice.guide-panel")
            self.assertEqual(fp_one, fp_two)
            self.assertEqual(vsix_one.read_bytes(), vsix_two.read_bytes())

            with zipfile.ZipFile(vsix_one, "r") as archive:
                self.assertIsNone(archive.testzip())
                names = set(archive.namelist())
                self.assertTrue(
                    {
                        "[Content_Types].xml",
                        "extension.vsixmanifest",
                        "extension/package.json",
                        "extension/extension.js",
                        "extension/render.js",
                        "extension/media/icon.svg",
                    }.issubset(names)
                )
                self.assertFalse(any(name.startswith("extension/test/") for name in names))

                ct_root = ET.fromstring(archive.read("[Content_Types].xml"))
                ct_ns = "{http://schemas.openxmlformats.org/package/2006/content-types}"
                mapped = {
                    el.attrib["Extension"]: el.attrib["ContentType"]
                    for el in ct_root.findall(f"{ct_ns}Default")
                }
                self.assertEqual(mapped["vsixmanifest"], "text/xml")
                self.assertEqual(mapped["json"], "application/json")
                self.assertEqual(mapped["js"], "application/javascript")
                self.assertEqual(mapped["svg"], "image/svg+xml")

                vm_root = ET.fromstring(archive.read("extension.vsixmanifest"))
                vm_ns = "{http://schemas.microsoft.com/developer/vsx-schema/2011}"
                identity = vm_root.find(f"{vm_ns}Metadata/{vm_ns}Identity")
                assert identity is not None
                self.assertEqual(identity.attrib["Publisher"], "measure-twice")
                self.assertEqual(identity.attrib["Id"], "guide-panel")
                self.assertEqual(identity.attrib["Version"], version)
                asset = vm_root.find(f"{vm_ns}Assets/{vm_ns}Asset")
                assert asset is not None
                self.assertEqual(asset.attrib["Path"], "extension/package.json")

    def test_rejects_broken_manifest_without_leaving_partial_vsix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_ext = tmp_path / "bad-ext"
            bad_ext.mkdir()
            (bad_ext / "package.json").write_text(
                json.dumps(
                    {
                        "name": "guide-panel",
                        "publisher": "measure-twice",
                        "version": "0.1.0",
                        "engines": {"vscode": "^1.90.0"},
                        "main": "./missing.js",
                    }
                ),
                encoding="utf-8",
            )
            out_vsix = tmp_path / "out.vsix"
            with self.assertRaises(package_guide_panel.PackagingError):
                package_guide_panel.build_vsix(bad_ext, out_vsix)
            self.assertFalse(out_vsix.exists())
            self.assertEqual(list(tmp_path.glob("*.tmp")), [])


class DevcontainerConfigTest(unittest.TestCase):
    def test_devcontainer_json_keeps_four_toolchains_and_post_attach_install(self) -> None:
        config = json.loads(DEVCONTAINER_JSON.read_text(encoding="utf-8"))
        self.assertIn("php", config["image"])
        features = config["features"]
        for tool in ("python", "node", "rust"):
            self.assertTrue(any(tool in key for key in features), f"missing {tool} feature")
        self.assertEqual(config["postCreateCommand"], "bash .devcontainer/post-create.sh")
        self.assertEqual(config["postAttachCommand"], "bash .devcontainer/install-guide-panel.sh")
        self.assertEqual(config["waitFor"], "postCreateCommand")

    def test_shell_scripts_use_lf_and_avoid_cp_or_extensions_json_edits(self) -> None:
        for script in (POST_CREATE, INSTALLER):
            raw = script.read_bytes()
            self.assertNotIn(b"\r", raw, f"{script.name} must use LF line endings.")
            text = raw.decode("utf-8")
            self.assertNotIn("cp -r extensions/guide-panel", text)
            self.assertNotIn("extensions.json", text)

    @POSIX_ONLY
    def test_shell_scripts_pass_bash_syntax_check(self) -> None:
        for script in (POST_CREATE, INSTALLER):
            done = subprocess.run(
                ["bash", "-n", str(script)], capture_output=True, text=True, check=False
            )
            self.assertEqual(done.returncode, 0, f"bash -n failed for {script.name}: {done.stderr}")


@POSIX_ONLY
class InstallGuidePanelMockCliTest(unittest.TestCase):
    """Tests install-guide-panel.sh against a labeled mock VS Code CLI."""

    def _setup(self, root: Path, *, mode: str = "ok") -> tuple[Path, dict[str, str], Path]:
        repo = root / "repo"
        shutil.copytree(EXTENSION_DIR, repo / "extensions" / "guide-panel")
        (repo / ".devcontainer").mkdir(parents=True)
        shutil.copy2(PACKAGER, repo / ".devcontainer" / "package_guide_panel.py")
        shutil.copy2(INSTALLER, repo / ".devcontainer" / "install-guide-panel.sh")
        home = root / "home"
        home.mkdir()
        state = root / "mock-state"
        state.mkdir()
        env = {
            "HOME": str(home),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
            "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
            "MEASURE_TWICE_REPO_ROOT": str(repo),
            "MOCK_VSCODE_STATE_DIR": str(state),
            "MOCK_VSCODE_MODE": mode,
        }
        return repo, env, state

    def _run(self, repo: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(repo / ".devcontainer" / "install-guide-panel.sh"), *args],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_install_idempotent_reload_rebuild_source_change_and_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, env, state = self._setup(root)
            env["MEASURE_TWICE_VSCODE_CLI"] = str(write_executable(root / "code", MOCK_VSCODE_CLI))
            stamp = Path(env["XDG_STATE_HOME"]) / "measure-twice" / "guide-panel.stamp"

            def install_count() -> int:
                return sum(
                    "--install-extension" in line
                    for line in (state / "calls.log").read_text(encoding="utf-8").splitlines()
                )

            # Fresh install succeeds and leaves no .vsix in repo.
            first = self._run(repo, env)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("OK stage=verify", first.stdout)
            self.assertTrue(stamp.is_file())
            self.assertEqual(list(repo.rglob("*.vsix")), [])
            self.assertEqual(install_count(), 1)

            # Reload / reattach is idempotent (no second install).
            second = self._run(repo, env)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("already registered", second.stdout)
            self.assertEqual(install_count(), 1)

            # Simulated container rebuild (VS Code registry cleared) triggers reinstall.
            (state / "registered.txt").unlink()
            rebuilt = self._run(repo, env)
            self.assertEqual(rebuilt.returncode, 0, rebuilt.stderr)
            self.assertEqual(install_count(), 2)

            # Editing extension source updates fingerprint and triggers reinstall.
            ext_js = repo / "extensions" / "guide-panel" / "extension.js"
            ext_js.write_text(ext_js.read_text(encoding="utf-8") + "\n// bump\n", encoding="utf-8")
            updated = self._run(repo, env)
            self.assertEqual(updated.returncode, 0, updated.stderr)
            self.assertEqual(install_count(), 3)

            # --force reinstalls even when unchanged.
            forced = self._run(repo, env, "--force")
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertEqual(install_count(), 4)

    def test_cli_unavailable_reports_error_code_stage_and_retry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, env, _ = self._setup(root)
            result = self._run(repo, env)
            self.assertEqual(result.returncode, 20)
            self.assertIn("code=MT_PANEL_CLI_UNAVAILABLE stage=cli-discovery", result.stderr)
            self.assertIn("Retry: bash .devcontainer/install-guide-panel.sh", result.stderr)
            self.assertNotIn("OK stage=verify", result.stdout)

    def test_remote_cli_without_ipc_does_not_install_into_a_guessed_extension_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, env, _ = self._setup(root)
            server_bin = root / "vscode-server" / "bin" / "abc123" / "bin"
            write_executable(server_bin / "remote-cli" / "code", "#!/usr/bin/env bash\nexit 99\n")
            write_executable(server_bin / "code-server", MOCK_VSCODE_CLI)
            env["PATH"] = f"{server_bin / 'remote-cli'}:{env['PATH']}"

            result = self._run(repo, env)
            self.assertEqual(result.returncode, 20, result.stderr)
            self.assertIn("MT_PANEL_CLI_UNAVAILABLE", result.stderr)
            self.assertFalse((root / "mock-state" / "calls.log").exists())

    def test_install_failure_and_retry_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, env, _ = self._setup(root, mode="install-fail")
            env["MEASURE_TWICE_VSCODE_CLI"] = str(write_executable(root / "code", MOCK_VSCODE_CLI))
            stamp = Path(env["XDG_STATE_HOME"]) / "measure-twice" / "guide-panel.stamp"

            failed = self._run(repo, env)
            self.assertEqual(failed.returncode, 40)
            self.assertIn("code=MT_PANEL_INSTALL_FAILED stage=install", failed.stderr)
            self.assertIn("Retry: bash .devcontainer/install-guide-panel.sh", failed.stderr)
            self.assertFalse(stamp.exists())

            env["MOCK_VSCODE_MODE"] = "ok"
            retried = self._run(repo, env)
            self.assertEqual(retried.returncode, 0, retried.stderr)
            self.assertIn("OK stage=verify", retried.stdout)
            self.assertTrue(stamp.is_file())

    def test_refuses_to_claim_installed_when_cli_does_not_register(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, env, _ = self._setup(root, mode="silent-no-register")
            env["MEASURE_TWICE_VSCODE_CLI"] = str(write_executable(root / "code", MOCK_VSCODE_CLI))

            result = self._run(repo, env)
            self.assertEqual(result.returncode, 50)
            self.assertIn("code=MT_PANEL_VERIFY_FAILED stage=verify", result.stderr)
            self.assertNotIn("OK stage=verify", result.stdout)


@POSIX_ONLY
class PostCreateResilienceTest(unittest.TestCase):
    """Tests post-create.sh optional warmup resilience using mocked tools."""

    def test_optional_warmup_failures_do_not_block_setup_or_pretend_panel_installed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            (repo / ".devcontainer").mkdir(parents=True)
            shutil.copy2(POST_CREATE, repo / ".devcontainer" / "post-create.sh")
            home = root / "home"
            home.mkdir()
            fake_bin = root / "fake-bin"
            for tool in ("curl", "npm", "cargo"):
                write_executable(fake_bin / tool, "#!/usr/bin/env bash\nexit 1\n")

            notice = root / "first-run-notice.txt"
            env = {
                "HOME": str(home),
                "PATH": f"{fake_bin}:/usr/bin:/bin",
                "MEASURE_TWICE_REPO_ROOT": str(repo),
                "MEASURE_TWICE_NOTICE_FILE": str(notice),
                "MEASURE_TWICE_ALLOW_SUDO": "0",
            }

            result = subprocess.run(
                ["bash", str(repo / ".devcontainer" / "post-create.sh")],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            for stage in ("warmup-uv", "warmup-npm", "warmup-rust"):
                self.assertIn(f"code=MT_WARMUP_FAILED stage={stage}", result.stderr)
            self.assertNotIn("Everything is installed", result.stdout)
            self.assertNotIn("Open a terminal and run: ./scripts/guide", result.stdout)
            self.assertFalse((home / ".vscode-server").exists())
            self.assertFalse((home / ".vscode-remote").exists())

            notice_text = notice.read_text(encoding="utf-8")
            self.assertNotIn("Everything is installed", notice_text)
            self.assertIn("Measure Twice panel", notice_text)
            self.assertIn("bash .devcontainer/install-guide-panel.sh", notice_text)
            self.assertIn('quit the "Measure Twice guide" terminal', notice_text)
            self.assertIn("./scripts/guide", notice_text)


if __name__ == "__main__":
    unittest.main()
