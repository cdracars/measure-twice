# Lesson 03: Spool

**Stage 1 · Basics + TDD rhythm** · Languages: PHP · Python · TypeScript · Rust

## What you're learning

Grouping related values into an **encapsulated object** (`Spool`) whose state
can only change through its own methods — and designing **all** the tests for a
state-changing method (`consume`) before writing its code.

In Jig, spools are inventory that print jobs draw down over time. You build
`Spool` here as a standalone module first; later lessons connect typed
materials, error handling, and batches of jobs.

## The problem

So far Jig has been loose functions taking loose numbers. Real code passes
around *things*. A **spool** is a thing: it has a material, a diameter, a
density, and an amount of filament left, and it changes as jobs use it up.

In this lesson you build a `Spool` type that keeps those values together and
protects them. Nothing outside the spool should be able to set its remaining
weight directly; the only way to use filament is through the spool's own
`consume` method.

## What you write

A `Spool` type, created with a material name, diameter (mm), density
(g/cm³), and grams remaining:

| Method | Returns | Notes |
| --- | --- | --- |
| `material` | the material name | |
| `grams_remaining` | grams left | read-only from outside |
| `remaining_length_mm` | length of filament left, in mm | lesson 01's formula |
| `can_print(grams)` | `true` if there's enough for a job of that weight | exactly enough counts |
| `consume(grams)` | nothing | uses up filament. Only call it after `can_print` says yes. |

Names follow each language's conventions:

| | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| Create | `new Spool('PLA', 1.75, 1.24, 1000.0)` | `Spool("PLA", 1.75, 1.24, 1000.0)` | `new Spool("PLA", 1.75, 1.24, 1000)` | `Spool::new("PLA", 1.75, 1.24, 1000.0)` |
| Methods | `gramsRemaining()`, `canPrint()` | `grams_remaining` (a property), `can_print()` | `gramsRemaining` (a getter), `canPrint()` | `grams_remaining()`, `can_print()` |

## New this lesson: you write all the tests for one method

`consume` has **no tests at all**. Write them yourself as separate test
functions (at least three, with `"consume"` or `"consuming"` in every test's
name so the guide selects it), before writing `consume`'s code. Things worth
checking:

- Consuming reduces what's left by exactly that amount.
- Two jobs in a row add up.
- Consuming everything leaves zero, and `can_print` then refuses any job.
- The remaining length shrinks too.

Save your new tests and watch them fail on the unfinished stub first: seeing
that intended failure checks that your tests actually call `consume`. (The
guide counts matching tests and checks for a failing run; verifying that your
assertions cover distinct state changes is up to you.)

What about consuming *more* than is left? The spec says callers must check
`can_print` first, so for now that case is undefined. That's a weak design:
a spec that relies on every caller remembering a rule. Lesson 05 fixes it.

## Encapsulation: how private is private?

Each language protects the remaining weight differently, and the differences
matter:

| | How to hide it | How hidden is it? |
| --- | --- | --- |
| PHP | `private` property, public getter | Enforced by the language |
| Python | `_grams_remaining` plus a read-only `@property` | A naming convention. Anyone *can* still write to `_grams_remaining` |
| TypeScript | `#gramsRemaining` (a JavaScript private field) plus a `get` accessor | Enforced at runtime. (TypeScript's `private` keyword only exists at compile time.) |
| Rust | Fields are private to their module by default; expose a method | Enforced by the compiler |

## How to work through it

Start with **one language — the one you know best**. Completing the lesson in
one language is a full pass; repeating it in other languages (strongest first)
is optional when you want to compare how each language enforces privacy and
mutability.

The guide takes you through this step by step: inspect the starter tests and
privacy rules, store the spool's fields, implement `remaining_length_mm` and
`can_print`, write your `consume` tests first and watch them fail, implement
`consume`, then refactor. In a codespace, follow the Measure Twice panel in the
sidebar; anywhere else, start `./scripts/guide`.

| Language | Stub you edit | Tests |
| --- | --- | --- |
| PHP | `php/Spool.php` | `php/test.php` |
| Python | `python/spool.py` | `python/test_spool.py` |
| TypeScript | `ts/spool.ts` | `ts/spool.test.ts` |
| Rust | `rust/src/lib.rs` | `rust/tests/spool.rs` |

<details>
<summary>Working without the guide</summary>

The same steps by hand, for each chosen language:

1. **Red:** `./scripts/check 03 rust` (or `php`, `python`, `ts`)
2. **Green:** fill in the constructor and read-only methods until the given
   tests pass.
3. **Your tests:** write the `consume` tests, see them fail on the stub, then
   implement `consume`.
4. **Refactor:** does `remaining_length_mm` express lesson 01's math clearly
   with named steps?

</details>

## What's different between the languages

Optional comparison if you try more than one language:

| Question | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| What's the constructor called? | | | | |
| How does a method refer to its own object? | | | | |
| What must you write to change a field inside a method? | | | | |
| What must the *caller* write to be allowed to call `consume`? | | | | |
| Where are the fields declared? | | | | |

Hint for the last two rows in Rust: look at `&self` vs `&mut self`, and why
the tests say `let mut spool`.

Then answer in your own words:

- Rust makes you mark both the variable (`let mut`) and the method
  (`&mut self`) before anything can change. The other three let any method
  change any field. What kinds of bugs does Rust's rule prevent?

## Done when

- [ ] The guide has taken you through lesson 03 in your chosen language (or
  languages; without the guide: `./scripts/check 03 <lang>` passes)
- [ ] You wrote the `consume` tests before implementing `consume`, and saw the
  intended failures first
- [ ] You can explain the difference between Python's `_grams_remaining` and
  PHP's `private` (or TypeScript's `#gramsRemaining` / Rust's module privacy)

## Stopping point and next lesson

This is a clean place to stop: reopen the same workspace or codespace next time
to keep your `Spool` code and `.guide-progress.json` history.

Next up is **[Lesson 04: Material](../04-material/README.md)**. Lessons 02 and
03 still stored materials as plain strings like `"PLA"`, leaving room for typos
and `"unknown material"` branches; lesson 04 replaces them with closed types so
invalid choices can't be represented.

**Read alongside:** *The Rust Programming Language*, chapter 5 ("Using
Structs to Structure Related Data"): <https://doc.rust-lang.org/book/>
