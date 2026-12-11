// Run: node --test "extensions/guide-panel/test/*.test.js"
//
// Drives the real extension (activate, the webview view, its messages) against
// a small stand-in for the VS Code API, and a course folder in a temp directory
// standing in for the guide's state files.

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const Module = require("node:module");
const { spawnSync } = require("node:child_process");
const { test, afterEach } = require("node:test");

const TERMINAL_NAME = "Measure Twice guide";

// The stand-in VS Code. `fake.vscode` is what the extension gets from
// require("vscode"); the rest records what it did.
function fakeVscode(root, { trusted = true, terminals = [] } = {}) {
  const fake = {
    provider: undefined,
    created: [],
    commands: [],
    warnings: [],
    infos: [],
    closeTerminal: [],
    grantTrust: [],
  };
  fake.vscode = {
    Uri: { file: (fsPath) => ({ fsPath }) },
    workspace: {
      isTrusted: trusted,
      workspaceFolders: [{ uri: { fsPath: root } }],
      onDidGrantWorkspaceTrust: (listener) => {
        fake.grantTrust.push(listener);
        return { dispose() {} };
      },
    },
    window: {
      terminals,
      registerWebviewViewProvider: (id, provider) => {
        fake.provider = provider;
        return { dispose() {} };
      },
      onDidCloseTerminal: (listener) => {
        fake.closeTerminal.push(listener);
        return { dispose() {} };
      },
      createTerminal: (options) => {
        const terminal = fakeTerminal(options.name, process.pid);
        terminal.options = options;
        fake.created.push(terminal);
        terminals.push(terminal);
        return terminal;
      },
      showWarningMessage: async (message) => {
        fake.warnings.push(message);
        return undefined;
      },
      showInformationMessage: async (message) => {
        fake.infos.push(message);
        return undefined;
      },
    },
    commands: {
      registerCommand: () => ({ dispose() {} }),
      executeCommand: async (...args) => {
        fake.commands.push(args);
      },
    },
  };
  return fake;
}

function fakeTerminal(name, pid) {
  return {
    name,
    processId: Promise.resolve(pid),
    sent: [],
    shown: 0,
    sendText(text) {
      this.sent.push(text);
    },
    show() {
      this.shown += 1;
    },
  };
}

function fakeView() {
  const view = {
    visible: true,
    posted: [],
    onMessage: undefined,
    webview: {
      options: {},
      html: "",
      onDidReceiveMessage: (listener) => {
        view.onMessage = listener;
        return { dispose() {} };
      },
      postMessage: (message) => {
        view.posted.push(message);
        return Promise.resolve(true);
      },
    },
    onDidChangeVisibility: () => ({ dispose() {} }),
    // What the panel shows now.
    html() {
      return view.posted.length ? view.posted[view.posted.length - 1].html : "";
    },
    click(action, value = "") {
      return view.onMessage({ action, value });
    },
  };
  return view;
}

// Serve `fake.vscode` as the "vscode" module and load a fresh copy of the
// extension against it.
const extensionPath = path.join(__dirname, "..", "extension.js");
const originalResolve = Module._resolveFilename;
let currentVscode;
Module._resolveFilename = function (request, ...rest) {
  return request === "vscode" ? "vscode" : originalResolve.call(this, request, ...rest);
};

const opened = [];
const roots = [];

function activate(fake) {
  currentVscode = fake.vscode;
  require.cache.vscode = { id: "vscode", filename: "vscode", loaded: true, exports: currentVscode };
  delete require.cache[require.resolve(extensionPath)];
  const extension = require(extensionPath);
  const context = {
    subscriptions: [],
    workspaceState: { get: () => true, update: () => Promise.resolve() },
  };
  extension.activate(context);
  opened.push(context);
  return context;
}

function close(context) {
  for (const subscription of context.subscriptions) subscription.dispose();
  context.subscriptions.length = 0;
}

afterEach(() => {
  opened.splice(0).forEach(close);
  roots.splice(0).forEach((root) => fs.rmSync(root, { recursive: true, force: true }));
});

function course({ languages, state } = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "guide-panel-"));
  roots.push(root);
  fs.mkdirSync(path.join(root, "scripts"));
  fs.writeFileSync(path.join(root, "scripts", "guide.py"), "");
  if (languages) writeJson(root, ".guide-progress.json", { languages });
  if (state) writeState(root, state);
  return root;
}

function writeJson(root, name, data) {
  fs.writeFileSync(path.join(root, name), JSON.stringify(data, null, 2) + "\n");
}

