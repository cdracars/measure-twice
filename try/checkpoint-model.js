// A separate assessment task. No answers or repair choices are supplied here.
export const openingBaselineRevision = "b069ea59d31947f530ce403b32c630d4ba57831f";

export function canStart(online, busy) {
  return online || !busy;
}

export function starterChecks() {
  return [
    { name: "Online and idle", online: true, busy: false, expected: true },
    { name: "Offline and busy", online: false, busy: true, expected: false },
  ].map(test => ({ ...test, actual: canStart(test.online, test.busy) }));
}

export function createResponse(answers) {
  const responses = {};
  for (const field of ["coverage", "testCase", "repair"]) {
    const answer = answers[field] ?? "";
    if (typeof answer !== "string" || answer.length > 5000) {
      throw new RangeError("Each response must be text, up to 5000 characters. Partial notes are welcome.");
    }
    responses[field] = answer.trim();
  }
  return { version: 1, checkpoint: "printer-review-v1", openingBaselineRevision, responses };
}
