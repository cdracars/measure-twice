// Finite patch choices: the displayed condition comes from the executed function.
export const patches = Object.freeze({
  original: (remaining, required) => remaining > 0,
  strict: (remaining, required) => remaining > required,
  enough: (remaining, required) => remaining >= required,
});

export function validateCase(remaining, required) {
  if (!Number.isInteger(remaining) || remaining < 0 || remaining > 1000 ||
      !Number.isInteger(required) || required < 1 || required > 1000) {
    throw new RangeError("Use whole grams: stock 0–1000, job 1–1000.");
  }
}

export function attemptJob(patch, remaining, required) {
  validateCase(remaining, required);
  if (!Object.hasOwn(patches, patch)) throw new RangeError("Choose a listed patch.");
  const accepted = patches[patch](remaining, required);
  return { accepted, remaining: accepted ? remaining - required : remaining };
}

export function codeFor(patch) {
  if (!Object.hasOwn(patches, patch)) throw new RangeError("Choose a listed patch.");
  const condition = patches[patch].toString().split(/=>\s*/)[1];
  return `function canStart(remaining, required) {\n  return ${condition};\n}`;
}

export const starterCases = Object.freeze([
  { name: "Small job", remaining: 100, required: 25, expected: true },
  { name: "Empty spool", remaining: 0, required: 25, expected: false },
]);

export function checkCase(patch, test) {
  if (typeof test.expected !== "boolean") throw new TypeError("Choose accept or refuse.");
  const result = attemptJob(patch, test.remaining, test.required);
  return { ...test, actual: result.accepted, passed: result.accepted === test.expected };
}

export function exposesBug(test) {
  validateCase(test.remaining, test.required);
  const agreesWithRequirement = agreesWithRule(test);
  return agreesWithRequirement && !checkCase("original", test).passed;
}

export function agreesWithRule(test) {
  validateCase(test.remaining, test.required);
  return test.expected === (test.remaining >= test.required);
}

export function repairChecks(patch, learnerCase) {
  return [...starterCases, learnerCase,
    { name: "Exact fit", remaining: 80, required: 80, expected: true },
  ].map(test => checkCase(patch, test));
}
