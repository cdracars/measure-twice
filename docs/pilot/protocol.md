# Facilitator protocol

Plan roughly 30–45 minutes. This is a suggested session length, not a speed
target or learner score. Stop whenever the participant wishes. Do not coach
them into success and then record the task as unaided.

## Before the session

- Assign P01–P05 yourself. Keep any contact/consent material outside the public
  repository. No recording is required; get separate consent if you choose to
  record anything outside this kit.
- Record the mission's deployed source, checkpoint version `printer-review-v1`,
  browser, device, chosen language and prior Git/editor familiarity. Do not
  copy personal environment details or credentials into the notes.
- The download's `openingBaselineRevision` names the unchanged opening baseline;
  it does not detect a deployment. Record the actual deployed source separately.
- Ask whether they prefer local setup or are willing and able to consider
  Codespaces on their own account. Review the course's current setup/billing
  guidance together before creating a resource. Do not create accounts, spend
  money, change budgets or bypass trust decisions for them.
- Have the product link ready. Open the checkpoint later in another tab so the
  completed mission remains available for the existing course handoff.
- Keep answer keys and this protocol out of the participant's view. The
  source is public; this is cooperative research, not an anti-cheating system.

## Read this aloud

“We're testing the course, not you. Please say what you're trying to do and
what you expect. It's fine to be unsure, ask for help or stop. We'll take short
notes without your name. The checkpoint can download your own answers, but
doesn't send them to us. Share that file only if you want to. Is that okay?”

If they decline, stop and record only that the session did not proceed; do
not retain their responses. Ask permission for any direct quote you retain.

## Part A: existing opening

Say: “Try this short mission as you normally would. Tell me what you think is
happening.” Give only the public opening URL. Let them choose a theme and
use the ordinary hints without penalty.

Note approximate start/end times manually, first meaningful action, confusion
about tests and stock, choices/retries, hint use, interruptions and any help.
If asked for help, first ask “What are you trying to do?” Log any procedural
or conceptual help you give. Do not withhold help to frustrate them.

At the ending, ask: “What did the original tests miss? Why could they all pass?”
Capture their words before any teaching or debrief. A correct explanation is
about coverage, not simply “the code was wrong.” Reusing the original numbers
is a valid regression test; do not reject it as a learning failure by itself.

## Part B: unfamiliar reasoning checkpoint

Open `checkpoint.html` in a new tab. Ask them to work without an assistant or
hints for this part and to say when unsure. Plain language, pseudocode and
their strongest language are all acceptable. Do not require JavaScript syntax.
Let them read the requirement and write the three responses themselves.

If they ask for a hint, offer to record their current attempt and move to an
assisted discussion. Mark the independent attempt incomplete/assisted as
appropriate. They can continue learning; do not retroactively mark it unaided.

An optional download is a convenience, not a completion gate. Verbal responses
with consented facilitator notes are equally acceptable. Before showing the
rubric, record the participant's reasoning and their proposed expectation.

### Facilitator rubric — do not show before the response

The existing tests cover online+idle and offline+busy. They do not separate the
two conditions. Either of these is a valid counterexample:

- Online **and busy**: should refuse; current `online || !busy` allows it.
- Offline **and idle**: should refuse; current code allows it.

A justified repair requires both online and idle. `online && !busy`, equivalent
sequential guards, or an accurate explanation in another language all qualify.
Do not require a particular phrase, function name or source-code formatting.

Record these independently:

1. Opening coverage explanation: clear / partial / absent / not observed.
2. New test: valid inputs **and** correct expected result / partial / invalid /
   not observed. One valid counterexample suffices; both are not required.
3. Decision/repair justification: consistent with the requirement / partial /
   inconsistent / not observed.
4. Assistance: none / procedural only / conceptual / not observed.

Agreement with a repair by guessing is different from explaining it. Missing
JS syntax is different from a reasoning gap. Record evidence for the rating;
do not convert these observations into a claim of mastery.

## Part C: handoff to actual code

Before debriefing Part B, return to the completed opening mission. Say: “You
want to continue in the language you know best. Find how to start, open the
first exercise file and make your first edit.” Use the existing route.

Observe setup choices, documentation navigation, trust/tool errors, wait time,
reaching the language picker, finding the file and a learner-written edit.
Do not supply an exercise answer or edit an existing test. An edit need not be
correct to count as reaching the work; test correctness is a separate fact.

If an account, cost decision, unavailable hardware or lack of time blocks
continuation, record “not reached” and the reason. Do not mark their reasoning
wrong. Do not silently exclude that journey from the handoff count.

## Debrief and storage

Ask: “What made you want to continue or stop? What did you expect to happen
next? What would you change first?” Explain the unfamiliar case after the
independent response is recorded. End with an invitation to stop; unfinished
work is allowed.

Put actual notes/downloads only in the ignored `.local/pilot/` directory or
another agreed private location. Retain only consented observations; agree
retention/deletion with participants. Do not attach raw results to a public PR.
Keep baseline observations, interpretation and proposed changes separate.
The checkpoint may prime later behavior; this sequence is not an A/B test.
It is a short near-transfer task with an explicit requirement. Recognizing an
operator mismatch is possible; success here is weak evidence of reasoning in
unfamiliar real code. Public source and tests expose the answer to anyone who
looks; do not present this as a blinded or secure assessment.