// Like the guide's publish(): the whole file at once, with a new mtime.
let clock = Date.now() / 1000;
function writeState(root, state) {
  const file = path.join(root, ".guide-state.json");
  writeJson(root, ".guide-state.json", state);
  clock += 5;
  fs.utimesSync(file, clock, clock);
}

function show(fake) {
  const view = fakeView();
  fake.provider.resolveWebviewView(view);
  return view;
}

// Let the extension's pending promises (terminal lookups, auto-start) finish.
async function settle() {
  for (let i = 0; i < 20; i += 1) await new Promise((resolve) => setImmediate(resolve));
}

// What the panel would show after the guide writes its file (the extension
// polls for that; here the test says when).
function refresh(fake) {
  fake.closeTerminal.forEach((listener) => listener());
}

function deadPid() {
  return spawnSync(process.execPath, ["-e", ""], { env: {}, timeout: 10000 }).pid;
}

const MISSING_RUST = "Rust isn't installed. You need 1.85 or newer: https://rustup.rs";

function missingTool() {
  return {
    version: 1,
    status: "problems",
    problems: [MISSING_RUST],
    error: { code: "toolchain.check", stage: "startup" },
  };
}

function readyStep(pid) {
  return {
    version: 1,
    status: "ready",
    pids: [pid],
    lesson: { number: 1, of: 10, title: "Filament math" },
    language: "Rust",
    progress: { done: 0, total: 20 },
    step: {
      number: 1,
      of: 5,
      title: "Read your teammate's tests",
      kind: "read",
      task: "Read the tests.",
      next: "Next: open the tests.",
      checklist: [],
    },
    files: { readme: "lessons/01-filament-math/README.md" },
    hints: { shown: [], total: 2 },
    results: { ran: true, tests: [], notice: "", tone: "quiet" },
  };
}

