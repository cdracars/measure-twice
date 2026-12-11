import { agreesWithRule, attemptJob, checkCase, codeFor, exposesBug, repairChecks, starterCases } from "./mission-model.js";

const get = id => document.getElementById(id);
let learnerCase;
let patch = "original";
const transferCases = [{ remaining: 45, required: 60 }, { remaining: 90, required: 40 }, { remaining: 30, required: 30 }];
let transferIndex = 0;
document.querySelectorAll("form").forEach(form => form.reset());

function showCode() {
  for (const id of ["code", "mobile-code"]) get(id).textContent = codeFor(patch);
}

function showStage(index) {
  if (index === 2 && learnerCase) {
    showChecks(repairChecks(patch, learnerCase).map(test => ({ ...test, passed: undefined, actual: undefined })));
    previewJob(learnerCase.remaining, learnerCase.required);
    get("scene-result").textContent = "Four cases are ready, including an exact fit. Run the suite to check this condition.";
  }
  if (index === 3) previewJob(transferCases[transferIndex].remaining, transferCases[transferIndex].required);
  document.querySelectorAll("[data-stage]").forEach(section => {
    section.hidden = Number(section.dataset.stage) !== index;
  });
  document.querySelectorAll(".steps li").forEach((item, i) => {
    item.removeAttribute("aria-current");
    if (i === Math.min(index, 3)) item.setAttribute("aria-current", "step");
  });
  const heading = document.querySelector(`[data-stage="${index}"] h2`);
  heading.focus();
  heading.scrollIntoView({ block: "nearest" });
}

function showChecks(checks) {
  const body = get("checks");
  body.replaceChildren();
  for (const result of checks) {
    const row = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = `${result.passed === undefined ? "○" : result.passed ? "✓" : "✗"} ${result.name}`;
    name.className = result.passed === undefined ? "" : result.passed ? "pass" : "fail";
    const values = document.createElement("small");
    values.textContent = `${result.remaining} g left / ${result.required} g job`;
    name.append(values);
    const expected = document.createElement("td");
    expected.textContent = result.expected ? "Start" : "Refuse";
    const actual = document.createElement("td");
    actual.textContent = result.actual === undefined ? "Not run" : result.actual ? "Start" : "Refuse";
    row.append(name, expected, actual);
    body.append(row);
  }
  get("suite-count").textContent = checks.some(t => t.passed === undefined)
    ? `${checks.length} cases, not run`
    : `${checks.filter(t => t.passed).length}/${checks.length} passing`;
}

function offerNext(id, ready, form) {
  get(id).hidden = !ready;
  get(form).querySelector("button").classList.toggle("secondary-action", ready);
}

function stockDrawing(grams, capacity) {
  get("stock").textContent = `${grams} g`;
  get("stock").className = grams < 0 ? "fail" : "";
  get("stock-caption").textContent = grams < 0 ? "impossible stock" : "on the spool";
  get("spool-title").textContent = `Spool balance: ${grams} grams`;
  const fraction = capacity > 0 ? Math.max(0, grams / capacity) : 0;
  const filament = document.querySelector(".filament");
  filament.setAttribute("r", String(15 + 36 * Math.sqrt(fraction)));
  filament.setAttribute("fill-opacity", fraction ? "1" : "0");
  filament.setAttribute("stroke-opacity", fraction ? "1" : "0");
}

function sceneStatus(tone, text) {
  get("scene-status").className = `scene-status ${tone}`;
  get("scene-status-mark").setAttribute("d", tone === "fail" ? "M12 7v6m0 3v1" : tone === "pass" ? "M7 12l3 3 7-7" : "M12 7v5l3 2");
  get("scene-status-text").textContent = text;
}

function previewJob(remaining, required) {
  stockDrawing(remaining, remaining);
  get("job-weight").textContent = `${required} g`;
  get("scene-label").textContent = "Before the attempt";
  sceneStatus("", "Waiting for your prediction or check");
  get("scene-result").textContent = `Fresh spool: ${remaining} g. Queued job: ${required} g. Predict the result before running it.`;
}

function scene(rule, remaining, required) {
  const outcome = attemptJob(rule, remaining, required);
  stockDrawing(outcome.remaining, remaining);
  get("job-weight").textContent = `${required} g`;
  get("scene-label").textContent = "After the attempt";
  const shortage = outcome.remaining < 0;
  sceneStatus(shortage ? "fail" : "pass", shortage ? "Overdrawn: the rule let too much through" : outcome.accepted ? "Job accepted within stock" : "Job refused, stock protected");
  get("scene-result").textContent = outcome.accepted
    ? `Job started. ${remaining} − ${required} = ${outcome.remaining} g.${outcome.remaining < 0 ? " Jig promised filament it does not have." : ""}`
    : `Job refused. The original ${remaining} g remains untouched.`;
  return outcome;
}

showCode();
showChecks(starterCases.map(t => checkCase(patch, t)));

