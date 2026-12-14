import assert from "node:assert/strict";
import test from "node:test";
import { canStart, createResponse, starterChecks, openingBaselineRevision } from "./checkpoint-model.js";

test("the checkpoint starts green yet contains an independently detectable defect", () => {
  assert.ok(starterChecks().every(result => result.actual === result.expected));
  // These are defects in the proposed patch, deliberately retained for review.
  assert.equal(canStart(true, true), true);
  assert.equal(canStart(false, false), true);
});

test("notes export contains only the task version, baseline and provided responses", () => {
  const result = createResponse({ coverage: " My observation ", testCase: "My inputs", repair: "My decision", name: "not collected" });
  assert.deepEqual(result, {
    version: 1, checkpoint: "printer-review-v1", openingBaselineRevision,
    responses: { coverage: "My observation", testCase: "My inputs", repair: "My decision" },
  });
  assert.equal(result.openingBaselineRevision, "b069ea59d31947f530ce403b32c630d4ba57831f");
});

test("partial notes remain exportable without claiming completion", () => {
  assert.deepEqual(createResponse({ coverage: " My observation " }).responses,
    { coverage: "My observation", testCase: "", repair: "" });
  assert.deepEqual(createResponse({ coverage: "   " }).responses,
    { coverage: "", testCase: "", repair: "" });
});

test("oversized or non-text answers are refused", () => {
  for (const coverage of [42, {}, "x".repeat(5001)]) {
    assert.throws(() => createResponse({ coverage, testCase: "case", repair: "decision" }), RangeError);
  }
});

test("free text is preserved without scoring or executing it", () => {
  const result = createResponse({ coverage: "I'm unsure", testCase: "<script>alert('x')</script>", repair: "I would investigate" });
  assert.equal(JSON.parse(JSON.stringify(result)).responses.testCase, "<script>alert('x')</script>");
  assert.equal(Object.hasOwn(result, "score"), false);
});
