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
  const row = document.createElement("tr");
  for (const text of [`${check.actual === check.expected ? "✓" : "✗"} ${check.name}`, check.expected ? "Allow" : "Refuse", check.actual ? "Allow" : "Refuse"]) {
    const cell = document.createElement("td");
    cell.textContent = text;
    row.append(cell);
  }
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
