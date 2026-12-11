// The Measure Twice guide panel. scripts/guide.py stays in charge: it writes its
// current step to .guide-state.json, and this panel shows it. The panel's
// buttons type the same keys into the guide's terminal that a learner would,
// so the terminal and the panel never disagree. See docs/adr/0006.

"use strict";

const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const vscode = require("vscode");
const { render, LANGUAGES } = require("./render");

const TERMINAL_NAME = "Measure Twice guide";
const LANGUAGE_IDS = LANGUAGES.map(([id]) => id);

// The guide writes one of these when it exits. Every other status means a guide
// should be running, so its process IDs say whether that's still true. A
// "problems" state has no process IDs: the guide stopped to say what's missing.
const ENDED = ["stopped", "all-done", "problems"];

function claimsToRun(state) {
  return Boolean(state) && !ENDED.includes(state.status);
}

// What the file looked like, so the panel can tell when the guide writes it
// again. The time as well as the text: a retry that hits the same missing tool
// writes exactly the same problems.
function stateStamp(file) {
  try {
    return `${fs.statSync(file).mtimeMs}\n${fs.readFileSync(file, "utf8")}`;
  } catch {
    return "";
  }
}

function shellQuote(text) {
  return `'${String(text).replace(/'/g, "'\\''")}'`;
}

function readState(statePath) {
  try {
    return JSON.parse(fs.readFileSync(statePath, "utf8"));
  } catch {
    return null;
  }
}

// The guide keeps the learner's languages in .guide-progress.json.
function languagesChosen(root) {
  const progress = readState(path.join(root, ".guide-progress.json"));
  return Boolean(progress && Array.isArray(progress.languages) && progress.languages.length);
}

// Only the four course languages, each once, in the order the learner clicked.
function validLanguages(text) {
  const picked = String(text).split(/\s+/).filter(Boolean);
  const unique = [...new Set(picked)];
  if (!unique.length || unique.length !== picked.length) return null;
  return unique.every((id) => LANGUAGE_IDS.includes(id)) ? unique : null;
}

// The guide lists its own process first. If that process is gone (the terminal
// was closed, or the guide crashed), the state on disk is stale.
function guideIsAlive(state) {
  if (!state || !Array.isArray(state.pids) || !state.pids.length) return false;
  try {
    process.kill(state.pids[0], 0);
    return true;
  } catch (error) {
    return error.code === "EPERM";
  }
}

async function findGuideTerminal(state) {
  if (!state || !Array.isArray(state.pids)) return undefined;
  for (const terminal of vscode.window.terminals) {
    const pid = await terminal.processId;
    if (pid && state.pids.includes(pid)) return terminal;
  }
  return undefined;
}

// The terminal the panel started the guide in before, still open after the
// guide quit or the window reloaded. Starting again reuses it, so the learner
// doesn't collect a new terminal on every start.
function namedGuideTerminal() {
  return vscode.window.terminals.find((terminal) => terminal.name === TERMINAL_NAME);
}

