// Run: node --test "extensions/guide-panel/test/*.test.js"

"use strict";

const assert = require("node:assert/strict");
const { test } = require("node:test");
const { render, paragraphs, checklistStateKey, resolveCheckStatus } = require("../render");

function sampleJourney(overrides = {}) {
  return {
    guided_lessons: 5,
    total_lessons: 10,
    lessons: [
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
    ...overrides,
  };
}

function state(overrides = {}) {
  return {
    version: 1,
    status: "ready",
    pids: [1234],
    lesson: { number: 1, of: 10, title: "Filament math" },
    language: "PHP",
    progress: { done: 0, total: 20 },
    step: {
      number: 1,
      of: 5,
      title: "Read your teammate's tests",
      kind: "read",
      check_status: "reading",
      intro: "This lesson teaches TDD.\n\nThe setup: a teammate wrote tests.",
      task: "Before any code, read the tests\nyou've been handed.",
      next: "Next: open lessons/01-filament-math/php/test.php. No code yet.",
      how_this_works: "How this works: red.\nStuck? Type h.",
      checklist: ['Read "The problem"', "Find the first test"],
    },
    files: {
      readme: "lessons/01-filament-math/README.md",
      tests: "lessons/01-filament-math/php/test.php",
      edit: "lessons/01-filament-math/php/filament.php",
    },
    files_open: true,
    hints: { shown: [], total: 0 },
    results: {
      ran: true,
      passing: 0,
      failing: [{ name: "one metre weighs about 3 g", message: "TODO: implement filament_grams" }],
      tests: [
        { name: "one metre weighs about 3 g", passed: false, message: "TODO: implement filament_grams" },
      ],
      notice: "These fail because there's no code yet.",
      tone: "quiet",
    },
    ...overrides,
  };
}

test("in Restricted Mode it asks for trust instead of showing the step", () => {
  const html = render(state(), { trusted: false });
  assert.match(html, /Trust this folder to start/);
  assert.match(html, /data-action="trust"/);
  assert.doesNotMatch(html, /Step 1 of 5/);
});

test("while the guide asks for languages, the panel points to its terminal", () => {
  const html = render({ version: 1, status: "setup", pids: [1] });
  assert.match(html, /asking which languages/);
  assert.match(html, /data-action="terminal"/);
});

test("before any languages are chosen, it shows the language picker", () => {
  const html = render(null, { needsLanguages: true });
  assert.match(html, /strongest first/);
  for (const id of ["php", "python", "ts", "rust"]) {
    assert.ok(html.includes(`data-pick="${id}"`), id);
  }
  assert.match(html, /data-action="choose" id="choose" disabled/);
});

test("a running guide wins over the picker", () => {
  const html = render(state(), { needsLanguages: true });
  assert.match(html, /Step 1 of 5/);
});

test("toolchain problems are listed with a way to try again", () => {
  const html = render({ version: 1, status: "problems", problems: ["Rust: cargo not found"] });
  assert.match(html, /Something needs fixing first/);
  assert.match(html, /Rust: cargo not found/);
  assert.match(html, /data-action="start"/);
});

test("a stopped guide offers to start it", () => {
  const html = render({ version: 1, status: "stopped" });
  assert.match(html, /isn't running/);
  assert.match(html, /data-action="start"/);
});

test("right after Start it says the guide is starting, with no second Start button", () => {
  for (const html of [
    render({ version: 1, status: "stopped" }, { starting: true }),
    render(null, { starting: true, needsLanguages: true }),
    render({ version: 1, status: "starting", pids: [1] }),
  ]) {
    assert.match(html, /Starting the guide/);
    assert.match(html, /data-action="terminal"/);
    assert.doesNotMatch(html, /data-action="start"/);
  }
});

test("no state file at all also offers to start the guide", () => {
  assert.match(render(null), /data-action="start"/);
});

test("finishing every step says so even on legacy state without journey", () => {
  const html = render({ version: 1, status: "all-done" });
  assert.match(html, /finished every guided step/);
  assert.match(html, /\.\/scripts\/check/);
  assert.match(html, /\.\/scripts\/guide back/);
  assert.match(html, /data-action="terminal"/);
});

test("the step shows its course identity, lesson, language, title, intro, task and next line", () => {
  const html = render(state());
  assert.match(html, /Measure Twice/);
  assert.match(html, /<span class="masthead-chip">PHP<\/span>/);
  assert.match(html, /Lesson 01 of 10/);
  assert.match(html, /Filament math/);
  assert.match(html, /Step 1 of 5: Read your teammate's tests/);
  assert.match(html, /This lesson teaches TDD\./);
  assert.match(html, /Before any code, read the tests you've been handed\./);
  assert.match(html, /Next: open lessons\/01-filament-math\/php\/test\.php/);
});

test("each file gets an open button", () => {
  const html = render(state());
  for (const file of ["README.md", "php/test.php", "php/filament.php"]) {
    assert.ok(html.includes(`data-action="open" data-value="lessons/01-filament-math/${file}"`), file);
  }
});

test("a read step has its checklist and a done button that types d", () => {
  const html = render(state());
  assert.match(html, /data-check="1"/);
  assert.match(html, /data-action="key" data-value="d"/);
});

test("a finished passing step shows a green completion sheet, You practised, Next up, and Next button", () => {
  const html = render(
    state({
      step: {
        ...state().step,
        key: "01.2:php",
        kind: "check",
        done: true,
        check_status: "passing",
        learned: "turning a formula into code, and red → green",
        next_up: {
          title: "Length from a weight",
          language: "PHP",
          lesson_title: "Filament math",
        },
      },
      results: {
        ran: true,
        passing: 1,
        failing: [],
        tests: [{ name: "one metre weighs about 3 g", passed: true, message: "" }],
        notice: "",
        tone: "quiet",
      },
    }),
  );
  assert.match(html, /sheet--done/);
  assert.match(html, /This step is done/);
  assert.match(html, /You practised:<\/span> turning a formula into code, and red → green/);
  assert.match(html, /Next up:<\/span> Length from a weight/);
  assert.match(html, /\(Filament math, PHP\)/);
  assert.match(html, /Good stopping point/);
  assert.match(html, /data-action="key" data-value="n"/);
  assert.doesNotMatch(render(state()), /data-value="n"/);
});

test("a finished step on the final guided exercise says so when next_up is null", () => {
  const html = render(
    state({
      step: {
        ...state().step,
        key: "05.4:php",
        kind: "check",
        done: true,
        check_status: "passing",
        learned: "rejecting negative input without mutating state",
        next_up: null,
      },
      results: {
        ran: true,
        passing: 1,
        failing: [],
        tests: [{ name: "rejects negative grams", passed: true, message: "" }],
        notice: "",
        tone: "quiet",
      },
    }),
  );
  assert.match(html, /Final guided step/);
  assert.match(html, /data-action="key" data-value="n"/);
});

test("historical done with latest failing check is shown honestly without a false green checkmark", () => {
  const html = render(
    state({
      step: {
        ...state().step,
        key: "01.2:php",
        kind: "check",
        done: true,
        check_status: "failing",
        learned: "turning a formula into code",
        next_up: { title: "Length from a weight", language: "PHP", lesson_title: "Filament math" },
      },
    }),
  );
  assert.match(html, /sheet--drift/);
  assert.match(html, /Completed earlier/);
  assert.match(html, /Latest check failing/);
  assert.doesNotMatch(html, /This step is done/);
  assert.match(html, /You practised:<\/span> turning a formula into code/);
  assert.match(html, /Next up:<\/span> Length from a weight/);
  assert.match(html, /data-action="key" data-value="n"/);
  // Failing diagnostics stay visible directly, not hidden behind a collapsed disclosure.
  assert.doesNotMatch(html, /data-disclosure="tests"/);
  assert.match(html, /TODO: implement filament_grams/);
});

test("historical completion with passing tests below a new count retains honest feedback", () => {
  const html = render(state({
    step: { ...state().step, done: true, kind: "tests-first", check_status: "needs-tests" },
    results: { ran: true, passing: 3, failing: [], tests: [
      { name: "enclosure case", passed: true, message: "" },
    ], notice: "Found 3 tests; write at least 5.", tone: "quiet" },
  }));
  assert.match(html, /Completed earlier/);
  assert.match(html, /More tests requested/);
  assert.match(html, /earlier completion is kept/);
  assert.doesNotMatch(html, /Latest check failing|latest check failed/);
  assert.match(html, /data-action="key" data-value="n"/);
});

test("revisited reading step with passing status does not claim red tests", () => {
  const html = render(state({
    step: { ...state().step, done: true, kind: "read", check_status: "passing" },
    results: { ran: true, passing: 1, failing: [], tests: [
      { name: "example", passed: true, message: "" },
    ], notice: "", tone: "quiet" },
  }));
  assert.match(html, /status-pill--passing/);
  assert.doesNotMatch(html, /stay red on purpose|Intentional red/);
});

test("historical done with unavailable latest check shows honest unavailable status", () => {
  const html = render(
    state({
      step: {
        ...state().step,
        key: "01.2:php",
        kind: "check",
        done: true,
        check_status: "unavailable",
      },
      results: {
        ran: false,
        passing: 0,
        failing: [],
        tests: [],
        notice: 'No tests for this step ran. The code may not compile: click "Full test output" to see why.',
        tone: "bad",
      },
    }),
  );
  assert.match(html, /sheet--unavailable/);
  assert.match(html, /Completed earlier/);
  assert.match(html, /Latest check unavailable/);
  assert.match(html, /status-pill--unavailable">Check unavailable/);
  assert.doesNotMatch(html, /This step is done/);
  assert.match(html, /data-action="key" data-value="n"/);
});

test("historical done while tests are re-running does not prematurely claim passing", () => {
  const html = render(
    state({
      status: "testing",
      step: {
        ...state().step,
        key: "01.2:php",
        kind: "check",
        done: true,
        check_status: "testing",
      },
      results: null,
    }),
  );
  assert.match(html, /sheet--testing/);
  assert.match(html, /Completed earlier/);
  assert.match(html, /Checking now/);
  assert.match(html, /Running the tests/);
  assert.doesNotMatch(html, /This step is done/);
});

test("read step intentional red shows calm reading status with no false warning", () => {
  const activeRead = render(
    state({
      step: {
        ...state().step,
        key: "01.1:php",
        kind: "read",
        done: false,
        check_status: "reading",
      },
    }),
  );
  assert.match(activeRead, /status-pill--reading">Intentional red/);
  assert.doesNotMatch(activeRead, /status-pill--failing/);
  assert.doesNotMatch(activeRead, /status-pill--unavailable/);
  assert.match(activeRead, /one metre weighs about 3 g/);

  const doneRead = render(
    state({
      step: {
        ...state().step,
        key: "01.1:php",
        kind: "read",
        done: true,
        check_status: "reading",
        learned: "reading tests as the spec, before writing code",
      },
    }),
  );
  assert.match(doneRead, /sheet--done/);
  assert.match(doneRead, /This step is done/);
  assert.match(doneRead, /stay red on purpose/);
  assert.doesNotMatch(doneRead, /sheet--drift/);
  assert.doesNotMatch(doneRead, /Latest check failing/);
});

test("active unavailable check surfaces clearly with stable error detail and never reads as passing or intentional red", () => {
  const html = render(
    state({
      error: { code: "runner.timeout", stage: "check" },
      step: {
        ...state().step,
        key: "02.1:rust",
        kind: "check",
        done: false,
        check_status: "unavailable",
      },
      results: {
        ran: false,
        passing: 0,
        failing: [],
        tests: [],
        notice: "The test run timed out. Nothing was recorded.",
        tone: "bad",
      },
    }),
  );
  assert.match(html, /status-pill--unavailable">Check unavailable/);
  assert.match(html, /notice-unavailable">The test run timed out\. Nothing was recorded\./);
  assert.match(html, /<code>runner\.timeout<\/code> during check/);
  assert.doesNotMatch(html, /Intentional red/);
  assert.doesNotMatch(html, /status-pill--passing/);
});

test("workshop purpose stays visible on resume even when step.intro is absent", () => {
  const html = render(
    state({
      lesson: { number: 2, of: 10, title: "Nozzle temperature" },
      step: {
        ...state().step,
        key: "02.2:php",
        number: 2,
        of: 3,
        title: "Test first: needs_enclosure",
        kind: "tests-first",
        intro: null,
        purpose: "Make boundary decisions and write enclosure tests",
        checklist: [],
      },
    }),
  );
  assert.match(html, /class="lesson-purpose">Make boundary decisions and write enclosure tests<\/p>/);
  assert.doesNotMatch(html, /Lesson background/);

  // Also falls back to the active lesson's purpose in state.journey when step.purpose is omitted.
  const viaJourney = render(
    state({
      lesson: { number: 2, of: 10, title: "Nozzle temperature" },
      journey: sampleJourney(),
      step: {
        ...state().step,
        key: "02.2:php",
        number: 2,
        of: 3,
        title: "Test first: needs_enclosure",
        kind: "tests-first",
        intro: null,
        checklist: [],
      },
    }),
  );
  assert.match(viaJourney, /class="lesson-purpose">Make boundary decisions and write enclosure tests<\/p>/);
});

test("journey renders actual 01-05 of 10 coverage and finite per-lesson receipts without gamified currency", () => {
  const html = render(
    state({
      lesson: { number: 2, of: 10, title: "Nozzle temperature" },
      language: "Python",
      progress: { done: 6, total: 19 },
      journey: sampleJourney(),
      step: {
        ...state().step,
        key: "02.2:python",
        number: 2,
        of: 3,
        title: "Test first: needs_enclosure",
        kind: "tests-first",
        intro: null,
        purpose: "Make boundary decisions and write enclosure tests",
        checklist: [],
      },
    }),
  );
  assert.match(html, /Guided 01–05 of 10/);
  assert.match(html, /6\/19 steps/);
  assert.match(html, /Workshop log/);
  assert.match(html, /ruler-cell--complete/);
  assert.match(html, /ruler-cell--active[^>]*aria-current="step"/);
  assert.match(html, /5\/5 done/);
  assert.match(html, /1\/3/);
  assert.match(html, /0\/4/);
  assert.match(html, /Lessons 06–10 aren't guided yet/);
  assert.doesNotMatch(html, /\b(XP|streak|coins|points|gems|badges)\b/i);
});

test("all-done with journey opens workshop receipts and states honest coverage and scope", () => {
  const completedJourney = sampleJourney({
    lessons: sampleJourney().lessons.map((l) => ({ ...l, done: l.total, active: false })),
  });
  const html = render({
    version: 1,
    status: "all-done",
    progress: { done: 19, total: 19 },
    journey: completedJourney,
  });
  assert.match(html, /finished every guided step/);
  assert.match(html, /Guided 01–05 of 10/);
  assert.match(html, /data-disclosure="journey" open/);
  assert.match(html, /record completed guided steps, not mastery/i);
  assert.match(html, /5\/5 done/);
  assert.match(html, /4\/4 done/);
  assert.match(html, /Lessons 06–10 aren't guided yet/);
  assert.match(html, /\.\/scripts\/check/);
});

test("verbose intro and passing completed test lists collapse behind native details while primary cues stay visible", () => {
  const html = render(
    state({
      step: {
        ...state().step,
        key: "01.2:php",
        kind: "check",
        done: true,
        check_status: "passing",
      },
      results: {
        ran: true,
        passing: 2,
        failing: [],
        tests: [
          { name: "first passing test", passed: true, message: "" },
          { name: "second passing test", passed: true, message: "" },
        ],
        notice: "",
        tone: "quiet",
      },
    }),
  );
  assert.match(html, /<details class="disclosure intro-disclosure" data-disclosure="intro"><summary>Lesson background<\/summary>/);
  assert.match(html, /<details class="disclosure tests-disclosure" data-disclosure="tests" data-has-failures="false"><summary>Show 2 passing tests<\/summary>/);
  assert.match(html, /<details class="disclosure how-disclosure" data-disclosure="how"><summary>How this guide works<\/summary>/);
  assert.match(html, /first passing test/);
  assert.match(html, /second passing test/);
  assert.match(html, /Next: open lessons\/01-filament-math\/php\/test\.php/);
});

test("checklistStateKey tracks engine step.key and language rather than heading text", () => {
  const phpL1 = checklistStateKey(
    state({
      language: "PHP",
      step: { ...state().step, key: "01.4:php", title: "Refactor" },
    }),
  );
  const rustL1 = checklistStateKey(
    state({
      language: "Rust",
      step: { ...state().step, key: "01.4:rust", title: "Refactor" },
    }),
  );
  const phpL2 = checklistStateKey(
    state({
      language: "PHP",
      lesson: { number: 2, of: 10, title: "Nozzle temperature" },
      step: { ...state().step, key: "02.3:php", title: "Refactor" },
    }),
  );
  const phpL1Renamed = checklistStateKey(
    state({
      language: "PHP",
      step: { ...state().step, key: "01.4:php", title: "Clean up helper names" },
    }),
  );

  assert.equal(phpL1, "01.4:php|PHP");
  assert.equal(phpL1, phpL1Renamed);
  assert.notEqual(phpL1, rustL1);
  assert.notEqual(phpL1, phpL2);

  // Even an unqualified engine key stays isolated across languages.
  const barePhp = checklistStateKey(state({ language: "PHP", step: { ...state().step, key: "01.4" } }));
  const bareRust = checklistStateKey(state({ language: "Rust", step: { ...state().step, key: "01.4" } }));
  assert.notEqual(barePhp, bareRust);
});

test("resolveCheckStatus uses engine status and never grades a legacy report", () => {
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: "unavailable" } })), "unavailable");
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: "reading" } })), "reading");
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: "passing" } })), "passing");
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: "failing" } })), "failing");
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: "testing" } })), "testing");
  // A legacy report never supplies the missing authoritative status.
  assert.equal(resolveCheckStatus(state()), "reading");
  assert.equal(resolveCheckStatus(state({ step: { ...state().step, check_status: undefined },
    results: { ran: true, tests: [{ name: "a", passed: true }], tone: "good" } })), "unavailable");
  assert.equal(resolveCheckStatus(state({ status: "testing", results: null })), "testing");
  assert.equal(
    resolveCheckStatus(state({ step: { ...state().step, kind: "check", check_status: undefined }, results: { ran: false, tests: [], tone: "bad" } })),
    "unavailable",
  );
});

