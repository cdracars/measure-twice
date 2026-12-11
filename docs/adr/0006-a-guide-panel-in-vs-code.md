# 6. A guide panel in VS Code

Date: 2026-10-17

## Status

Accepted

## Context

The guide (ADR 0004) runs in a terminal. Once lessons gained an intro, a
"Next" line, checklists and hints, one terminal pane had to hold all of it,
scrolling past the test failures, and learners moved around by typing a
letter and pressing Enter. Testing the Codespace flow as a newcomer showed
that this is cramped, and that a beginner's first screen in VS Code is busy:
build folders, lockfiles and config files they don't need yet.

A web app of our own would need to run four languages' toolchains for every
learner, which means hosting and paying for that compute. Codespaces already
runs it, on each learner's own account (ADR 0005).

## Decision

Add a small VS Code extension, `extensions/guide-panel`, that shows the
guide's current step in the sidebar: the lesson intro, the task, the Next
line, the checklist, test results, hints, and buttons to open the README,
tests and stub.

- **The guide stays in charge.** `scripts/guide.py` writes the current step to
  `.guide-state.json` (git ignores it) whenever it re-runs the tests or shows a
  hint, and marks it stopped when it exits. The panel only displays that file.
  No guide logic lives in the extension, so the terminal and the panel can't
  disagree.
- **The panel is the interface in VS Code; the guide is the engine.** On the
  first run the panel asks for languages (clicked in order, strongest first)
  and runs `./scripts/guide start …` while keeping the "Measure Twice guide"
  terminal in the background. When the course opens and the folder is trusted,
  the panel starts the guide in that background terminal with `GUIDE_PANEL=1`
  so the guide keeps that terminal's screen to a short status. The terminal is
  one click away for the full test output. If a toolchain is missing, the guide
  reports it to the panel, since the learner may never look at the terminal.
  Starting again (an explicit click on Start or Try again, or a reload) reuses
  that terminal if it's still open; explicit Start and Try again clicks also
  bring the terminal forward, and the panel says the guide is starting until
  its first step is ready.
- **One way to start.** The panel replaces an earlier first-terminal hook in
  `~/.bashrc`. In Restricted Mode terminals are blocked, so the panel explains
  that and waits for trust. The guide refuses to run while another guide is
  running, so two can never fight over the progress file; the container's
  first-run notice points learners to the panel first and tells terminal users
  to quit the "Measure Twice guide" terminal before running `./scripts/guide`.
- **Buttons type keys.** Hint, Done and Full output send the same keys to the
  guide's terminal that a learner would type. The panel finds that terminal
  by matching the process IDs the guide writes into its state.
- **No build step, no dependencies.** Plain JavaScript (CommonJS), so there's
  nothing to compile or bundle. `render.js` turns state into HTML without the
  VS Code API and has `node:test` tests; CI runs them in the lint job.
- **Installed as a registered `.vsix` on container attach.** The extension
  isn't published to the marketplace. Rather than copying files directly into
  `~/.vscode-remote/extensions` or `~/.vscode-server/extensions` (or editing
  `extensions.json` by hand) during `postCreateCommand`, when the VS Code CLI
  may not be available yet, `devcontainer.json` runs
  `.devcontainer/install-guide-panel.sh` in `postAttachCommand`. That script
  packages `extensions/guide-panel` into a temporary `.vsix` using Python's
  standard library (`.devcontainer/package_guide_panel.py`, keeping zero build
  or `vsce` dependencies), registers it via the attached VS Code or VS Code
  Server CLI (`--install-extension <vsix> --force`), and verifies registration
  with `--list-extensions --show-versions`. Registration is idempotent across
  reloads and rebuilds and reports a stable error code, stage, and manual retry
  command (`bash .devcontainer/install-guide-panel.sh`) on failure. Optional
  cache warmups in `post-create.sh` are non-fatal so they cannot block panel
  setup.
- **A quieter Explorer.** The dev container's `files.exclude` hides build
  output, caches, lockfiles, config files and setup folders, so a codespace
  opens on `lessons/` and the READMEs. Local clones are unaffected.

## Consequences

- Outside VS Code, or run by hand without `GUIDE_PANEL`, the terminal guide
  works exactly as before, in any editor. All the guide's logic stays in
  `guide.py`; the panel never runs tests or tracks progress itself.
- Changes to what a step shows go in `guide.py` (`panel_state`) and, if they
  need new layout, `render.js`. The panel's look follows the learner's VS Code
  theme through its CSS variables.
- Registering a `.vsix` through the official VS Code CLI avoids relying on
  undocumented extension-directory scanning or hand-edited `extensions.json`.
  Because `postAttachCommand` runs when the editor attaches, a learner may need
  "Developer: Reload Window" once if the sidebar icon does not appear right
  away, or can re-run `bash .devcontainer/install-guide-panel.sh` from a VS
  Code terminal.
- Like the dev container itself, end-to-end sidebar activation can't be tested
  in CI without a live VS Code host. The guide's state, panel rendering, VSIX
  packaging, and installer success/failure/retry paths (with a mock CLI) are
  unit-tested; a fresh codespace or local dev container confirms the rest.