test("a missing tool stays on screen, with its advice and error code, across refreshes and reloads", async () => {
  const root = course({ languages: ["rust"], state: missingTool() });
  const restored = fakeTerminal(TERMINAL_NAME, deadPid());
  const fake = fakeVscode(root, { terminals: [restored] });
  const context = activate(fake);
  const view = show(fake);
  await settle();

  for (const html of [view.html(), (refresh(fake), view.html())]) {
    assert.match(html, /Something needs fixing first/);
    assert.ok(html.includes(MISSING_RUST), html);
    assert.match(html, /<code>toolchain\.check<\/code> during startup/);
    assert.match(html, /data-action="start"/);
    assert.doesNotMatch(html, /isn't running/);
  }

  // A window reload: the extension starts over and finds the same file.
  close(context);
  const again = fakeVscode(root, { terminals: [restored] });
  activate(again);
  const reloaded = show(again);
  await settle();
  assert.match(reloaded.html(), /Something needs fixing first/);
  assert.match(reloaded.html(), /toolchain\.check/);
  // Opening the course doesn't rerun the guide behind the learner's back.
  assert.deepEqual(restored.sent, []);
  assert.deepEqual(again.created, []);
});

test("a problem other than a toolchain keeps the guide's code and stage", async () => {
  const root = course({
    languages: ["rust"],
    state: {
      version: 1,
      status: "problems",
      problems: ["Your progress file can't be read."],
      error: { code: "progress.load", stage: "startup" },
    },
  });
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();
  assert.match(view.html(), /stopped before its first step/);
  assert.match(view.html(), /<code>progress\.load<\/code> during startup/);
  assert.doesNotMatch(view.html(), /checked your toolchains/);
});

test("Try again reruns the guide in its old terminal, and the step shows once the tool is fixed", async () => {
  const root = course({ languages: ["rust"], state: missingTool() });
  const shellPid = process.pid; // a live process standing in for the terminal's shell
  const former = fakeTerminal(TERMINAL_NAME, shellPid);
  const fake = fakeVscode(root, { terminals: [former] });
  activate(fake);
  const view = show(fake);
  await settle();

  // Still missing: the guide reruns and writes the very same problems.
  await view.click("start");
  assert.deepEqual(fake.created, []);
  assert.deepEqual(former.sent, [`cd '${root}' && ./scripts/guide`]);
  assert.match(view.html(), /Starting the guide/);
  writeState(root, missingTool());
  refresh(fake);
  assert.match(view.html(), /Something needs fixing first/);
  assert.match(view.html(), /Rust isn/);

  // The learner installs Rust and tries again, in the same terminal.
  await view.click("start");
  assert.equal(former.sent.length, 2);
  assert.equal(former.sent[1], `cd '${root}' && ./scripts/guide`);
  assert.deepEqual(fake.created, []);
  writeState(root, readyStep(shellPid));
  refresh(fake);
  assert.match(view.html(), /Step 1 of 5: Read your teammate's tests/);

  // The running guide is found by its process ID, so the buttons reach it.
  await view.click("key", "h");
  assert.equal(former.sent[2], "h");
});

test("state left by a guide that died shows as stopped, and opening the course restarts it in the background", async () => {
  const root = course({ languages: ["rust"], state: readyStep(deadPid()) });
  const restored = fakeTerminal(TERMINAL_NAME, deadPid());
  const fake = fakeVscode(root, { terminals: [restored] });
  activate(fake);
  const view = show(fake);
  assert.match(view.html(), /The guide isn't running/);
  assert.doesNotMatch(view.html(), /Step 1 of 5/);

  await settle();
  assert.deepEqual(restored.sent, [`cd '${root}' && ./scripts/guide`]);
  assert.equal(restored.shown, 0);
  assert.match(view.html(), /Starting the guide/);
});

test("corrupt progress reaches Python on open, and Try again still runs after it is moved aside", async () => {
  const root = course();
  const progressFile = path.join(root, ".guide-progress.json");
  fs.writeFileSync(progressFile, "{broken");
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();
  assert.equal(fake.created.length, 1);
  const terminal = fake.created[0];
  assert.deepEqual(terminal.sent, ["./scripts/guide"]);
  const problem = {
    version: 1, status: "problems", problems: ["Back up and repair your progress."],
    error: { code: "progress.load", stage: "startup" },
  };
  writeState(root, problem);
  refresh(fake);
  assert.match(view.html(), /progress\.load/);
  assert.equal(fs.readFileSync(progressFile, "utf8"), "{broken");

  fs.renameSync(progressFile, `${progressFile}.backup`);
  await view.click("start");
  assert.equal(terminal.sent.length, 2);
  assert.equal(terminal.sent[1], `cd '${root}' && ./scripts/guide`);
  writeState(root, { version: 1, status: "setup", pids: [process.pid] });
  refresh(fake);
  assert.match(view.html(), /guide is asking which languages/);
  writeJson(root, ".guide-progress.json", { languages: ["rust"] });
  writeState(root, readyStep(process.pid));
  refresh(fake);
  assert.match(view.html(), /Step 1 of 5/);
  assert.equal(fs.readFileSync(`${progressFile}.backup`, "utf8"), "{broken");
});

test("a Python bootstrap problem before language selection can be retried", async () => {
  const root = course({ state: {
    version: 1, status: "problems", problems: ["Install Python first."],
    error: { code: "runtime.python", stage: "bootstrap" },
  } });
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();
  assert.match(view.html(), /runtime\.python/);
  await view.click("start");
  assert.equal(fake.created.length, 1);
  assert.deepEqual(fake.created[0].sent, ["./scripts/guide"]);
});

test("the picker's Start runs the guide in the background; Show terminal and Full output bring it forward", async () => {
  const root = course();
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();
  assert.match(view.html(), /We recommend <b>one: the language you know best<\/b>/);
  assert.match(view.html(), /Each extra language repeats every lesson/);
  assert.deepEqual(fake.created, []);

  await view.click("choose", "rust python");
  assert.equal(fake.created.length, 1);
  const terminal = fake.created[0];
  assert.equal(terminal.name, TERMINAL_NAME);
  assert.equal(terminal.options.cwd, root);
  assert.deepEqual(terminal.options.env, { GUIDE_PANEL: "1" });
  assert.deepEqual(terminal.sent, ["./scripts/guide start rust python && ./scripts/guide"]);
  assert.equal(terminal.shown, 0);
  assert.match(view.html(), /Starting the guide/);

  await view.click("terminal");
  assert.equal(terminal.shown, 1);

  writeJson(root, ".guide-progress.json", { languages: ["rust", "python"] });
  writeState(root, readyStep(process.pid));
  refresh(fake);
  await view.click("key", "o");
  assert.equal(terminal.sent[terminal.sent.length - 1], "o");
  assert.equal(terminal.shown, 2);
});

test("the picker ignores anything but course languages, each once", async () => {
  const root = course();
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();
  await view.click("choose", "rust rust");
  await view.click("choose", "rust; rm -rf /");
  assert.deepEqual(fake.created, []);
});