test("a finished read step drops its done button", () => {
  const html = render(state({ step: { ...state().step, done: true, check_status: "reading" } }));
  assert.doesNotMatch(html, /data-value="d"/);
});

test("every step but the first can go back", () => {
  assert.match(render(state()), /data-action="key" data-value="b"/);
  assert.doesNotMatch(render(state({ step: { ...state().step, first: true } })), /data-value="b"/);
});

test("a check step has no done button", () => {
  const html = render(state({ step: { ...state().step, kind: "check", checklist: [] } }));
  assert.doesNotMatch(html, /data-value="d"/);
});

test("failures show their name and message", () => {
  const html = render(state());
  assert.match(html, /one metre weighs about 3 g/);
  assert.match(html, /TODO: implement filament_grams/);
  assert.match(html, /class="quiet">These fail because there's no code yet\./);
});

test("every test in the step is listed, passing ones too, in the guide's order", () => {
  const tests = [
    { name: "one metre weighs about 3 g", passed: true, message: "" },
    { name: "zero length weighs nothing", passed: false, message: "expected 0, got 2.5" },
    { name: "much heavier", passed: true, message: "" },
  ];
  const html = render(state({ results: { ran: true, tests, notice: "", tone: "quiet" } }));
  assert.match(html, /2 of 3 passing/);
  const names = [...html.matchAll(/<li><span class="(good|bad)">[✓✗]<\/span> ([^<]+)/g)];
  assert.deepEqual(
    names.map((m) => [m[1], m[2]]),
    [
      ["good", "one metre weighs about 3 g"],
      ["bad", "zero length weighs nothing"],
      ["good", "much heavier"],
    ],
  );
  assert.match(html, /expected 0, got 2\.5/);
});

test("when every test passes, the count says so in green", () => {
  const tests = [{ name: "a", passed: true, message: "" }];
  const html = render(state({ results: { ran: true, tests, notice: "", tone: "quiet" } }));
  assert.match(html, /<p class="good">1 of 1 passing<\/p>/);
});

test("while the tests run, it says so instead of showing old results", () => {
  const html = render(state({ status: "testing", results: null }));
  assert.match(html, /Running the tests/);
});

test("the hint button counts down and stops when hints run out", () => {
  const some = render(state({ hints: { shown: ["Look at the formula."], total: 3 } }));
  assert.match(some, /Hint 1:<\/b> Look at the formula\./);
  assert.match(some, /Show a hint \(2 left\)/);
  const none = render(state({ hints: { shown: ["a", "b", "c"], total: 3 } }));
  assert.match(none, /No more hints/);
});

test("text from the guide and every new additive contract field is escaped and sanitized", () => {
  const xss = '<script>alert("x")</script>';
  const html = render(
    state({
      language: `PHP"${xss}`,
      journey: sampleJourney({
        lessons: [
          {
            number: 1,
            title: `Lesson ${xss}`,
            purpose: `Purpose ${xss}`,
            done: 1,
            total: 2,
            active: true,
          },
        ],
      }),
      step: {
        ...state().step,
        key: `01.1:${xss}`,
        title: xss,
        done: true,
        check_status: "passing",
        purpose: `Resume ${xss}`,
        learned: `Learned ${xss}`,
        next_up: {
          title: `Next ${xss}`,
          lesson_title: `NextLesson ${xss}`,
          language: `Lang ${xss}`,
        },
      },
      results: {
        ran: true,
        passing: 1,
        failing: [],
        tests: [{ name: `Test ${xss}`, passed: true, message: "" }],
        notice: `Notice ${xss}`,
        tone: 'good" onclick="alert(1)',
      },
    }),
  );
  assert.doesNotMatch(html, /<script>/);
  assert.doesNotMatch(html, /onclick=/);
  assert.match(html, /&lt;script&gt;alert\(&quot;x&quot;\)&lt;\/script&gt;/);
  // Invalid tone falls back safely to "quiet".
  assert.match(html, /<p class="quiet">Notice &lt;script&gt;/);
});

test("wrapped lines join into paragraphs; blank lines split them", () => {
  assert.equal(paragraphs("one\ntwo\n\nthree"), "<p>one two</p><p>three</p>");
});
