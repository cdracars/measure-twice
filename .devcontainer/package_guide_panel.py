#!/usr/bin/env python3
"""Package extensions/guide-panel into a VS Code .vsix using only Python's stdlib."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

SKIP_DIRS = frozenset({"test", "__pycache__", ".git", "node_modules"})
MIME_TYPES = {
    ".js": "application/javascript",
    ".json": "application/json",
    ".md": "text/markdown",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".vsixmanifest": "text/xml",
}
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)


class PackagingError(Exception):
    """Raised when the extension directory cannot be packaged into a valid VSIX."""


def collect_files(source_dir: Path) -> list[tuple[str, Path]]:
    if not source_dir.is_dir():
        raise PackagingError(f"Extension directory not found: {source_dir}")
    files: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(source_dir):
        dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS)
        cur = Path(dirpath)
        for name in sorted(filenames):
            if name == ".DS_Store" or name.endswith((".vsix", ".pyc")):
                continue
            path = cur / name
            if path.is_file():
                files.append((path.relative_to(source_dir).as_posix(), path))
    return sorted(files, key=lambda item: item[0])


def inspect_extension(source_dir: Path) -> tuple[dict[str, object], list[tuple[str, Path]], str]:
    manifest_path = source_dir / "package.json"
    if not manifest_path.is_file():
        raise PackagingError(f"Missing manifest: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackagingError(f"Invalid {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise PackagingError(f"{manifest_path} must be a JSON object.")

    for field in ("publisher", "name", "version"):
        if not isinstance(manifest.get(field), str) or not str(manifest[field]).strip():
            raise PackagingError(f"package.json missing string field '{field}'.")
    engines = manifest.get("engines")
    if not isinstance(engines, dict) or not isinstance(engines.get("vscode"), str):
        raise PackagingError("package.json missing 'engines.vscode'.")
    main_entry = manifest.get("main")
    if isinstance(main_entry, str) and not (source_dir / main_entry).is_file():
        raise PackagingError(f"package.json 'main' target not found: {main_entry}")

    files = collect_files(source_dir)
    digest = hashlib.sha256()
    for rel, path in files:
        data = path.read_bytes()
        digest.update(f"{rel}\0{len(data)}\0".encode() + data + b"\0")
    return manifest, files, digest.hexdigest()


def render_content_types(files: list[tuple[str, Path]]) -> str:
    types = {".json": MIME_TYPES[".json"], ".vsixmanifest": MIME_TYPES[".vsixmanifest"]}
    for rel, _ in files:
        ext = Path(rel).suffix.lower()
        if ext and ext not in types:
            guessed, _ = mimetypes.guess_type(f"x{ext}")
            types[ext] = MIME_TYPES.get(ext, guessed or "application/octet-stream")
    rows = "\n".join(
        f"  <Default Extension={quoteattr(ext)} ContentType={quoteattr(ct)} />"
        for ext, ct in sorted(types.items())
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        f"{rows}\n"
        "</Types>\n"
    )


def render_vsix_manifest(manifest: dict[str, object]) -> str:
    name = str(manifest["name"]).strip()
    publisher = str(manifest["publisher"]).strip()
    version = str(manifest["version"]).strip()
    display = str(manifest.get("displayName") or name)
    description = str(manifest.get("description") or "")
    engines = manifest["engines"]
    assert isinstance(engines, dict)
    engine = str(engines["vscode"]).strip()
    raw_kind = manifest.get("extensionKind")
    kind = ",".join(raw_kind) if isinstance(raw_kind, list) else str(raw_kind or "")

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<PackageManifest Version="2.0.0" '
        'xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" '
        'xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">\n'
        "  <Metadata>\n"
        f'    <Identity Language="en-US" Id={quoteattr(name)} '
        f"Version={quoteattr(version)} Publisher={quoteattr(publisher)} />\n"
        f"    <DisplayName>{escape(display)}</DisplayName>\n"
        f'    <Description xml:space="preserve">{escape(description)}</Description>\n'
        "    <GalleryFlags>Public</GalleryFlags>\n"
        "    <Properties>\n"
        '      <Property Id="Microsoft.VisualStudio.Code.Engine" '
        f"Value={quoteattr(engine)} />\n"
        '      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" '
        f"Value={quoteattr(kind)} />\n"
        "    </Properties>\n"
        "  </Metadata>\n"
        "  <Installation>\n"
        '    <InstallationTarget Id="Microsoft.VisualStudio.Code" />\n'
        "  </Installation>\n"
        "  <Dependencies />\n"
        "  <Assets>\n"
        '    <Asset Type="Microsoft.VisualStudio.Code.Manifest" '
        'Path="extension/package.json" Addressable="true" />\n'
        "  </Assets>\n"
        "</PackageManifest>\n"
    )


def _write_zip_entry(archive: zipfile.ZipFile, arcname: str, data: bytes) -> None:
    info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def build_vsix(source_dir: Path, output_path: Path) -> tuple[str, str, str]:
    """Build an atomic, deterministic .vsix and return (extension_id, version, fingerprint)."""
    manifest, files, fingerprint = inspect_extension(source_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".panel-", suffix=".vsix.tmp", dir=str(output_path.parent)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        content_types = render_content_types(files).encode("utf-8")
        vsix_manifest = render_vsix_manifest(manifest).encode("utf-8")
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            _write_zip_entry(archive, "[Content_Types].xml", content_types)
            _write_zip_entry(archive, "extension.vsixmanifest", vsix_manifest)
            for rel, path in files:
                _write_zip_entry(archive, f"extension/{rel}", path.read_bytes())
        os.replace(tmp_path, output_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    ext_id = f"{manifest['publisher']}.{manifest['name']}"
    return ext_id, str(manifest["version"]), fingerprint


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        if len(args) == 2 and args[0] == "--inspect":
            manifest, _, fingerprint = inspect_extension(Path(args[1]))
            print(f"{manifest['publisher']}.{manifest['name']} {manifest['version']} {fingerprint}")
            return 0
        if len(args) == 2:
            ext_id, version, fingerprint = build_vsix(Path(args[0]), Path(args[1]))
            print(f"{ext_id} {version} {fingerprint}")
            return 0
    except (PackagingError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        "usage: package_guide_panel.py [--inspect <ext_dir> | <ext_dir> <out.vsix>]",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
