#!/usr/bin/env bash
# Runs once, when the dev container is created (postCreateCommand).
# The four course toolchains are installed by devcontainer.json. This script
# performs optional cache/tool warmups so early runs are faster, and writes the
# first-run terminal notice.
#
# Optional warmup failures are non-fatal so they can never block container
# creation or essential guide-panel registration (which runs in
# postAttachCommand via .devcontainer/install-guide-panel.sh once VS Code's CLI
# is available).
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="${MEASURE_TWICE_REPO_ROOT:-$(cd "$script_dir/.." && pwd)}"
cd "$repo_root"

warmup_warnings=()

run_optional_warmup() {
  local stage="$1"
  local label="$2"
  local retry_cmd="$3"
  shift 3

  printf '[measure-twice] %s...\n' "$label"
  local rc=0
  if "$@"; then
    rc=0
  else
    rc=$?
  fi

  if [ "$rc" -ne 0 ]; then
    warmup_warnings+=("$stage")
    printf '[measure-twice] WARNING code=MT_WARMUP_FAILED stage=%s: %s failed (exit %d); continuing because this warmup is optional.\n' \
      "$stage" "$label" "$rc" >&2
    printf '[measure-twice] Optional retry later: %s\n' "$retry_cmd" >&2
  fi
}

install_uv() {
  if command -v uv >/dev/null 2>&1; then
    echo "uv is already installed; skipping."
    return 0
  fi
  local installer
  installer="$(curl -LsSf https://astral.sh/uv/install.sh)" || return $?
  printf '%s\n' "$installer" | sh
}

run_optional_warmup \
  "warmup-uv" \
  "Installing uv (Python packages for stage 2)" \
  "curl -LsSf https://astral.sh/uv/install.sh | sh" \
  install_uv

run_optional_warmup \
  "warmup-npm" \
  "Installing Node packages (TypeScript checker, Vitest)" \
  "npm ci --no-audit --no-fund" \
  npm ci --no-audit --no-fund

run_optional_warmup \
  "warmup-rust" \
  "Building the Rust lessons once, so the first test run is fast" \
  "cargo test --workspace --no-run --quiet" \
  cargo test --workspace --no-run --quiet

# The first terminal in Codespaces and VS Code shows this notice.
# Keep one clear start instruction (the panel starts the guide) and explain how
# to avoid a duplicate guide when falling back to the terminal.
write_first_run_notice() {
  local notice="${MEASURE_TWICE_NOTICE_FILE:-/usr/local/etc/vscode-dev-containers/first-run-notice.txt}"
  local notice_dir
  notice_dir="$(dirname "$notice")"
  local content
  content=$(cat <<'TEXT'
Welcome to Measure Twice.

Start with the Measure Twice panel in VS Code's sidebar — it starts the
guide for you in the "Measure Twice guide" terminal.

Panel missing? Register it in a VS Code terminal:
  bash .devcontainer/install-guide-panel.sh

Prefer the terminal instead? First quit the "Measure Twice guide" terminal
if it is running (type q, then press Enter) so two guides don't run at once,
then run:
  ./scripts/guide

Or read the course: README.md
TEXT
  )

  if [ -w "$notice" ] || { [ ! -e "$notice" ] && [ -w "$notice_dir" ]; }; then
    printf '%s\n\n' "$content" > "$notice"
  elif [ "${MEASURE_TWICE_ALLOW_SUDO:-1}" = "1" ] && command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
    sudo mkdir -p "$notice_dir"
    printf '%s\n\n' "$content" | sudo tee "$notice" >/dev/null
  fi
}

write_first_run_notice

echo
if [ "${#warmup_warnings[@]}" -eq 0 ]; then
  echo "[measure-twice] Post-create warmups complete."
else
  echo "[measure-twice] Post-create finished with optional warmup warnings: ${warmup_warnings[*]}."
  echo "[measure-twice] Core toolchains remain available; optional warmups can be retried later."
fi
echo "[measure-twice] The Measure Twice guide panel registers on editor attach (manual retry: bash .devcontainer/install-guide-panel.sh)."
