# Glossary

The shared vocabulary for Jig and for this course. When code, tests, and docs
use the same words for the same things, the code gets easier to read. That's
the first idea of domain modeling. Add terms as lessons introduce them.

## Workshop (Jig's domain)

**Build Log**
: Dated record of what happened in the workshop: prints, failures, repairs,
  changes. Entries are tied to a project.

**Density**
: Mass per volume of a material, in g/cm³. Used to convert filament length to
  weight. PLA is about 1.24, PETG about 1.27.

**Enclosure**
: A box around a printer that holds in warm air. ABS needs one to avoid
  warping and cracking as it cools.

**FDM (fused deposition modeling)**
: 3D printing by melting plastic **filament** and laying it down layer by
  layer. Jig's first kind of **machine**.

**Filament**
: Plastic wire fed into an FDM printer, sold on **spools**. Common diameters:
  1.75 mm and 2.85 mm.

**G-code**
: The text instructions a printer executes. **Slicers** write estimates such
  as filament used and print time into it as comments.

**Job**
: One piece of work on one **machine**, such as a single print. Moves through
  states: queued, running, done, failed, cancelled.

**Machine**
: Equipment that runs **jobs**: an FDM printer, later a laser cutter or CNC
  router.

**Material**
: What a job uses up: filament, sheet stock, and so on.

**Nozzle temperature**
: How hot the printer's nozzle is, in °C. Each **material** has a range that
  usually works; Jig's starting ranges are in lesson 02.

**Slicer**
: Software that turns a 3D model into **G-code** for a specific printer.

**Spool**
: A reel of filament with a material, a diameter, and an amount remaining.

## Course

**Closed type**
: A choice restricted to a declared set of values. Lesson 04's material can
  be PLA, PETG, ABS or TPU; an unknown outside name must be handled before it
  becomes one of those values.

**Encapsulation**
: Keeping an object's state behind operations that protect its rules. A
  spool exposes its remaining grams for reading and changes them through
  `consume`, rather than allowing callers to overwrite the balance.

**Errors as values**
: Reporting an operation's success or failure as its result. In lesson 05,
  the caller inspects that result before using a parsed weight or material.

**Exception**
: A failure that travels up the call stack until a caller catches it. Lesson
  05 compares this with returning an error as a value.

**Mutation**
: A change to an existing object's state. Consuming filament changes the
  same spool's remaining grams, so a later job sees the new balance.

**ADR (architecture decision record)**
: A short document recording one decision, its context, and its
  consequences. Lives in `docs/adr/`.

**Boundary value**
: An input at or just past the edge of a range, such as 190 and 189 for a
  range starting at 190. Bugs cluster there, so tests should too.

**Guide**
: `./scripts/guide`, which takes you through a lesson one step at a time and
  re-runs that step's tests every time you save.

**Guide panel**
: The Measure Twice view in VS Code's sidebar. It shows the guide's current
  step, with buttons for hints and for opening the lesson's files.

**Ping-pong pairing**
: Two people sharing one task: one writes a failing test, the other writes the
  code that makes it pass, then they swap. Lessons 01 and 02 use it as a
  setup; you don't need a partner.

**Red, green, refactor**
: The TDD loop. Red: a failing test. Green: the simplest code that passes.
  Refactor: improve the code while the tests stay green.

**Stub**
: A function with the right name and signature whose body is a `TODO`. You
  replace the body.

**TDD (test-driven development)**
: Writing a failing test before the code that makes it pass.
