#!/usr/bin/env bash
# Package and register extensions/guide-panel through VS Code's official CLI.
# Runs from devcontainer.json postAttachCommand (once VS Code has attached) or
# manually as a retry: bash .devcontainer/install-guide-panel.sh [--force]
set -euo pipefail

RETRY_CMD="bash .devcontainer/install-guide-panel.sh"

fail() {
  local code="$1" stage="$2" status="$3" message="$4"
  printf '[measure-twice] ERROR code=%s stage=%s: %s\n' "$code" "$stage" "$message" >&2
  printf '[measure-twice] Retry: %s\n' "$RETRY_CMD" >&2
  printf '[measure-twice] Terminal fallback: quit "Measure Twice guide" (q, then Enter) if running, then run ./scripts/guide\n' >&2
  exit "$status"
}

force=0
if [ "${1:-}" = "--force" ]; then
  force=1
elif [ "$#" -gt 0 ]; then
  fail "MT_PANEL_INVALID_ARG" "preflight" 2 "Unknown option: $1 (supported: --force)"
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="${MEASURE_TWICE_REPO_ROOT:-$(cd "$script_dir/.." && pwd)}"
extension_dir="$repo_root/extensions/guide-panel"
packager="$repo_root/.devcontainer/package_guide_panel.py"

command -v python3 >/dev/null 2>&1 || \
  fail "MT_PANEL_PYTHON_MISSING" "preflight" 12 "python3 is required to package the guide panel .vsix."
[ -f "$extension_dir/package.json" ] && [ -f "$packager" ] || \
  fail "MT_PANEL_SOURCE_MISSING" "preflight" 11 "Missing $extension_dir/package.json or $packager."

if ! inspect_out="$(python3 "$packager" --inspect "$extension_dir" 2>&1)"; then
  fail "MT_PANEL_PACKAGE_FAILED" "package" 30 "Invalid guide panel metadata: $inspect_out"
fi
read -r extension_id extension_version source_fingerprint <<< "$inspect_out"
expected_spec="${extension_id}@${extension_version}"

resolve_vscode_cli() {
  if [ -n "${MEASURE_TWICE_VSCODE_CLI:-}" ]; then
    [ -x "$MEASURE_TWICE_VSCODE_CLI" ] && printf '%s\n' "$MEASURE_TWICE_VSCODE_CLI" && return 0
    return 1
  fi

  local cmd_path sibling
  if cmd_path="$(command -v code 2>/dev/null)" && [ -x "$cmd_path" ]; then
    case "$cmd_path" in
      */remote-cli/*)
        if [ -n "${VSCODE_IPC_HOOK_CLI:-}" ] && [ -S "$VSCODE_IPC_HOOK_CLI" ]; then
          printf '%s\n' "$cmd_path"; return 0
        fi
        sibling="$(dirname "$(dirname "$cmd_path")")/code-server"
        if [ -x "$sibling" ]; then
          printf '%s\n' "$sibling"; return 0
        fi
        ;;
      *)
        printf '%s\n' "$cmd_path"; return 0
        ;;
    esac
  fi

  local prev_nullglob root path
  prev_nullglob="$(shopt -p nullglob || true)"
  shopt -s nullglob
  local -a roots=()
  if [ -n "${MEASURE_TWICE_VSCODE_SERVER_DIRS+x}" ]; then
    local IFS=":"
    for root in $MEASURE_TWICE_VSCODE_SERVER_DIRS; do [ -n "$root" ] && roots+=("$root"); done
  else
    roots=(
      "$HOME/.vscode-remote/bin"
      "$HOME/.vscode-remote/cli/servers"
      "$HOME/.vscode-server/bin"
      "$HOME/.vscode-server/cli/servers"
      "/vscode/vscode-server/bin"
      "/vscode/bin"
    )
  fi
  for root in "${roots[@]}"; do
    [ -d "$root" ] || continue
    for path in "$root"/*/bin/code-server "$root"/*/server/bin/code-server "$root"/*/*/bin/code-server; do
      if [ -x "$path" ]; then
        eval "$prev_nullglob"
        printf '%s\n' "$path"
        return 0
      fi
    done
  done
  eval "$prev_nullglob"
  return 1
}

is_registered() {
  local list_out line wanted
  list_out="$("$vscode_cli" --list-extensions --show-versions 2>&1)" || return 1
  wanted="$(printf '%s' "$expected_spec" | tr '[:upper:]' '[:lower:]')"
  while IFS= read -r line; do
    line="${line%$'\r'}"
    if [ "$(printf '%s' "$line" | tr '[:upper:]' '[:lower:]')" = "$wanted" ]; then
      return 0
    fi
  done <<< "$list_out"
  return 1
}

if ! vscode_cli="$(resolve_vscode_cli)"; then
  fail "MT_PANEL_CLI_UNAVAILABLE" "cli-discovery" 20 \
    "No VS Code or VS Code Server CLI found yet (run from a VS Code terminal after attach)."
fi

state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/measure-twice"
stamp_file="$state_dir/guide-panel.stamp"
expected_stamp="${expected_spec}|${source_fingerprint}"

if [ "$force" -eq 0 ] && [ -f "$stamp_file" ] && [ "$(cat "$stamp_file" 2>/dev/null || true)" = "$expected_stamp" ]; then
  if is_registered; then
    printf '[measure-twice] OK stage=verify: Guide panel (%s) is already registered via %s.\n' "$expected_spec" "$vscode_cli"
    exit 0
  fi
fi

tmp_dir="$(mktemp -d)"
trap 'rm -rf "${tmp_dir:-}"' EXIT
vsix_path="$tmp_dir/${extension_id}-${extension_version}.vsix"

printf '[measure-twice] Packaging guide panel (%s)...\n' "$expected_spec"
if ! pkg_out="$(python3 "$packager" "$extension_dir" "$vsix_path" 2>&1)"; then
  fail "MT_PANEL_PACKAGE_FAILED" "package" 30 "Failed to package VSIX: $pkg_out"
fi

printf '[measure-twice] Registering guide panel via %s...\n' "$vscode_cli"
if ! inst_out="$("$vscode_cli" --install-extension "$vsix_path" --force 2>&1)"; then
  [ -n "$inst_out" ] && printf '%s\n' "$inst_out" >&2
  fail "MT_PANEL_INSTALL_FAILED" "install" 40 "Official VS Code CLI failed to install $expected_spec."
fi

if ! is_registered; then
  fail "MT_PANEL_VERIFY_FAILED" "verify" 50 \
    "VS Code CLI exited 0, but $expected_spec was not listed by --list-extensions --show-versions."
fi

mkdir -p "$state_dir"
printf '%s\n' "$expected_stamp" > "$stamp_file"
printf '[measure-twice] OK stage=verify: Guide panel (%s) registered via %s.\n' "$expected_spec" "$vscode_cli"
printf '[measure-twice] Open the Measure Twice panel in the sidebar (if missing, run "Developer: Reload Window").\n'
