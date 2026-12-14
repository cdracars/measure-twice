# Baseline learner-pilot materials: acceptance

Date: 2026-12-11. This records software checks with synthetic QA text, **not
participant sessions or learning results**. The five results rows remain
`not_run`. No invitations were sent.

## Scope and source

The parent source baseline is `b069ea59d31947f530ce403b32c630d4ba57831f`.
The candidate branch is `feat/learner-baseline-pilot`. New task assets are
`try/checkpoint*`; study materials live in `docs/pilot/`.

`git diff b069ea59 -- try/index.html try/app.js try/mission-model.js
try/style.css try/theme.js try/assets lessons` was empty. The existing opening
and all lessons are unchanged. The checkpoint is a separate URL, opened by a
facilitator after the mission; it adds no default mission stage or navigation.

The export calls its frozen opening reference `openingBaselineRevision`.
That field is not a claim about the deployed source: the facilitator records
the actual deployed release in the session sheet. Freeze each study round.

## Automated checks

- `node --test "try/*.test.js"`: 16 passed, including the existing 11 mission
  and theme tests plus five checkpoint checks.
- `node --check try/checkpoint.js`: passed.
- `git diff --check`: passed.
- CSV: header plus five rows, 23 columns each; no actual observations entered.
- `.local/pilot/test.json` is ignored. Actual answers/consent never belong in
  public source.

The checkpoint tests establish green starter checks with a detectable defect,
ungraded response shape, partial-note export, size/type validation, and treating
arbitrary response text as data. They do not assess any person's reasoning.

## Real-browser checks

Used this thread's T3 browser in an owned Incognito tab against a loopback
Python HTTP server bound to `127.0.0.1`. No participant data was used.

- Inspected desktop at 1280 x 900 and 1067 x 667, and mobile at 360 x 800.
  Light and dark modes were visually inspected. No page-level horizontal
  overflow; at mobile width the code wrapped within its panel.
- The page displayed the executed function and two actual passing starter
  checks, with no repair choices, extra cases, hints or scoring.
- Typed synthetic responses using browser actions. Explicit download produced
  a real JSON file in browser downloads; inspected its bytes on disk.
- After review, allowed partial notes. Entered only a coverage response,
  traversed the textareas and download button with Tab, then Enter downloaded
  a second JSON file with the other two responses empty. No completion or
  success grade was added. Keyboard focus had a visible solid outline.
- Reload and navigation away/back returned blank textareas and status. Added
  `autocomplete="off"` and page lifecycle clearing; the header brand no longer
  navigates away accidentally. Deliberate refresh/leave still discards notes,
  as the adjacent privacy text explains.
- Resource entries contained only local scripts/styles. No response upload or
  fetch/XHR appeared; localStorage contained only `measure-twice-theme` after
  theme selection. CSP has `connect-src 'none'` and `form-action 'none'`.

## Independent review and disposition

Two independent Claude Sonnet reviews examined Standards and Spec separately.
They found the core design sound, with these concrete findings:

- **Standards:** an acceptance claim preceded this note; resolved by recording
  actual checks here. Form restoration risk addressed with autocomplete and
  lifecycle clearing, then checked in the real browser. Accidental brand-link
  navigation removed. Offline card duplication remains deliberate; compare
  its candidate, two cases and questions before changing a frozen round.
- **Spec:** partial exports fixed; missing browser/device/setup fields added;
  baseline versus deployed revision named explicitly; procedural setup rescue
  now has a predeclared 2/5 threshold. Public source/tests can expose the answer;
  the protocol explicitly treats the study as cooperative, not a secure exam.

Review counts before fixes: Standards one claim problem plus one privacy risk;
Spec three gaps plus two smaller risks. No new infrastructure, participant
analytics or lesson solutions were introduced.

## Limits

This is a small near-transfer task with an explicit rule. Spotting the boolean
operator mismatch can be easier than reviewing real code. It is not evidence
of long-term retention, mastery, causal efficacy or broad usability.

Firefox/Safari form restoration, screen-reader output, forced colors and full
keyboard-only traversal were not independently qualified. The browser checks
do not rerun Codespaces or four-runtime lesson acceptance, since those assets
are unchanged. Hosting adds ordinary GitHub Pages requests; the task itself
does not send or persist responses. A participant's downloaded file and browser
history are outside the task's clearing behavior.

Publication must be checked separately against the pushed source, exported
`try/` tree and live checkpoint URL. No human results can be claimed from this
software acceptance record.

## Visual revision: modeled printer

After the initial pilot publication, Cody requested more engaging graphics,
rejected the hand-drawn printer perspective, and approved the Blender render
as a reusable starting point that should also be used now. Saved authoring
assets and reproduction steps are in `tools/art/README.md`.

The checkpoint now uses a transparent 63,760-byte WebP rendered in Blender 4.3.2
from one shared coordinate system. Its frame, bed, motion rails, gantry, hotend,
spool supports and controls are actual geometry under an orthographic camera.
SVG remains for the small front-view printer diagrams and review icons.

The two executed starter results became illustrated test slips; their inputs,
expectations and candidate function are unchanged. No missing case, answer,
score or new learner gate was added. Existing opening assets remain unchanged.

Real T3 browser inspection covered the raster layout at 1280 x 900 and 360 x 800,
light and dark. No horizontal page overflow; printer loaded at 1100 x 1100;
mobile test slips displayed the actual Allow/Refuse results. A synthetic partial
response still requested a real download. No fetch/XHR or response storage was
observed. All 16 Node checks, JavaScript syntax and Blender script Ruff lint and
format checks passed. The page is not animated, so no new motion was introduced.

This visual revision has not been tested with participants. Record the deployed
revision before beginning the round; do not combine later visual variants with
an already-started baseline without labeling them separately.