get("prediction-form").addEventListener("submit", event => {
  event.preventDefault();
  const prediction = new FormData(event.currentTarget).get("prediction");
  scene("original", 100, 120);
  get("prediction-feedback").textContent = `${prediction === "accept" ? "You read it correctly." : "The code starts it, although the workshop should refuse it."} The balance goes to −20 g. It only asks whether any filament remains. Both tests pass because neither tries an oversized job on a partly full spool.`;
  offerNext("to-tests", true, "prediction-form");
});
get("to-tests").addEventListener("click", () => showStage(1));

get("test-form").addEventListener("submit", event => {
  event.preventDefault();
  const rawStock = get("remaining").value.trim();
  const rawJob = get("required").value.trim();
  const candidate = { name: "Your test", remaining: Number(rawStock), required: Number(rawJob), expected: get("expected").value === "accept" };
  try {
    if (!rawStock || !rawJob) throw new RangeError("Enter both amounts first.");
    const result = checkCase("original", candidate);
    showChecks([...starterCases.map(t => checkCase("original", t)), result]);
    scene("original", candidate.remaining, candidate.required);
    const validExpectation = agreesWithRule(candidate);
    learnerCase = exposesBug(candidate) ? candidate : undefined;
    offerNext("to-repair", Boolean(learnerCase), "test-form");
    get("test-feedback").textContent = !validExpectation
      ? `Check the expected decision against the workshop rule. Enough stock, including an exact fit, should start; too little should refuse. ${result.passed ? "This green test endorses the bug because its expectation is wrong." : "A red test with the wrong expectation would teach the code the wrong rule."}`
      : learnerCase
        ? "Your test caught it. The workshop should refuse this job, but the current code starts it. Keep this counterexample while you repair the condition."
        : "This case passes, but it does not expose the reported bug. Try a job that needs more filament than a partly full spool contains.";
  } catch (error) {
    learnerCase = undefined;
    offerNext("to-repair", false, "test-form");
    get("test-feedback").textContent = error.message;
  }
});
get("test-form").addEventListener("input", () => {
  learnerCase = undefined;
  offerNext("to-repair", false, "test-form");
  get("test-feedback").textContent = "Inputs changed. Run your test to check this case.";
});
get("to-repair").addEventListener("click", () => { if (learnerCase) showStage(2); });

get("patch-form").addEventListener("change", event => {
  if (event.target.name !== "patch") return;
  patch = event.target.value;
  showCode();
  offerNext("to-transfer", false, "patch-form");
  get("patch-feedback").textContent = "Condition changed. Run all tests to check this version.";
  get("suite-count").textContent = "Previous run";
});
get("patch-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!learnerCase) return;
  patch = new FormData(event.currentTarget).get("patch");
  const checks = repairChecks(patch, learnerCase);
  showChecks(checks);
  showCode();
  const failed = checks.find(test => !test.passed);
  const shownCase = failed || learnerCase;
  scene(patch, shownCase.remaining, shownCase.required);
  const passed = checks.every(t => t.passed);
  sceneStatus(passed ? "pass" : "fail", passed ? "Suite: all 4 checks passing" : `Suite: failing — ${failed.name}`);
  offerNext("to-transfer", passed, "patch-form");
  get("patch-feedback").textContent = passed
    ? "All four tests pass. Your oversized job is refused and the stock stays intact. The exact-fit test also passes: equality belongs on the allowed side."
    : patch === "strict"
      ? "Your oversized job is safely refused, but the exact-fit test fails. More than is stricter than enough. Check what should happen when both amounts are equal."
      : "Your counterexample still fails. Having some filament is different from having enough for this job.";
});
get("to-transfer").addEventListener("click", () => showStage(3));

get("transfer-form").addEventListener("submit", event => {
  event.preventDefault();
  const prediction = new FormData(event.currentTarget).get("transfer");
  const example = transferCases[transferIndex];
  const result = attemptJob(patch, example.remaining, example.required);
  const correct = (prediction === "accept") === result.accepted &&
    Number(get("transfer-stock").value) === result.remaining;
  offerNext("to-finish", correct, "transfer-form");
  if (correct) {
    scene(patch, example.remaining, example.required);
    get("transfer-feedback").textContent = `Your prediction matches: ${result.accepted ? "job started" : "job refused"}, ${result.remaining} g left. You applied the rule to a changed case.`;
  } else {
    transferIndex = (transferIndex + 1) % transferCases.length;
    const next = transferCases[transferIndex];
    previewJob(next.remaining, next.required);
    get("transfer-case").textContent = `A fresh spool has ${next.remaining} g. A new job needs ${next.required} g. Predict both the decision and the stock after the attempt.`;
    event.currentTarget.reset();
    get("transfer-feedback").textContent = "Recheck both parts: is there enough, and does refusal leave stock unchanged? Try these new amounts before running another job.";
  }
});
get("transfer-form").addEventListener("input", () => {
  offerNext("to-finish", false, "transfer-form");
  get("transfer-feedback").textContent = "Prediction changed. Check it before closing the note.";
});
get("to-finish").addEventListener("click", () => showStage(4));
for (const id of ["restart", "replay"]) get(id).addEventListener("click", () => location.reload());
