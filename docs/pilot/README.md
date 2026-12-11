# Learner baseline pilot

**Study-ready materials, not completed learner research.** No participant
sessions have been recorded by creating this kit.

Use this kit before expanding Measure Twice. The decision is where to invest
next: independent reasoning, the bridge into real code, or setup friction.
Do not infer learning from finishing the browser mission or from excitement.

## Fixed starting point

The baseline opening is commit `b069ea59d31947f530ce403b32c630d4ba57831f`.
The pilot adds a separate checkpoint and these materials; it leaves the opening
HTML, controller, model, art, themes and existing lessons unchanged. Record the
deployed source revision at each session. Freeze the experience for the round;
if a repair becomes necessary, label later sessions with the new revision and
report them separately.

## The route

| Part | Participant task | Observation |
| --- | --- | --- |
| Opening | Use the existing [workshop mission](https://cdracars.github.io/measure-twice/) | Can they find the action, interpret red/green, use hints and explain what changed? |
| Independent check | Open [A second pair of eyes](https://cdracars.github.io/measure-twice/checkpoint.html) in a new tab | Can they identify a coverage gap, invent a valid test and justify a code decision without choices? |
| Real course | Return to the completed mission and follow the strongest-language course route | Can they reach a first code edit without rescue? Where does setup interrupt them? |

The checkpoint requires only reading a short boolean function. It is original
pilot material, not an answer to an existing course exercise. It provides no
repair menu, hints, auto-grading, scoreboard or answer reveal.

## Run the round

1. Read [the facilitator protocol](protocol.md), including the consent script.
2. Recruit five people who can read code, know at least one course language,
   use AI or copied examples, and have not used this mission. Use the optional
   [invitation template](invitation.md); this kit sends no invitations.
3. Give participants only the product and checkpoint links or the
   [text task card](participant-task.md). Keep the facilitator rubric closed
   until their independent response is captured.
4. Copy [the results template](results-template.csv) and
   [decision worksheet](decision-worksheet.md) into `.local/pilot/` in this repo.
   That directory is Git-ignored. Store actual notes, downloads and consent
   records there, not in public course source.
5. Run one session at a time, recording help and direct observations separately
   from your interpretation. Include blocked or unfinished journeys.
6. Apply the predeclared decision rules after the round. Do not silently change
   thresholds to match the outcome.

No hidden analytics are added. A participant may optionally download their
checkpoint notes and choose to share them. The page never uploads or persists
responses; its existing theme script may store the color preference only.
Partial notes can be downloaded without completing all three boxes. The export's
`openingBaselineRevision` identifies the frozen opening, not the deployed release;
the facilitator records the actual source revision in the results sheet.
Do not collect names, emails, private code or recordings in this pilot kit.

## Decision rules (proposals for this round)

- At least **4/5** explain the opening's missing coverage and supply a valid
  independently reasoned counterexample in the unfamiliar checkpoint.
- At least **4/5** reach their first real course edit without procedural rescue.
- If fewer than **3/5** show the reasoning, revise the teaching before expanding.
- If **2/5 or more** need procedural setup rescue, prioritize that observed barrier. Record
  access/account/billing decisions separately from reasoning performance.
- A result between the thresholds is inconclusive; inspect the notes and run
  another small round rather than declaring success.

These are product decision thresholds, not statistical proof of educational
effectiveness. A small convenience sample and one immediate task cannot
establish long-term retention or causal learning improvement.

## Asset manifest and verification

| Asset | Purpose | Validation |
| --- | --- | --- |
| `try/checkpoint.html`, `checkpoint.css` | Participant task sharing existing theme tokens | Real desktop/mobile and both-theme checks in the [acceptance note](../notes/2026-12-baseline-pilot-acceptance.md) |
| `try/checkpoint-model.js` | Displayed candidate, actual starter results, response envelope | Node behavior checks |
| `try/checkpoint.js` | Render two checks, validate text presence, explicit local download | Real browser export and privacy checks |
| `try/checkpoint.test.js` | Defect remains detectable; export is ungraded and bounded | CI runs `try/*.test.js` |
| Files in `docs/pilot/` | Protocol, offline task, empty results and decision worksheet | Authored; no participant results implied |

Use a local preview with `python -m http.server 8765 --bind 127.0.0.1`, then
open `http://127.0.0.1:8765/try/checkpoint.html`. Publishing follows the existing
reviewed `try/` subtree procedure. This kit does not merge source changes or
publish participants' answers.
