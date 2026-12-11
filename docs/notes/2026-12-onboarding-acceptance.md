# Onboarding acceptance, 2026-12-11 UTC

Source baseline: `deaadff52389451a9cbf77c093d39f36c6e3c4dc`.
Candidate exercised: initial fresh Codespace at `44c024c`, updated in place to
`ce02dd1`, then `cb4564fcea5cabf36d9b1aec38af85945339f2f3` with a forced panel
reinstall and browser reload. This is one supervised operator run, not a study
of newcomer usability or learning outcomes.

## Real browser journey

GitHub Codespaces, signed-in repository owner, default 2-core / 8 GB machine.
Only a newly created disposable Codespace was used; existing learner work and
the solutions branch were untouched. No exercise was implemented.

| Requirement | Driven action and observation | Result |
| --- | --- | --- |
| Fresh setup | Created Codespace from candidate branch; trusted the folder | Passed at 44c024c |
| Installed extension | Actual post-attach remote CLI registered the packaged VSIX; panel appeared without a manual reload | Passed at 44c024c |
| One-language start | Selected Python in the panel; lesson README, tests and stub opened | Passed at 44c024c |
| Expected initial failures | First reading step showed six intentional TODO failures | Passed at 44c024c |
| Panel controls | Tests/file buttons opened their files; Done advanced to step 2; hint showed with two remaining; Full output revealed the guide terminal | Passed at 44c024c |
| Resume | Quit with q, restarted, and retained step 2 and the first hint | Passed at ce02dd1 |
| Bad progress | Backed up disposable progress, wrote malformed JSON, launched guide; panel retained progress.load / startup and recovery instructions | Passed at ce02dd1 |
| Recovery after moving bad file aside | Try again originally did nothing; fixed guard, installed cb4564f VSIX and reloaded; Try again launched setup, Python selection returned to step 1 | Failed before, passed at cb4564f |
| Preserve prior progress | Restored the valid disposable backup and restarted; step 2 and hint 1 returned | Passed at cb4564f |
| Updated package | Real attached remote CLI accepted the corrected dotless OPC content types and verified extension registration | Passed at cb4564f |

Browser screenshots and a recording were captured in the local T3 artifact
store. They are session evidence, not repository runtime dependencies.

## Automated and review evidence

- Candidate cb4564f push [CI run](https://github.com/cdracars/measure-twice/actions/runs/48709463352):
  lint job passed, including guide tests, guide structure, panel tests,
  container installer checks, Python lint/format, TypeScript checking, PHP
  syntax and Rust lint/format.
- Guide suite: 120 tests; local Windows and WSL runs passed with platform skips.
- Panel suite: 31 tests passed, including the real extension activation and
  state-to-view boundary with a stand-in VS Code API.
- Container suite: 11 tests passed on WSL with a labeled mock CLI and mocked
  warmup failures. Actual CLI/VSIX installation was separately exercised above.
- Independent Standards and Spec reviews found active-guide state clobbering,
  the recovery guard, unsafe extension-store guessing, and invalid OPC suffixes.
  The candidate fixes these; regression tests cover the affected boundaries.
- The existing feature-branch exercise jobs fail on intentional unsolved
  filament stubs. Their logs were inspected. Exercise checks remain unchanged.

## Limits

Local Docker/Dev Container creation was unavailable. Minimum runtime versions,
macOS, native Linux installation, interrupted real provisioning and a full
container rebuild were not qualified. Missing-tool display/retry is covered by
executed extension tests rather than uninstalling tools from the live Codespace.
The latest source was installed into the initial Codespace; there was no second
fresh creation at cb4564f.

The root README initially opens as source Markdown. The guide opens the lesson
README as a rendered preview. These observations do not establish that a new
learner can complete onboarding unaided.
