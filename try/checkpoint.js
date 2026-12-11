import { canStart, createResponse, starterChecks } from "./checkpoint-model.js";

const form = document.getElementById("checkpoint-form");
function clearResponses() {
  form.reset();
  document.getElementById("checkpoint-status").textContent = "";
}
clearResponses();
// Clear live DOM values as well as a page restored from the back/forward cache.
window.addEventListener("pagehide", clearResponses);
window.addEventListener("pageshow", event => {
  if (event.persisted) clearResponses();
});
document.getElementById("checkpoint-code").textContent = canStart.toString();
for (const check of starterChecks()) {
  const row = document.createElement("li");
  row.className = `test-slip ${check.online ? "printer-online" : "printer-offline"}`;
  const drawing = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  drawing.setAttribute("aria-hidden", "true");
  const printer = document.createElementNS("http://www.w3.org/2000/svg", "use");
  printer.setAttribute("href", "#printer-sketch");
  drawing.append(printer);
  const details = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = check.name;
  const result = document.createElement("span");
  result.className = "test-slip-result";
  result.textContent = `Expected: ${check.expected ? "Allow" : "Refuse"} / Actual: ${check.actual ? "Allow" : "Refuse"}`;
  const verdict = document.createElement("span");
  verdict.className = "test-verdict";
  verdict.dataset.passed = String(check.actual === check.expected);
  verdict.textContent = check.actual === check.expected ? "✓ Pass" : "✗ Fail";
  details.append(title, result);
  row.append(drawing, details, verdict);
  document.getElementById("checkpoint-checks").append(row);
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const status = document.getElementById("checkpoint-status");
  try {
    const responses = createResponse(Object.fromEntries(new FormData(form)));
    const file = new Blob([JSON.stringify(responses, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = "measure-twice-checkpoint.json";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status.textContent = "Download requested. Check your browser's downloads; this page has not graded or sent your answers. Your notes remain here until you leave or refresh.";
  } catch (error) {
    status.textContent = error.message;
  }
});
