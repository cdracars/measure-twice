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
const vm = require("node:vm");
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

function sampleJourney(lessons) {
  return {
    guided_lessons: 5,
    total_lessons: 10,
    lessons: lessons || [
      {
        number: 1,
        title: "Filament math",
        purpose: "Convert filament length and weight for job estimates",
        done: 5,
        total: 5,
        active: false,
      },
      {
        number: 2,
        title: "Nozzle temperature",
        purpose: "Make boundary decisions and write enclosure tests",
        done: 1,
        total: 3,
        active: true,
      },
      {
        number: 3,
        title: "Spool",
        purpose: "Encapsulate inventory and test changes in state",
        done: 0,
        total: 4,
        active: false,
      },
      {
        number: 4,
        title: "Material",
        purpose: "Replace free-form strings with a closed set",
        done: 0,
        total: 3,
        active: false,
      },
      {
        number: 5,
        title: "Bad input",
        purpose: "Reject invalid input and protect inventory on failure",
        done: 0,
        total: 4,
        active: false,
      },
    ],
  };
}

test("webview document enforces strict CSP, accessibility, reduced motion, themes, and zero external requests", async () => {
  const root = course({ languages: ["python"], state: readyStep(process.pid) });
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();

  const doc = view.webview.html;
  assert.match(doc, /Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-[^']+';"/);
  assert.match(doc, /@media \(prefers-reduced-motion: reduce\)/);
  assert.match(doc, /:focus-visible/);
  assert.match(doc, /body\.vscode-high-contrast/);
  assert.match(doc, /body\.vscode-high-contrast-light/);
  assert.doesNotMatch(doc, /https?:\/\//i);
  assert.doesNotMatch(doc, /@import\b|@font-face\b|\burl\(/i);
});

test("small semantic text remains legible against a light notebook surface", async () => {
  const fake = fakeVscode(course());
  activate(fake);
  const view = show(fake);
  await settle();
  const css = view.webview.html.match(/body\.vscode-light\s*\{([^}]+)\}/)[1];
  const colors = [...css.matchAll(/#[0-9a-f]{6}/gi)];
  assert.equal(colors.length, 3);
  for (const color of colors) {
    const channels = color[0].slice(1).match(/../g).map((hex) => parseInt(hex, 16) / 255);
    const linear = channels.map((c) => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    const luminance = linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
    assert.ok(1.05 / (luminance + 0.05) >= 4.5, `${color[0]} lacks small-text contrast`);
  }
});

test("real activation renders additive contract transitions: reading, passing completion, historical-done drift, and all-done", async () => {
  const shellPid = process.pid;
  const terminal = fakeTerminal(TERMINAL_NAME, shellPid);
  const base = {
    version: 1,
    status: "ready",
    pids: [shellPid],
    lesson: { number: 2, of: 10, title: "Nozzle temperature" },
    language: "Python",
    progress: { done: 6, total: 19 },
    journey: sampleJourney(),
    step: {
      key: "02.1:python",
      number: 1,
      of: 3,
      title: "Too cold, ok, too hot",
      kind: "check",
      purpose: "Make boundary decisions and write enclosure tests",
      intro: null,
      task: "Make the nozzle_verdict tests pass.",
      next: "Next: edit lessons/02-nozzle-temperature/python/temperature.py and save.",
      checklist: [],
      done: false,
      check_status: "failing",
      learned: "branching with match, and why tests sit on the boundaries",
      next_up: {
        title: "Test first: needs_enclosure",
        language: "Python",
        lesson_title: "Nozzle temperature",
      },
    },
    files: {
      readme: "lessons/02-nozzle-temperature/README.md",
      tests: "lessons/02-nozzle-temperature/python/test_temperature.py",
      edit: "lessons/02-nozzle-temperature/python/temperature.py",
    },
    hints: { shown: [], total: 3 },
    results: {
      ran: true,
      passing: 0,
      failing: [{ name: "pla lower boundary", message: "AssertionError: expected ok" }],
      tests: [{ name: "pla lower boundary", passed: false, message: "AssertionError: expected ok" }],
      notice: "",
      tone: "quiet",
    },
  };

  const root = course({ languages: ["python"], state: base });
  const fake = fakeVscode(root, { terminals: [terminal] });
  activate(fake);
  const view = show(fake);
  await settle();

  // Resuming on lesson 02 shows workshop purpose, 01-05 of 10 coverage, and failing diagnostic.
  assert.match(view.html(), /Guided 01–05 of 10/);
  assert.match(view.html(), /Make boundary decisions and write enclosure tests/);
  assert.match(view.html(), /AssertionError: expected ok/);
  assert.match(view.html(), /data-step-key="02\.1:python\|Python"/);

  // Tests pass and engine marks step done: completion card shows You practised, Next up, and manual Next.
  writeState(root, {
    ...base,
    step: { ...base.step, done: true, check_status: "passing" },
    results: {
      ran: true,
      passing: 1,
      failing: [],
      tests: [{ name: "pla lower boundary", passed: true, message: "" }],
      notice: "",
      tone: "quiet",
    },
  });
  refresh(fake);
  assert.match(view.html(), /This step is done/);
  assert.match(view.html(), /You practised:<\/span> branching with match/);
  assert.match(view.html(), /Next up:<\/span> Test first: needs_enclosure/);
  assert.match(view.html(), /Good stopping point/);
  await view.click("key", "n");
  assert.equal(terminal.sent[terminal.sent.length - 1], "n");

  // Learner breaks code later while step remains historically done: honest drift, no green checkmark.
  writeState(root, {
    ...base,
    step: { ...base.step, done: true, check_status: "failing" },
  });
  refresh(fake);
  assert.match(view.html(), /Completed earlier/);
  assert.match(view.html(), /Latest check failing/);
  assert.doesNotMatch(view.html(), /This step is done/);
  assert.match(view.html(), /AssertionError: expected ok/);
  await view.click("key", "n");
  assert.equal(terminal.sent[terminal.sent.length - 1], "n");

  // All guided lessons complete: workshop receipts open by default with honest 06-10 continuation.
  writeState(root, {
    version: 1,
    status: "all-done",
    progress: { done: 19, total: 19 },
    journey: sampleJourney(sampleJourney().lessons.map((l) => ({ ...l, done: l.total, active: false }))),
  });
  refresh(fake);
  assert.match(view.html(), /finished every guided step/);
  assert.match(view.html(), /data-disclosure="journey" open/);
  assert.match(view.html(), /Lessons 06–10 aren't guided yet/);
});

// Minimal DOM harness that executes the real inline webview <script> from
// GuidePanel.page() to test checklist persistence and disclosure behavior.
function runWebviewScript(pageHtml, initialState) {
  const match = pageHtml.match(/<script nonce="[^"]+">([\s\S]*?)<\/script>/);
  assert.ok(match, "expected inline webview script");
  let persistedState = initialState;
  const posted = [];
  const windowListeners = {};
  const appListeners = {};
  let parsedRoot = null;
  let parsedChecks = [];
  let parsedDetails = [];

  function decodeAttr(value) {
    return value.replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  }

  function parseHtml(html) {
    const keyMatch = html.match(/data-step-key="([^"]*)"/);
    parsedRoot = keyMatch ? { dataset: { stepKey: decodeAttr(keyMatch[1]) } } : null;
    parsedChecks = [...html.matchAll(/<input[^>]*data-check="([^"]+)"[^>]*>/g)].map((m) => {
      const box = {
        dataset: { check: m[1] },
        checked: false,
        closest(selector) {
          return selector === "input[data-check]" ? box : null;
        },
      };
      return box;
    });
    parsedDetails = [...html.matchAll(/<details([^>]*)>/g)].map((m) => {
      const attrs = m[1];
      const disc = attrs.match(/data-disclosure="([^"]+)"/);
      const hasFail = attrs.match(/data-has-failures="([^"]+)"/);
      return {
        tagName: "DETAILS",
        dataset: {
          disclosure: disc ? disc[1] : undefined,
          hasFailures: hasFail ? hasFail[1] : undefined,
        },
        open: /\bopen\b/.test(attrs),
      };
    });
  }

  const app = {
    _html: "",
    set innerHTML(html) {
      this._html = html;
      parseHtml(html);
    },
    get innerHTML() {
      return this._html;
    },
    querySelector(selector) {
      if (selector === "[data-step-key]") return parsedRoot;
      return null;
    },
    querySelectorAll(selector) {
      if (selector === "input[data-check]") return parsedChecks;
      if (selector === "details[data-disclosure]") return parsedDetails;
      return [];
    },
    addEventListener(type, fn) {
      appListeners[type] = appListeners[type] || [];
      appListeners[type].push(fn);
    },
  };

  const context = {
    acquireVsCodeApi: () => ({
      getState: () => persistedState,
      setState: (next) => {
        persistedState = next;
      },
      postMessage: (msg) => posted.push(msg),
    }),
    document: {
      getElementById: (id) => (id === "app" ? app : null),
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => ({ textContent: "" }),
    },
    window: {
      addEventListener(type, fn) {
        windowListeners[type] = windowListeners[type] || [];
        windowListeners[type].push(fn);
      },
    },
  };
  vm.runInNewContext(match[1], context);

  return {
    render(html) {
      for (const fn of windowListeners.message || []) {
        fn({ data: { type: "render", html } });
      }
    },
    checks: () => parsedChecks,
    details: () => parsedDetails,
    toggleCheck(index, checked) {
      const box = parsedChecks[index];
      assert.ok(box, `missing checkbox ${index}`);
      box.checked = checked;
      for (const fn of appListeners.change || []) fn({ target: box });
    },
    toggleDisclosure(name, open) {
      const el = parsedDetails.find((d) => d.dataset.disclosure === name);
      assert.ok(el, `missing disclosure ${name}`);
      el.open = open;
      for (const fn of appListeners.toggle || []) fn({ target: el });
    },
    state: () => persistedState,
    posted: () => posted,
  };
}

test("webview checklist state keys on engine step.key + language, ignores legacy heading ticks, and preserves disclosures on same step", async () => {
  const shellPid = process.pid;
  function refactorState({ key, lessonNum, stepNum, stepOf, language, title = "Refactor", intro = null }) {
    return {
      version: 1,
      status: "ready",
      pids: [shellPid],
      lesson: { number: lessonNum, of: 10, title: lessonNum === 1 ? "Filament math" : "Nozzle temperature" },
      language,
      progress: { done: 3, total: 19 },
      step: {
        key,
        number: stepNum,
        of: stepOf,
        title,
        kind: "confirm",
        intro,
        task: "Clean up names.",
        next: "Next: work through the checklist.",
        checklist: ["Shared helper", "Tests still pass"],
        done: false,
        check_status: "passing",
      },
      files: { readme: "lessons/01-filament-math/README.md" },
      hints: { shown: [], total: 0 },
      results: {
        ran: true,
        passing: 1,
        failing: [],
        tests: [{ name: "all good", passed: true, message: "" }],
        notice: "",
        tone: "quiet",
      },
    };
  }

  const phpL1 = refactorState({
    key: "01.4:php",
    lessonNum: 1,
    stepNum: 4,
    stepOf: 5,
    language: "PHP",
    intro: "Paragraph one about TDD.\n\nParagraph two with details.",
  });
  const root = course({ languages: ["php", "rust"], state: phpL1 });
  const fake = fakeVscode(root);
  activate(fake);
  const view = show(fake);
  await settle();

  // Seed legacy heading-keyed v1 ticks: they must be ignored as non-authoritative.
  const webview = runWebviewScript(view.webview.html, {
    "Step 4 of 5: Refactor": { "0": true, "1": true },
  });

  webview.render(view.html());
  assert.equal(webview.checks()[0].checked, false);
  assert.equal(webview.checks()[1].checked, false);

  // Check box 0 and open the intro disclosure on 01.4:php.
  webview.toggleCheck(0, true);
  webview.toggleDisclosure("intro", true);
  assert.equal(webview.state().version, 2);
  assert.equal(webview.state().checks["01.4:php|PHP"]["0"], true);

  // Re-rendering the SAME step (even with a changed heading title) keeps both the tick and open disclosure.
  writeState(root, refactorState({
    key: "01.4:php",
    lessonNum: 1,
    stepNum: 4,
    stepOf: 5,
    language: "PHP",
    title: "Refactor helpers",
    intro: "Paragraph one about TDD.\n\nParagraph two with details.",
  }));
  refresh(fake);
  webview.render(view.html());
  assert.equal(webview.checks()[0].checked, true);
  assert.equal(webview.checks()[1].checked, false);
  assert.equal(webview.details().find((d) => d.dataset.disclosure === "intro").open, true);

  // Switching to Rust for the same lesson/heading does NOT inherit PHP's ticks and resets disclosures.
  writeState(root, refactorState({
    key: "01.4:rust",
    lessonNum: 1,
    stepNum: 4,
    stepOf: 5,
    language: "Rust",
    intro: "Paragraph one about TDD.\n\nParagraph two with details.",
  }));
  refresh(fake);
  webview.render(view.html());
  assert.equal(webview.checks()[0].checked, false);
  assert.equal(webview.details().find((d) => d.dataset.disclosure === "intro").open, false);

  // Switching to Lesson 02 Refactor in PHP also stays isolated.
  writeState(root, refactorState({
    key: "02.3:php",
    lessonNum: 2,
    stepNum: 3,
    stepOf: 3,
    language: "PHP",
  }));
  refresh(fake);
  webview.render(view.html());
  assert.equal(webview.checks()[0].checked, false);

  // Returning to 01.4:php restores PHP's saved tick.
  writeState(root, phpL1);
  refresh(fake);
  webview.render(view.html());
  assert.equal(webview.checks()[0].checked, true);
  assert.equal(webview.checks()[1].checked, false);
});
