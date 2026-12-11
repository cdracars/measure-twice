// Turns the guide's state (.guide-state.json, written by scripts/guide.py) into
// the panel's HTML. No VS Code API here, so it can be tested with plain Node.

"use strict";

const LANGUAGES = [
  ["php", "PHP"],
  ["python", "Python"],
  ["ts", "TypeScript"],
  ["rust", "Rust"],
];

const CHECK_STATUSES = new Set(["passing", "failing", "needs-tests", "unavailable", "testing", "reading"]);
const VALID_TONES = new Set(["good", "bad", "quiet"]);

// Minimal inline SVG echoing media/icon.svg (a graduated ruler). Zero network requests.
const RULER_MARK =
  '<svg class="brand-mark" width="15" height="15" viewBox="0 0 24 24" fill="none" ' +
  'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" ' +
  'aria-hidden="true">' +
  '<path d="M3 17 17 3l4 4L7 21H3z"/>' +
  '<path d="m14 6 2 2M11 9l1.5 1.5M8 12l2 2M5 15l1.5 1.5"/>' +
  "</svg>";

function escape(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// Text from guide.toml is wrapped at ~80 columns; blank lines separate paragraphs.
function paragraphs(text, className = "") {
  const cls = className ? ` class="${escape(className)}"` : "";
  return String(text ?? "")
    .split(/\n\s*\n/)
    .map((p) => p.replace(/\s*\n\s*/g, " ").trim())
    .filter(Boolean)
    .map((p) => `<p${cls}>${escape(p)}</p>`)
    .join("");
}

function padLesson(value) {
  const num = Number(value);
  if (Number.isInteger(num) && num >= 0 && num < 100) {
    return String(num).padStart(2, "0");
  }
  return String(value ?? "");
}

function button(label, action, value = "", extra = "") {
  const data = value ? ` data-value="${escape(value)}"` : "";
  return `<button type="button" data-action="${escape(action)}"${data}${extra}>${escape(label)}</button>`;
}

function masthead(chip = "") {
  const badge = chip ? `<span class="masthead-chip">${escape(chip)}</span>` : "";
  return (
    `<header class="masthead">` +
    `<span class="brand">${RULER_MARK}<span class="brand-name">Measure Twice</span></span>` +
    badge +
    `</header>`
  );
}

// Stable checklist identity derived from the engine's step key and language,
// never from heading text (which can collide across languages or lessons like
// "Refactor"). Falls back to lesson/step numbers + language on legacy state.
function checklistStateKey(state) {
  if (!state || typeof state !== "object") return "";
  const step = state.step && typeof state.step === "object" ? state.step : null;
  const lang = typeof state.language === "string" ? state.language.trim() : "";
  if (step && typeof step.key === "string" && step.key.trim()) {
    const key = step.key.trim();
    return lang ? `${key}|${lang}` : key;
  }
  const lessonNum = state.lesson && state.lesson.number != null ? state.lesson.number : "0";
  const stepNum = step && step.number != null ? step.number : "0";
  return `fallback:${lessonNum}.${stepNum}|${lang}`;
}

// Python owns the check status. Older state can still be displayed, but the
// panel cannot infer a successful check from test counts or notice wording.
function resolveCheckStatus(state) {
  if (!state || state.status === "testing") return "testing";
  const step = state && state.step && typeof state.step === "object" ? state.step : null;
  if (step && typeof step.check_status === "string" && CHECK_STATUSES.has(step.check_status)) {
    return step.check_status;
  }
  return "unavailable";
}

function resolvePurpose(state) {
  const step = state && state.step;
  if (step && typeof step.purpose === "string" && step.purpose.trim()) {
    return step.purpose.trim();
  }
  const journey = state && state.journey;
  if (journey && Array.isArray(journey.lessons)) {
    const active = journey.lessons.find((item) => item && item.active);
    if (active && typeof active.purpose === "string" && active.purpose.trim()) {
      return active.purpose.trim();
    }
    const lessonNum = state.lesson && state.lesson.number;
    if (lessonNum != null) {
      const match = journey.lessons.find((item) => item && Number(item.number) === Number(lessonNum));
      if (match && typeof match.purpose === "string" && match.purpose.trim()) {
        return match.purpose.trim();
      }
    }
  }
  if (state && state.lesson && typeof state.lesson.purpose === "string" && state.lesson.purpose.trim()) {
    return state.lesson.purpose.trim();
  }
  return "";
}

function journeySummaryMeta(journey) {
  if (!journey || typeof journey !== "object") return null;
  const lessons = Array.isArray(journey.lessons) ? journey.lessons.filter((l) => l && typeof l === "object") : [];
  const totalLessons = Number.isFinite(Number(journey.total_lessons)) ? Number(journey.total_lessons) : null;
  const guidedLessons = Number.isFinite(Number(journey.guided_lessons))
    ? Number(journey.guided_lessons)
    : lessons.length || null;

  let coverageLabel = "";
  if (lessons.length > 0) {
    const first = padLesson(lessons[0].number);
    const last = padLesson(lessons[lessons.length - 1].number);
    const range = first === last ? first : `${first}–${last}`;
    coverageLabel = totalLessons ? `Guided ${range} of ${totalLessons}` : `Guided ${range}`;
  } else if (guidedLessons != null && totalLessons != null) {
    coverageLabel = `Guided ${guidedLessons} of ${totalLessons}`;
  }

  let unguidedNote = "";
  if (totalLessons != null && guidedLessons != null && guidedLessons < totalLessons) {
    const lastGuided = lessons.length > 0 ? Number(lessons[lessons.length - 1].number) : guidedLessons;
    const nextStart = Number.isFinite(lastGuided) ? lastGuided + 1 : guidedLessons + 1;
    const remainderRange =
      nextStart < totalLessons
        ? `${padLesson(nextStart)}–${padLesson(totalLessons)}`
        : padLesson(totalLessons);
    unguidedNote =
      `Lessons ${remainderRange} aren't guided yet: continue with their READMEs and ./scripts/check.`;
  }

  return { lessons, totalLessons, guidedLessons, coverageLabel, unguidedNote };
}

function journeySection(journey, { openByDefault = false, progress = null } = {}) {
  const meta = journeySummaryMeta(journey);
  if (!meta) return "";
  const { lessons, coverageLabel, unguidedNote } = meta;

  const progressText =
    progress && Number.isFinite(Number(progress.total)) && Number(progress.total) > 0
      ? `${Number(progress.done) || 0}/${Number(progress.total)} steps`
      : "";

  const rulerCells = lessons
    .map((item) => {
      const done = Math.max(0, Number(item.done) || 0);
      const total = Math.max(0, Number(item.total) || 0);
      const complete = total > 0 && done >= total;
      const active = Boolean(item.active);
      const pct = total > 0 ? Math.min(100, Math.round((100 * done) / total)) : 0;
      const num = padLesson(item.number);
      const cls = [
        "ruler-cell",
        complete ? "ruler-cell--complete" : "",
        active ? "ruler-cell--active" : "",
        !complete && done > 0 ? "ruler-cell--started" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const mark = complete ? "✓" : active ? "•" : "";
      const titleText = `Lesson ${num} ${item.title || ""}: ${done} of ${total} steps done`.trim();
      return (
        `<span class="${cls}" title="${escape(titleText)}"${active ? ' aria-current="step"' : ""}>` +
        `<span class="ruler-num">${escape(num)}</span>` +
        (mark ? `<span class="ruler-mark" aria-hidden="true">${mark}</span>` : "") +
        `<span class="ruler-fill" style="width:${pct}%"></span>` +
        `</span>`
      );
    })
    .join("");

  const lessonRows = lessons
    .map((item) => {
      const done = Math.max(0, Number(item.done) || 0);
      const total = Math.max(0, Number(item.total) || 0);
      const complete = total > 0 && done >= total;
      const active = Boolean(item.active);
      const num = padLesson(item.number);
      const rowCls = [
        "journey-row",
        complete ? "journey-row--complete" : "",
        active ? "journey-row--active" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const mark = complete
        ? '<span class="good" aria-label="Completed">✓</span>'
        : active
          ? '<span class="accent" aria-label="Current lesson">→</span>'
          : '<span class="muted" aria-hidden="true">·</span>';
      const purposeHtml =
        item.purpose && String(item.purpose).trim()
          ? `<div class="journey-purpose">${escape(item.purpose)}</div>`
          : "";
      const receiptLabel = complete ? `${done}/${total} done` : `${done}/${total}`;
      return (
        `<li class="${rowCls}"${active ? ' aria-current="step"' : ""}>` +
        `<span class="journey-lead">${mark}<span class="journey-num">${escape(num)}</span></span>` +
        `<span class="journey-body">` +
        `<span class="journey-title">${escape(item.title || "")}</span>` +
        purposeHtml +
        `</span>` +
        `<span class="journey-receipt">${escape(receiptLabel)}</span>` +
        `</li>`
      );
    })
    .join("");

  const openAttr = openByDefault ? " open" : "";
  const headerParts = [
    coverageLabel ? `<span class="journey-coverage">${escape(coverageLabel)}</span>` : "",
    progressText ? `<span class="journey-steps">${escape(progressText)}</span>` : "",
  ]
    .filter(Boolean)
    .join("");

  return (
    `<details class="journey-drawer" data-disclosure="journey"${openAttr}>` +
    `<summary class="journey-summary">` +
    `<div class="journey-meta">${headerParts}<span class="disclosure-cue">Workshop log</span></div>` +
    (rulerCells ? `<div class="ruler-strip" aria-label="Guided lesson progress">${rulerCells}</div>` : "") +
    `</summary>` +
    `<div class="journey-panel">` +
    (lessonRows ? `<ol class="journey-list">${lessonRows}</ol>` : "") +
    (unguidedNote ? `<p class="muted journey-footnote">${escape(unguidedNote)}</p>` : "") +
    `</div>` +
    `</details>`
  );
}

function formatNextUp(nextUp) {
  if (!nextUp || typeof nextUp !== "object") return "";
  const title = typeof nextUp.title === "string" ? nextUp.title.trim() : "";
  const lessonTitle = typeof nextUp.lesson_title === "string" ? nextUp.lesson_title.trim() : "";
  const language = typeof nextUp.language === "string" ? nextUp.language.trim() : "";
  if (!title && !lessonTitle) return "";

  const detailParts = [lessonTitle, language].filter(Boolean);
  const detail = detailParts.length ? ` <span class="next-up-meta">(${escape(detailParts.join(", "))})</span>` : "";
  return (
    `<p class="sheet-detail"><span class="field-label">Next up:</span> ` +
    `${escape(title || lessonTitle)}${detail}</p>`
  );
}

function completionSheet(state, checkStatus) {
  const step = state.step;
  if (!step || !step.done) return "";

  const learnedHtml =
    typeof step.learned === "string" && step.learned.trim()
      ? `<p class="sheet-detail"><span class="field-label">You practised:</span> ${escape(step.learned.trim())}</p>`
      : "";

  const nextUpHtml =
    step.next_up === null
      ? `<p class="sheet-detail"><span class="field-label">Next up:</span> Final guided step.</p>`
      : formatNextUp(step.next_up);

  const nextButton = `<div class="row sheet-actions">${button("Next step →", "key", "n")}</div>`;

  if (checkStatus === "needs-tests") {
    return (
      `<section class="sheet sheet--testing" aria-live="polite">` +
      `<div class="sheet-head"><p class="sheet-title"><b>Completed earlier</b></p>` +
      `<span class="status-pill status-pill--testing">More tests requested</span></div>` +
      `<p class="sheet-note">Your earlier completion is kept. The current guide requests more tests; the results below show whether the existing tests pass.</p>` +
      learnedHtml + nextUpHtml + nextButton + `</section>`
    );
  }

  if (checkStatus === "failing") {
    return (
      `<section class="sheet sheet--drift" aria-live="polite">` +
      `<div class="sheet-head">` +
      `<p class="sheet-title"><b>Completed earlier</b></p>` +
      `<span class="status-pill status-pill--failing">Latest check failing</span>` +
      `</div>` +
      `<p class="sheet-note">Recorded as done from an earlier run, but the latest check failed. Fix the failures below or continue when ready.</p>` +
      learnedHtml +
      nextUpHtml +
      nextButton +
      `<p class="resume-note">The guide stays pinned on this step until you move on.</p>` +
      `</section>`
    );
  }

  if (checkStatus === "unavailable") {
    return (
      `<section class="sheet sheet--unavailable" aria-live="polite">` +
      `<div class="sheet-head">` +
      `<p class="sheet-title"><b>Completed earlier</b></p>` +
      `<span class="status-pill status-pill--unavailable">Latest check unavailable</span>` +
      `</div>` +
      `<p class="sheet-note">Recorded as done from an earlier run, but the latest check could not run. Open Full test output to see why, or continue when ready.</p>` +
      learnedHtml +
      nextUpHtml +
      nextButton +
      `<p class="resume-note">The guide stays pinned on this step until you move on.</p>` +
      `</section>`
    );
  }

  if (checkStatus === "testing") {
    return (
      `<section class="sheet sheet--testing" aria-live="polite">` +
      `<div class="sheet-head">` +
      `<p class="sheet-title"><b>Completed earlier</b></p>` +
      `<span class="status-pill status-pill--testing">Checking now…</span>` +
      `</div>` +
      `<p class="sheet-note">Recorded as done from an earlier run. Re-running the tests now.</p>` +
      learnedHtml +
      nextUpHtml +
      nextButton +
      `</section>`
    );
  }

  // Passing or intentional-red reading step: legitimately complete, zero false warning.
  const readingNote =
    checkStatus === "reading"
      ? `<p class="sheet-note">The tests below stay red on purpose until you write code in the next step.</p>`
      : "";

  return (
    `<section class="sheet sheet--done" aria-live="polite">` +
    `<div class="sheet-head">` +
    `<p class="sheet-title good"><b>✓ This step is done.</b></p>` +
    (checkStatus === "reading"
      ? `<span class="status-pill status-pill--reading">Reading step</span>`
      : `<span class="status-pill status-pill--passing">Passing</span>`) +
    `</div>` +
    readingNote +
    learnedHtml +
    nextUpHtml +
    nextButton +
    `<p class="resume-note">Good stopping point. You can stop here and resume at this step later.</p>` +
    `</section>`
  );
}

function checkStatusPill(checkStatus) {
  switch (checkStatus) {
    case "passing":
      return '<span class="status-pill status-pill--passing">Passing</span>';
    case "failing":
      return '<span class="status-pill status-pill--failing">Failing</span>';
    case "needs-tests":
      return '<span class="status-pill status-pill--testing">More tests requested</span>';
    case "unavailable":
      return '<span class="status-pill status-pill--unavailable">Check unavailable</span>';
    case "reading":
      return '<span class="status-pill status-pill--reading">Intentional red</span>';
    case "testing":
    default:
      return '<span class="status-pill status-pill--testing">Running…</span>';
  }
}

function renderTestList(tests) {
  return (
    '<ul class="tests">' +
    tests
      .map((t) =>
        t.passed
          ? `<li><span class="good">✓</span> ${escape(t.name)}</li>`
          : `<li><span class="bad">✗</span> ${escape(t.name)}` +
            (t.message ? `<div class="message">${escape(t.message)}</div>` : "") +
            "</li>",
      )
      .join("") +
    "</ul>"
  );
}

function resultsSection(state, checkStatus) {
  const header =
    `<div class="section-head"><h3>Tests</h3>${checkStatusPill(checkStatus)}</div>`;

  const r = state.results || {};
  if (checkStatus === "testing") {
    return (
      `<section class="section tests-section" aria-live="polite">` +
      `${header}<p class="muted">Running the tests…</p>` +
      `</section>`
    );
  }

  const parts = [header];
  const tests = Array.isArray(r.tests) ? r.tests : [];
  const hasFailures = tests.some((t) => !t.passed);

  if (tests.length) {
    const passing = tests.filter((t) => t.passed).length;
    const allPass = passing === tests.length;
    parts.push(`<p${allPass ? ' class="good"' : ""}>${passing} of ${tests.length} passing</p>`);

    // Keep failing diagnostics and reading-step red tests unconditionally visible.
    // Collapse long all-passing lists (or passing tests on a completed step) behind
    // native <details> to avoid a wall of green lines in a 300px sidebar.
    const collapsePassing =
      !hasFailures &&
      checkStatus === "passing" &&
      (Boolean(state.step && state.step.done) || tests.length > 4);

    if (collapsePassing) {
      const plural = tests.length === 1 ? "test" : "tests";
      parts.push(
        `<details class="disclosure tests-disclosure" data-disclosure="tests" data-has-failures="false">` +
          `<summary>Show ${tests.length} passing ${plural}</summary>` +
          renderTestList(tests) +
          `</details>`,
      );
    } else {
      parts.push(renderTestList(tests));
    }
  }

  if (r.notice) {
    const tone = VALID_TONES.has(r.tone) ? r.tone : "quiet";
    const noticeClass =
      checkStatus === "unavailable" && tone === "bad" ? "bad notice-unavailable" : tone;
    parts.push(`<p class="${noticeClass}">${escape(r.notice)}</p>`);
  } else if (checkStatus === "unavailable" && !tests.length) {
    parts.push(
      `<p class="bad notice-unavailable">No test results were reported for this step. Click "Full test output" to see why.</p>`,
    );
  } else if (checkStatus === "reading" && hasFailures) {
    parts.push(
      `<p class="quiet">These fail on purpose while you read the tests. No code yet.</p>`,
    );
  }

  const errHtml = errorDetail(state);
  if (errHtml) {
    parts.push(errHtml);
  }

  return `<section class="section tests-section" aria-live="polite">${parts.join("")}</section>`;
}

function notRunning(state) {
  if (state && state.status === "all-done") {
    const journey = state.journey;
    const meta = journeySummaryMeta(journey);
    const chip = meta && meta.coverageLabel ? meta.coverageLabel : "Complete";
    const journeyHtml = journey ? journeySection(journey, { openByDefault: true, progress: state.progress }) : "";
    const allLessonsGuided =
      meta &&
      meta.totalLessons != null &&
      meta.guidedLessons != null &&
      meta.guidedLessons >= meta.totalLessons;
    const continuation =
      meta && meta.unguidedNote
        ? `<p>${escape(meta.unguidedNote)}</p>`
        : allLessonsGuided
          ? `<p>Every lesson in this workshop is covered. Keep practising with <code>./scripts/check</code> or try another language.</p>`
          : `<p>The later lessons aren't guided yet: continue with their READMEs and <code>./scripts/check</code>.</p>`;
    return (
      `<main class="notebook notebook--done">` +
      masthead(chip) +
      `<section class="sheet sheet--done">` +
      `<h2 class="done-heading">You've finished every guided step.</h2>` +
      `<p class="sheet-note">Your workshop receipts below record completed guided steps, not mastery.</p>` +
      `</section>` +
      journeyHtml +
      `<section class="section">` +
      `<h3>Where to continue</h3>` +
      continuation +
      `<p class="muted">To revisit a finished step, run <code>./scripts/guide back</code>, then <code>./scripts/guide</code> in the guide's terminal.</p>` +
      `<div class="row">${button("Show the guide's terminal", "terminal")}</div>` +
      `</section>` +
      `</main>`
    );
  }
  return (
    `<main class="notebook notebook--idle">` +
    masthead("Paused") +
    `<h2>The guide isn't running</h2>` +
    `<p>The guide runs in a terminal and this panel follows it.</p>` +
    `<div class="row">${button("Start the guide", "start")}</div>` +
    `</main>`
  );
}

// VS Code's Restricted Mode blocks terminals, so the guide can't run until the
// learner trusts the folder. Say so plainly instead of showing a dead panel.
function untrusted() {
  return (
    `<main class="notebook notebook--status">` +
    masthead("Restricted Mode") +
    `<h2>Trust this folder to start</h2>` +
    `<p>VS Code is asking whether you trust the authors of this folder. The ` +
    `guide runs the lesson's tests, which needs a terminal, so VS Code keeps it ` +
    `switched off until you choose <b>Trust</b>.</p>` +
    `<p class="muted">This is the course repository you opened yourself. Trusting ` +
    `it lets the guide and the tests run.</p>` +
    `<div class="row">${button("Trust this folder", "trust")}</div>` +
    `</main>`
  );
}

// The first run asks which languages, strongest first. The guide takes each
// lesson through every chosen language before the next lesson, so one is the
// recommended start. The order matters, so the learner clicks them in order;
// the page's script keeps the list.
function chooseLanguages() {
  return (
    `<main class="notebook notebook--welcome">` +
    masthead("Setup") +
    `<h2>Welcome to Measure Twice</h2>` +
    `<p>Which language will you work in? We recommend <b>one: the language you ` +
    `know best</b>, so each problem is clear before the syntax gets in the way.</p>` +
    `<p>Each extra language repeats every lesson in that language before the ` +
    `guide moves on to the next lesson. If you choose more than one, click them ` +
    `in order, <b>strongest first</b>.</p>` +
    `<div class="row picker" role="group" aria-label="Course languages">` +
    LANGUAGES.map(
      ([id, name]) =>
        `<button type="button" class="btn-secondary" data-pick="${id}" aria-pressed="false">${name}</button>`,
    ).join("") +
    `</div>` +
    `<ol id="picked"></ol>` +
    `<p class="muted" id="picked-empty">None chosen yet.</p>` +
    `<div class="row"><button type="button" data-action="choose" id="choose" disabled>Start the guide</button>` +
    `<button type="button" data-pick-reset class="secondary btn-secondary">Clear</button></div>` +
    `</main>`
  );
}

// The guide's machine-readable reason for stopping, when it gives one:
// { code: "toolchain.check", stage: "startup" }, say. Shown small, for anyone
// helping the learner or searching the guide's output for the same words.
function errorDetail(state) {
  const error = state && state.error;
  if (!error || typeof error !== "object") return "";
  const parts = [];
  if (error.code) parts.push(`<code>${escape(error.code)}</code>`);
  if (error.stage) parts.push(`during ${escape(error.stage)}`);
  return parts.length ? `<p class="muted error">Guide error: ${parts.join(" ")}</p>` : "";
}

function problems(state) {
  const list = Array.isArray(state.problems) ? state.problems : [];
  const code = state.error && state.error.code;
  const lead =
    !code || code === "toolchain.check"
      ? "The guide checked your toolchains before starting:"
      : "The guide stopped before its first step:";
  return (
    `<main class="notebook notebook--problems">` +
    masthead("Setup check") +
    `<h2>Something needs fixing first</h2>` +
    `<p>${lead}</p>` +
    `<ul class="failures">` +
    list.map((p) => `<li><span class="bad">✗</span> <span>${escape(p)}</span></li>`).join("") +
    `</ul>` +
    errorDetail(state) +
    `<p>Fix these, then try again. The guide runs again in its terminal.</p>` +
    `<div class="row">${button("Try again", "start")}</div>` +
    `</main>`
  );
}

// From a click on Start until the guide's first step is on screen. The shell
// starting and the toolchain check take a few seconds, and without this the
// panel looks as if nothing happened.
function startingUp() {
  return (
    `<main class="notebook notebook--starting" aria-live="polite">` +
    masthead("Starting") +
    `<h2>Starting the guide…</h2>` +
    `<p>It runs in the "Measure Twice guide" terminal. The first step shows ` +
    `here in a moment.</p>` +
    `<div class="row">${button("Show the guide's terminal", "terminal")}</div>` +
    `</main>`
  );
}

function render(state, { trusted = true, needsLanguages = false, starting = false } = {}) {
  if (!trusted) {
    return untrusted();
  }
  if (starting || (state && state.status === "starting")) {
    return startingUp();
  }
  if (state && state.status === "problems") {
    return problems(state);
  }
  const running = state && ["setup", "testing", "ready"].includes(state.status);
  if (needsLanguages && !running) {
    return chooseLanguages();
  }
  if (state && state.status === "setup") {
    return (
      `<main class="notebook notebook--setup">` +
      masthead("Setup") +
      `<h2>Welcome to Measure Twice</h2>` +
      `<p>The guide is asking which languages you'll work in. Answer in its ` +
      `terminal. Start with the language you know best, for example <code>python</code>, ` +
      `then press Enter.</p>` +
      `<div class="row">${button("Go to the guide's terminal", "terminal")}</div>` +
      `</main>`
    );
  }
  if (!state || state.version !== 1 || !state.step) {
    return notRunning(state);
  }

  const { lesson, step, files = {}, hints = { shown: [], total: 0 }, progress = { done: 0, total: 0 } } = state;
  const percent = progress.total ? Math.round((100 * progress.done) / progress.total) : 0;
  const checkStatus = resolveCheckStatus(state);
  const stepKey = checklistStateKey(state);
  const purpose = resolvePurpose(state);
  const out = [];

  out.push(`<main class="notebook notebook--step" data-step-key="${escape(stepKey)}">`);
  out.push(masthead(state.language || ""));

  if (state.journey) {
    out.push(journeySection(state.journey, { openByDefault: false, progress }));
  } else {
    out.push(
      `<div class="legacy-progress">` +
        `<div class="bar" title="${Number(progress.done) || 0} of ${Number(progress.total) || 0} guided steps done">` +
        `<div style="width:${percent}%"></div></div>` +
        `</div>`,
    );
  }

  const lessonNumber = lesson && lesson.number != null ? padLesson(lesson.number) : "";
  const lessonOf = lesson && lesson.of != null ? ` of ${escape(lesson.of)}` : "";
  out.push(
    `<section class="step-header">` +
      `<p class="lesson-kicker">Lesson ${escape(lessonNumber)}${lessonOf} <span class="lesson-title">${escape(lesson ? lesson.title : "")}</span></p>` +
      (purpose ? `<p class="lesson-purpose">${escape(purpose)}</p>` : "") +
      `<h2>Step ${escape(step.number)} of ${escape(step.of)}: ${escape(step.title)}</h2>` +
      `</section>`,
  );

  // The guide stays on a finished step until the learner moves on, so they can
  // read what passed (or notice if a later edit broke it) first.
  const completion = completionSheet(state, checkStatus);
  if (completion) {
    out.push(completion);
  }

  if (step.intro) {
    const trimmedIntro = String(step.intro).trim();
    const isVerboseIntro = trimmedIntro.length > 140 || /\n\s*\n/.test(trimmedIntro);
    if (isVerboseIntro) {
      out.push(
        `<details class="disclosure intro-disclosure" data-disclosure="intro">` +
          `<summary>Lesson background</summary>` +
          `<div class="intro">${paragraphs(step.intro)}</div>` +
          `</details>`,
      );
    } else {
      out.push(`<div class="intro">${paragraphs(step.intro)}</div>`);
    }
  }

  out.push(`<section class="section task-section">`);
  out.push(paragraphs(step.task));
  if (step.next) {
    out.push(`<p class="next next-callout">${escape(step.next)}</p>`);
  }

  const openButtons = [];
  if (files.readme) openButtons.push(button("Lesson README", "open", files.readme, ' class="btn-secondary"'));
  if (files.tests) openButtons.push(button("Tests", "open", files.tests, ' class="btn-secondary"'));
  if (files.edit) openButtons.push(button("File you edit", "open", files.edit, ' class="btn-secondary"'));
  if (openButtons.length) {
    out.push(`<div class="row file-actions">${openButtons.join("")}</div>`);
  }
  out.push(`</section>`);

  const checklist = Array.isArray(step.checklist) ? step.checklist : [];
  if (checklist.length) {
    out.push(
      `<section class="section checklist-section">` +
        `<h3>Checklist</h3>` +
        `<ul class="checklist" data-step-key="${escape(stepKey)}">` +
        checklist
          .map(
            (item, i) =>
              `<li><label><input type="checkbox" data-check="${i}"> <span>${escape(item)}</span></label></li>`,
          )
          .join("") +
        `</ul>` +
        `</section>`,
    );
  }

  if ((step.kind === "read" || step.kind === "confirm") && !step.done) {
    out.push(`<div class="row confirm-action">${button("Done with this step", "key", "d")}</div>`);
  }

  out.push(resultsSection(state, checkStatus));

  const shownHints = Array.isArray(hints.shown) ? hints.shown : [];
  const totalHints = Number(hints.total) || 0;
  const left = Math.max(0, totalHints - shownHints.length);
  const hintsParts = [`<h3>Hints</h3>`];
  if (shownHints.length) {
    hintsParts.push(
      shownHints.map((h, i) => `<p class="hint"><b>Hint ${i + 1}:</b> ${escape(h)}</p>`).join(""),
    );
  }
  if (totalHints === 0) {
    hintsParts.push(`<p class="muted">This step has no hints.</p>`);
  } else if (left > 0) {
    hintsParts.push(`<div class="row">${button(`Show a hint (${left} left)`, "key", "h")}</div>`);
  } else {
    hintsParts.push(
      `<p class="muted">No more hints. The lesson README and the solutions branch are next.</p>`,
    );
  }
  out.push(`<section class="section hints-section">${hintsParts.join("")}</section>`);

  if (step.how_this_works) {
    out.push(
      `<details class="disclosure how-disclosure" data-disclosure="how">` +
        `<summary>How this guide works</summary>` +
        `<div class="how">${paragraphs(step.how_this_works.replace(/\n/g, "\n\n"), "muted")}</div>` +
        `</details>`,
    );
  }

  out.push(
    `<footer class="row footer" aria-label="Step navigation and terminal">` +
      `${step.first ? "" : button("← Previous step", "key", "b", ' class="btn-secondary"')}` +
      `${button("Full test output", "key", "o", ' class="btn-secondary"')}` +
      `${button("Show the guide's terminal", "terminal", "", ' class="btn-secondary"')}` +
      `</footer>`,
  );
  out.push(`</main>`);
  return out.join("\n");
}

module.exports = { render, escape, paragraphs, LANGUAGES, checklistStateKey, resolveCheckStatus };