// Restored terminals open without their names, which arrive a moment later,
// so poll for the name instead of listening for new terminals.
async function guideTerminalRestored(timeout) {
  for (let waited = 0; waited < timeout && !namedGuideTerminal(); waited += 250) {
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
}

class GuidePanel {
  constructor(root) {
    this.root = root;
    this.statePath = path.join(root, ".guide-state.json");
    this.view = undefined;
    this.starting = undefined;
  }

  // Starts the guide and says so in the panel until the guide writes its first
  // state. `reveal` also brings its terminal to the front: for a click, not
  // for the automatic start when the course opens.
  async start(languages, { reveal = false } = {}) {
    if (!(await startGuide(this.root, languages, { reveal }))) return;
    clearTimeout(this.starting && this.starting.timer);
    // If the guide never writes anything (its command was lost, say), offer
    // Start again rather than waiting forever.
    const timer = setTimeout(() => {
      this.starting = undefined;
      this.refresh();
    }, 30000);
    this.starting = { from: stateStamp(this.statePath), timer };
    this.refresh();
  }

  // A guide that said it was running but whose process is gone left stale state
  // behind: show it as stopped. Ended states, problems included, show as written.
  state() {
    const state = readState(this.statePath);
    if (claimsToRun(state) && !guideIsAlive(state)) return { version: 1, status: "stopped" };
    return state;
  }

  dispose() {
    clearTimeout(this.starting && this.starting.timer);
    this.starting = undefined;
  }

  resolveWebviewView(view) {
    this.view = view;
    view.webview.options = { enableScripts: true };
    view.webview.html = this.page(view.webview);
    view.webview.onDidReceiveMessage((message) => this.handle(message));
    view.onDidChangeVisibility(() => view.visible && this.refresh());
    this.refresh();
  }

  refresh() {
    if (this.starting && stateStamp(this.statePath) !== this.starting.from) {
      clearTimeout(this.starting.timer);
      this.starting = undefined;
    }
    if (this.view) {
      const html = render(this.state(), {
        trusted: vscode.workspace.isTrusted,
        needsLanguages: !languagesChosen(this.root),
        starting: Boolean(this.starting),
      });
      this.view.webview.postMessage({ type: "render", html });
    }
  }

  async handle({ action, value }) {
    if (action === "trust") {
      await vscode.commands.executeCommand("workbench.trust.manage");
    } else if (action === "choose") {
      // The panel shows the first step, so the terminal stays in the background.
      const languages = validLanguages(value);
      if (languages) await this.start(languages);
    } else if (action === "open") {
      await vscode.commands.executeCommand("vscode.open", vscode.Uri.file(path.join(this.root, value)));
    } else if (action === "start") {
      await this.start(undefined, { reveal: true });
    } else if (action === "terminal" || action === "key") {
      // Keys only go to a running guide; "show the terminal" also works while
      // it's still starting.
      const terminal =
        (await findGuideTerminal(this.state())) || (action === "terminal" ? namedGuideTerminal() : undefined);
      if (!terminal) {
        const choice = await vscode.window.showWarningMessage(
          "The panel can't find the terminal the guide is running in.",
          "Start the guide",
        );
        if (choice) await this.start(undefined, { reveal: true });
        return;
      }
      if (action === "key") terminal.sendText(value, true);
      if (action === "terminal" || value === "o") terminal.show();
    }
  }

  page(webview) {
    const nonce = crypto.randomBytes(16).toString("base64");
    return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}';">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root {
    --mt-ink: var(--vscode-foreground);
    --mt-pencil: var(--vscode-descriptionForeground);
    --mt-rule: var(--vscode-panel-border, var(--vscode-editorWidget-border, rgba(127, 127, 127, 0.35)));
    --mt-folio: var(--vscode-textBlockQuote-background, rgba(127, 127, 127, 0.08));
    --mt-code-bg: var(--vscode-textCodeBlock-background, rgba(127, 127, 127, 0.14));
    --mt-pass: var(--vscode-testing-iconPassed, #388a34);
    --mt-fail: var(--vscode-testing-iconFailed, #f14c4c);
    --mt-warn: var(--vscode-editorWarning-foreground, #cca700);
    --mt-accent: var(--vscode-textLink-foreground, #3794ff);
    --mt-focus: var(--vscode-focusBorder, #007fd4);
  }
  /* VS Code's test-icon green is too pale for small text on a light surface. */
  body.vscode-light {
    --mt-pass: #146c43;
    --mt-fail: #b42318;
    --mt-warn: #8b5a00;
  }
  body.vscode-high-contrast,
  body.vscode-high-contrast-light {
    --mt-rule: var(--vscode-contrastBorder, currentColor);
    --mt-folio: transparent;
    --mt-pass: var(--vscode-foreground);
    --mt-fail: var(--vscode-foreground);
    --mt-warn: var(--vscode-foreground);
  }
  *, *::before, *::after { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 10px 12px 22px;
    color: var(--mt-ink);
    font-family: var(--vscode-font-family);
    font-size: var(--vscode-font-size);
    line-height: 1.55;
    overflow-wrap: break-word;
  }
  .notebook { max-width: 60ch; }

  /* Masthead */
  .masthead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 8px;
    margin-bottom: 10px;
    border-bottom: 1px solid var(--mt-rule);
  }
  .brand {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }
  .brand-mark { flex: none; color: var(--mt-pencil); }
  .brand-name { font-weight: 600; font-size: 0.92em; letter-spacing: -0.01em; }
  .masthead-chip {
    font-size: 0.8em;
    font-weight: 600;
    color: var(--mt-pencil);
    border: 1px solid var(--mt-rule);
    border-radius: 2px;
    padding: 1px 6px;
    white-space: nowrap;
  }

  /* Workshop ruler & journey drawer */
  .journey-drawer {
    margin: 0 0 12px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--mt-rule);
  }
  .journey-summary {
    list-style: none;
    cursor: pointer;
    padding: 2px 0;
  }
  .journey-summary::-webkit-details-marker { display: none; }
  .journey-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 4px 8px;
    margin-bottom: 6px;
    font-size: 0.85em;
  }
  .journey-coverage { font-weight: 600; color: var(--mt-ink); }
  .journey-steps {
    color: var(--mt-pencil);
    font-variant-numeric: tabular-nums;
  }
  .disclosure-cue {
    color: var(--mt-pencil);
    font-size: 0.92em;
    margin-left: auto;
  }
  .disclosure-cue::before {
    content: "▸ ";
    display: inline-block;
  }
  .journey-drawer[open] .disclosure-cue::before { content: "▾ "; }

  .ruler-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(42px, 1fr));
    gap: 4px;
  }
  .ruler-cell {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 2px;
    padding: 3px 5px 6px;
    border: 1px solid var(--mt-rule);
    border-radius: 2px;
    font-size: 0.82em;
    font-variant-numeric: tabular-nums;
    color: var(--mt-pencil);
    overflow: hidden;
  }
  .ruler-num { font-family: var(--vscode-editor-font-family); }
  .ruler-mark { font-weight: 700; line-height: 1; }
  .ruler-fill {
    position: absolute;
    left: 0;
    right: auto;
    bottom: 0;
    height: 2px;
    background: var(--mt-pencil);
    transition: width 140ms ease;
  }
  .ruler-cell--complete {
    color: var(--mt-ink);
    border-color: var(--mt-pass);
  }
  .ruler-cell--complete .ruler-mark { color: var(--mt-pass); }
  .ruler-cell--complete .ruler-fill { background: var(--mt-pass); }
  .ruler-cell--active {
    color: var(--mt-ink);
    border-color: var(--mt-accent);
    background: var(--mt-folio);
  }
  .ruler-cell--active .ruler-mark { color: var(--mt-accent); }
  .ruler-cell--active .ruler-fill { background: var(--mt-accent); }

  .journey-panel { padding-top: 8px; }
  .journey-list {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .journey-row {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 8px;
    align-items: start;
    padding: 6px 0;
    border-top: 1px solid var(--mt-rule);
    font-size: 0.9em;
  }
  .journey-row:first-child { border-top: none; padding-top: 2px; }
  .journey-lead {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: var(--vscode-editor-font-family);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .journey-body { min-width: 0; }
  .journey-title { display: block; font-weight: 600; color: var(--mt-ink); }
  .journey-purpose { font-size: 0.92em; color: var(--mt-pencil); line-height: 1.4; margin-top: 1px; }
  .journey-receipt {
    font-family: var(--vscode-editor-font-family);
    font-size: 0.85em;
    font-variant-numeric: tabular-nums;
    color: var(--mt-pencil);
    white-space: nowrap;
  }
  .journey-row--complete .journey-receipt { color: var(--mt-pass); }
  .journey-row--active .journey-title { color: var(--mt-ink); }
  .journey-footnote { font-size: 0.86em; margin: 8px 0 0; }

  /* Legacy progress fallback */
  .legacy-progress { margin: 0 0 10px; }
  .bar { height: 4px; background: var(--mt-rule); border-radius: 2px; overflow: hidden; }
  .bar div { height: 100%; background: var(--vscode-progressBar-background, var(--mt-accent)); border-radius: 2px; }

  /* Step heading & typography */
  .step-header { margin: 0 0 10px; }
  .lesson-kicker {
    margin: 0 0 2px;
    font-size: 0.88em;
    color: var(--mt-pencil);
    font-variant-numeric: tabular-nums;
  }
  .lesson-title { color: var(--mt-ink); font-weight: 600; margin-left: 4px; }
  .lesson-purpose {
    margin: 2px 0 8px;
    font-size: 0.92em;
    color: var(--mt-pencil);
    line-height: 1.45;
  }
  h2 {
    font-size: 1.15em;
    font-weight: 650;
    line-height: 1.3;
    margin: 0 0 6px;
  }
  h3 {
    font-size: 0.92em;
    font-weight: 600;
    color: var(--mt-pencil);
    margin: 0 0 6px;
  }
  p { margin: 0.5em 0; }
  code {
    font-family: var(--vscode-editor-font-family);
    font-size: 0.9em;
    background: var(--mt-code-bg);
    padding: 0.08em 0.3em;
    border-radius: 2px;
    overflow-wrap: anywhere;
  }
  .muted, .quiet { color: var(--mt-pencil); }
  .good { color: var(--mt-pass); }
  .bad { color: var(--mt-fail); }
  .accent { color: var(--mt-accent); }

  /* Ruled sections */
  .section {
    padding-top: 12px;
    margin-top: 12px;
    border-top: 1px solid var(--mt-rule);
  }
  .task-section {
    padding-top: 0;
    margin-top: 8px;
    border-top: none;
  }
  .section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
  }
  .section-head h3 { margin: 0; }

  /* Status pills */
  .status-pill {
    display: inline-block;
    font-size: 0.78em;
    font-weight: 600;
    line-height: 1.25;
    padding: 2px 6px;
    border-radius: 2px;
    border: 1px solid var(--mt-rule);
    white-space: nowrap;
  }
  .status-pill--passing { color: var(--mt-pass); border-color: var(--mt-pass); }
  .status-pill--failing { color: var(--mt-fail); border-color: var(--mt-fail); }
  .status-pill--unavailable { color: var(--mt-fail); border-color: var(--mt-fail); }
  .status-pill--reading { color: var(--mt-pencil); border-color: var(--mt-rule); }
  .status-pill--testing { color: var(--mt-pencil); border-color: var(--mt-rule); }

  /* Completion & honest drift sheets */
  .sheet {
    border: 1px solid var(--mt-rule);
    border-left-width: 3px;
    border-radius: 2px;
    background: var(--mt-folio);
    padding: 9px 10px;
    margin: 10px 0 12px;
  }
  .sheet--done { border-left-color: var(--mt-pass); }
  .sheet--drift { border-left-color: var(--mt-warn); }
  .sheet--unavailable { border-left-color: var(--mt-fail); }
  .sheet--testing { border-left-color: var(--mt-accent); }
  .sheet-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 4px;
  }
  .sheet-title { margin: 0; }
  .done-heading { margin: 0 0 4px; }
  .sheet-note { margin: 4px 0 6px; font-size: 0.92em; color: var(--mt-ink); }
  .sheet-detail { margin: 4px 0; font-size: 0.92em; }
  .field-label { font-weight: 600; color: var(--mt-ink); }
  .next-up-meta { color: var(--mt-pencil); }
  .sheet-actions { margin: 8px 0 4px; }
  .resume-note { margin: 4px 0 0; font-size: 0.85em; color: var(--mt-pencil); }

  /* Next action callout */
  .next-callout {
    font-weight: 600;
    padding: 8px 10px;
    margin: 10px 0;
    border: 1px solid var(--mt-rule);
    border-left: 3px solid var(--mt-accent);
    border-radius: 2px;
    background: var(--mt-folio);
  }

  /* Native disclosures */
  .disclosure {
    margin: 8px 0;
    border: 1px solid var(--mt-rule);
    border-radius: 2px;
    padding: 0 9px;
  }
  .disclosure > summary {
    list-style: none;
    cursor: pointer;
    padding: 6px 0;
    min-height: 28px;
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.9em;
    font-weight: 600;
    color: var(--mt-pencil);
  }
  .disclosure > summary::-webkit-details-marker { display: none; }
  .disclosure > summary::before {
    content: "▸";
    display: inline-block;
    font-size: 0.9em;
    transition: transform 120ms ease;
  }
  .disclosure[open] > summary::before { transform: rotate(90deg); }
  .disclosure[open] > summary {
    border-bottom: 1px solid var(--mt-rule);
    margin-bottom: 6px;
  }
  .intro {
    border-left: 2px solid var(--mt-rule);
    padding: 2px 0 2px 10px;
    margin: 6px 0 8px;
    font-size: 0.94em;
  }
  .disclosure .intro { border-left: none; padding: 0 0 6px; margin: 0; }
  .how { padding-bottom: 6px; font-size: 0.9em; }

  /* Buttons */
  .row { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
  button {
    font: inherit;
    font-size: 0.92em;
    line-height: 1.3;
    min-height: 28px;
    padding: 5px 10px;
    color: var(--vscode-button-foreground);
    background: var(--vscode-button-background);
    border: 1px solid transparent;
    border-radius: 2px;
    cursor: pointer;
    transition: background-color 100ms ease;
  }
  button:hover:not(:disabled) { background: var(--vscode-button-hoverBackground); }
  button.btn-secondary,
  button.secondary,
  .picker button,
  .footer button {
    color: var(--vscode-button-secondaryForeground);
    background: var(--vscode-button-secondaryBackground);
  }
  button.btn-secondary:hover:not(:disabled),
  button.secondary:hover:not(:disabled),
  .picker button:hover:not(:disabled),
  .footer button:hover:not(:disabled) {
    background: var(--vscode-button-secondaryHoverBackground);
  }
  .picker button.on {
    color: var(--vscode-button-foreground);
    background: var(--vscode-button-background);
  }
  .picker button.on:hover:not(:disabled) {
    background: var(--vscode-button-hoverBackground);
  }
  button:disabled { opacity: 0.5; cursor: default; }
  body.vscode-high-contrast button,
  body.vscode-high-contrast-light button {
    border-color: var(--vscode-contrastBorder, currentColor);
  }

  /* Accessible focus indicators */
  button:focus-visible,
  summary:focus-visible,
  input[type="checkbox"]:focus-visible {
    outline: 2px solid var(--mt-focus);
    outline-offset: 2px;
  }

  /* Lists: checklist, tests, failures */
  ul { padding-left: 0; list-style: none; margin: 4px 0; }
  .checklist li { margin: 5px 0; }
  .checklist label {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    cursor: pointer;
    line-height: 1.45;
  }
  .checklist input {
    margin-top: 3px;
    flex: none;
    accent-color: var(--mt-accent);
  }
  .tests li { margin: 6px 0; line-height: 1.4; }
  .message {
    font-family: var(--vscode-editor-font-family);
    font-size: 0.88em;
    color: var(--mt-pencil);
    margin: 3px 0 0 12px;
    padding-left: 8px;
    border-left: 2px solid var(--mt-rule);
    overflow-wrap: anywhere;
  }
  .notice-unavailable {
    padding: 7px 9px;
    border: 1px solid var(--mt-fail);
    border-left-width: 3px;
    border-radius: 2px;
    background: var(--mt-folio);
  }
  .failures li {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    margin: 6px 0;
    overflow-wrap: anywhere;
  }
  .hint {
    padding: 7px 10px;
    margin: 6px 0;
    border: 1px solid var(--mt-rule);
    border-radius: 2px;
    background: var(--mt-folio);
  }
  .footer {
    margin-top: 14px;
    padding-top: 10px;
    border-top: 1px solid var(--mt-rule);
  }
  ol#picked { padding-left: 1.4em; margin: 6px 0; }
  .error { font-size: 0.88em; }

  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
  }
</style>
</head>
<body>
<div id="app"><p class="muted">Loading the guide…</p></div>
<script nonce="${nonce}">
  const vscode = acquireVsCodeApi();
  const app = document.getElementById("app");
  // Versioned checklist store keyed by engine step key + language. Older
  // heading-keyed objects are ignored as non-authoritative.
  function loadChecks(raw) {
    if (raw && raw.version === 2 && raw.checks && typeof raw.checks === "object") {
      return { ...raw.checks };
    }
    return {};
  }
  let checks = loadChecks(vscode.getState());
  let stepKey = "";
  let disclosureState = {};
  window.addEventListener("message", (event) => {
    if (event.data.type !== "render") return;
    const prevKey = stepKey;
    app.innerHTML = event.data.html;
    const root = app.querySelector("[data-step-key]");
    stepKey = root ? root.dataset.stepKey || "" : "";
    if (stepKey !== prevKey) {
      disclosureState = {};
    } else if (stepKey) {
      app.querySelectorAll("details[data-disclosure]").forEach((el) => {
        const name = el.dataset.disclosure;
        if (name === "tests" && el.dataset.hasFailures === "true") return;
        if (Object.prototype.hasOwnProperty.call(disclosureState, name)) {
          el.open = Boolean(disclosureState[name]);
        }
      });
    }
    app.querySelectorAll("input[data-check]").forEach((box) => {
      box.checked = Boolean(stepKey && checks[stepKey] && checks[stepKey][box.dataset.check]);
    });
    if (document.getElementById("picked")) {
      showPicked();
    } else {
      picked = [];
    }
  });
  app.addEventListener(
    "toggle",
    (event) => {
      const target = event.target;
      if (!target || target.tagName !== "DETAILS") return;
      const name = target.dataset && target.dataset.disclosure;
      if (name && stepKey) {
        disclosureState[name] = Boolean(target.open);
      }
    },
    true,
  );
  app.addEventListener("change", (event) => {
    const box = event.target.closest("input[data-check]");
    if (!box || !stepKey) return;
    checks[stepKey] = { ...(checks[stepKey] || {}), [box.dataset.check]: box.checked };
    vscode.setState({ version: 2, checks });
  });
  // The language picker: clicking adds a language to the end of the list (or
  // takes it out), so the order is strongest first.
  let picked = [];
  function showPicked() {
    const list = document.getElementById("picked");
    const start = document.getElementById("choose");
    if (!list || !start) return;
    list.innerHTML = "";
    picked.forEach((id) => {
      const btn = document.querySelector('[data-pick="' + id + '"]');
      if (!btn) return;
      const item = document.createElement("li");
      item.textContent = btn.textContent;
      list.appendChild(item);
    });
    const empty = document.getElementById("picked-empty");
    if (empty) empty.hidden = picked.length > 0;
    document.querySelectorAll("[data-pick]").forEach((b) => {
      const on = picked.includes(b.dataset.pick);
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    });
    start.disabled = picked.length === 0;
    start.dataset.value = picked.join(" ");
  }
  app.addEventListener("click", (event) => {
    const pick = event.target.closest("[data-pick]");
    if (pick) {
      const id = pick.dataset.pick;
      picked = picked.includes(id) ? picked.filter((p) => p !== id) : [...picked, id];
      showPicked();
      return;
    }
    if (event.target.closest("[data-pick-reset]")) {
      picked = [];
      showPicked();
      return;
    }
    const button = event.target.closest("button[data-action]");
    if (button && !button.disabled) {
      vscode.postMessage({ action: button.dataset.action, value: button.dataset.value || "" });
    }
  });
</script>
</body>
</html>`;
  }
}

// Starts the guide in a terminal that stays in the background unless `reveal`:
// the panel is what the learner looks at. GUIDE_PANEL=1 tells the guide to keep
// its own screen brief. With `languages`, it first saves them
// (./scripts/guide start). Returns whether it sent the command.
async function startGuide(root, languages, { reveal = false } = {}) {
  const state = readState(path.join(root, ".guide-state.json"));
  // Existing progress belongs to Python to validate, even if it isn't readable
  // here. A retry must also reach Python after bad progress was moved aside;
  // the guide can ask for languages in its revealed terminal in that case.
  const savedProgress = fs.existsSync(path.join(root, ".guide-progress.json"));
  if (!languages && !languagesChosen(root) && !savedProgress && state?.status !== "problems") {
    // Nothing to start yet: the panel shows the language picker.
    vscode.commands.executeCommand("workbench.view.extension.measureTwice");
    return false;
  }
  const running = await findGuideTerminal(state);
  if (running) {
    if (!languages) running.show();
    return false;
  }
  // A guide we can't find a terminal for (another window, say) still counts:
  // the guide itself refuses to run twice, so don't start a second one.
  if (claimsToRun(state) && guideIsAlive(state)) {
    vscode.window.showInformationMessage("The guide is already running in another terminal.");
    return false;
  }
  let command = languages
    ? `./scripts/guide start ${languages.join(" ")} && ./scripts/guide`
    : "./scripts/guide";
  let terminal = namedGuideTerminal();
  if (terminal) {
    // The learner may have moved this terminal away from the course folder.
    command = `cd ${shellQuote(root)} && ${command}`;
  } else {
    terminal = vscode.window.createTerminal({
      name: TERMINAL_NAME,
      cwd: root,
      env: { GUIDE_PANEL: "1" },
    });
  }
  terminal.sendText(command, true);
  if (reveal) terminal.show(true);
  return true;
}

function activate(context) {
  const folder = (vscode.workspace.workspaceFolders || []).find((f) =>
    fs.existsSync(path.join(f.uri.fsPath, "scripts", "guide.py")),
  );
  if (!folder) return;
  const root = folder.uri.fsPath;
  const panel = new GuidePanel(root);

  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("measureTwice.guide", panel, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.commands.registerCommand("measureTwice.startGuide", () => panel.start(undefined, { reveal: true })),
    vscode.window.onDidCloseTerminal(() => panel.refresh()),
    vscode.workspace.onDidGrantWorkspaceTrust(() => panel.refresh()),
    panel,
  );

  // Polling is simple and works the same in Codespaces, dev containers and locally.
  const progressPath = path.join(root, ".guide-progress.json");
  for (const file of [panel.statePath, progressPath]) {
    fs.watchFile(file, { interval: 500 }, () => panel.refresh());
    context.subscriptions.push({ dispose: () => fs.unwatchFile(file) });
  }

  // Show the panel the first time the course opens; after that, leave the
  // sidebar where the learner put it.
  if (!context.workspaceState.get("measureTwice.shown")) {
    context.workspaceState.update("measureTwice.shown", true);
    vscode.commands.executeCommand("workbench.view.extension.measureTwice");
  }

  // Start the guide when the course opens, so a learner lands on step 1 without
  // typing anything. In Restricted Mode terminals are blocked, so wait for trust.
  // Only on opening: if the learner quits the guide later, the panel offers a
  // Start button instead of restarting it behind their back. A missing tool
  // stays on screen too, until the learner fixes it and clicks Try again.
  const autoStart = async () => {
    const state = panel.state();
    if (state && state.status !== "stopped") return;
    // The guide has run here before, so this may be a reload: VS Code brings
    // the old terminals back a few seconds after the panel starts. Wait for
    // the guide's, so starting reuses it instead of opening another.
    if (state) await guideTerminalRestored(8000);
    panel.start();
  };
  if (vscode.workspace.isTrusted) {
    autoStart();
  } else {
    context.subscriptions.push(vscode.workspace.onDidGrantWorkspaceTrust(autoStart));
  }
}

function deactivate() {}

module.exports = { activate, deactivate };
