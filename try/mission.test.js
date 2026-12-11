import test from "node:test";
import assert from "node:assert/strict";
import { attemptJob, codeFor, checkCase, exposesBug, repairChecks, starterCases } from "./mission-model.js";

test("a green starter suite misses stock going negative", () => {
  assert.ok(starterCases.every(t => checkCase("original", t).passed));
  assert.deepEqual(attemptJob("original", 100, 120), { accepted: true, remaining: -20 });
});

test("a learner must expose the bug with a correct expectation", () => {
  assert.ok(exposesBug({ remaining: 100, required: 120, expected: false }));
  assert.equal(exposesBug({ remaining: 100, required: 120, expected: true }), false);
  assert.equal(exposesBug({ remaining: 100, required: 20, expected: true }), false);
  assert.equal(exposesBug({ remaining: 100, required: 20, expected: false }), false);
});

test("a plausible repair fixes overdraw but fails an exact fit", () => {
  const learner = { name: "My case", remaining: 60, required: 90, expected: false };
  const strict = repairChecks("strict", learner);
  assert.equal(strict.find(t => t.name === "My case").passed, true);
  assert.equal(strict.find(t => t.name === "Exact fit").passed, false);
  assert.ok(repairChecks("enough", learner).every(t => t.passed));
  assert.deepEqual(attemptJob("enough", 60, 90), { accepted: false, remaining: 60 });
  assert.deepEqual(attemptJob("enough", 80, 80), { accepted: true, remaining: 0 });
});

test("the mission rejects invalid cases and unknown code choices", () => {
  for (const [stock, job] of [[NaN, 2], [10, 0], [-1, 2], [10.5, 2], [1001, 2], [10, Infinity]]) {
    assert.throws(() => attemptJob("enough", stock, job), RangeError);
  }
  assert.throws(() => attemptJob("constructor", 1, 1), RangeError);
  assert.throws(() => checkCase("enough", { remaining: 10, required: 5, expected: "true" }), TypeError);
  assert.match(codeFor("enough"), /remaining >= required/);
});
