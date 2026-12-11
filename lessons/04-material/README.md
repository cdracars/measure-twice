# Lesson 04: Material

**Stage 1 · Basics + TDD rhythm** · Languages: PHP · Python · TypeScript · Rust

## What you're learning

Replacing free-form strings with **closed types** (`Material` and `Verdict`) so
invalid values cannot exist inside Jig's domain checks — and porting boundary
tests to typed inputs and outputs.

This is still a standalone module building toward Jig: inside the module, every
function can rely on receiving one of the four known materials. Lesson 05 adds
the parsers that turn messy outside text into a `Material` or a clear error.

## The problem

Lesson 02 passed materials around as strings, and returned verdicts as
strings too. That caused two kinds of bugs, and you probably met both:

- A caller could ask about `"pla"` or `"Nylon"`, so every function needed an
  `"unknown material"` case.
- A caller checking for `"too_cold"` instead of `"too cold"` would silently
  never match.

An **enum** is a type with a fixed list of possible values. If `Material` can
only be PLA, PETG, ABS, or TPU, there is no unknown material to handle: the
bad value can't be created in the first place. That idea, *make invalid
states impossible to represent*, comes back throughout the course.

## What you write

A `Material` type with exactly four values, and a `Verdict` type with exactly
three (too cold, OK, too hot). Then:

| Function | Returns | Values |
| --- | --- | --- |
| density | g/cm³ | PLA 1.24, PETG 1.27, ABS 1.04, TPU 1.21 |
| nozzle range | (min °C, max °C) | Same as lesson 02: PLA 190–220, PETG 220–250, ABS 230–260, TPU 210–230 |
| needs enclosure | `true` / `false` | Only ABS |
| nozzle verdict | a `Verdict` | Both ends of the range count as OK |

The densities and temperatures are typical starting values. Check your
filament maker's data sheet for real prints.

How each language spells it:

| | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| Material values | `Material::PLA` | `Material.PLA` | `"PLA"` | `Material::Pla` |
| Verdict values | `Verdict::TooCold` | `Verdict.TOO_COLD` | `"too cold"` | `Verdict::TooCold` |
| Methods | `$m->density()`, `$m->nozzleRange()`, `$m->needsEnclosure()` | `m.density()`, `m.nozzle_range()`, `m.needs_enclosure()` | functions: `density(m)`, `nozzleRange(m)`, `needsEnclosure(m)` | `m.density()`, `m.nozzle_range()`, `m.needs_enclosure()` |
| Verdict | `nozzle_verdict($m, $c)` | `nozzle_verdict(m, c)` | `nozzleVerdict(m, c)` | `nozzle_verdict(m, c)` |
| Every material | `Material::cases()` | `list(Material)` | `MATERIALS` | `Material::ALL` |

### Why TypeScript looks different

TypeScript has an `enum` keyword, but this course runs TypeScript directly in
Node, which only *strips* types and can't run `enum` (it generates code). Most
modern TypeScript uses a **union of string literals** instead:

```ts
type Verdict = "too cold" | "ok" | "too hot";
```

That's still a closed set: `nozzleVerdict` can't return `"too_cold"`, because
the type checker rejects it. Run `npm run typecheck` to see that safety; the
tests alone won't show it.

## New this lesson: port your boundary tests

`nozzle_verdict` comes with one example test. Write the rest yourself as
separate test functions (at least four new boundary tests, so there are five or
more `nozzle_verdict` tests in total), before writing `nozzle_verdict`'s code.
You did this thinking in lesson 02: where are the boundaries? Cover them (`min`,
`min - 1`, `max`, `max + 1`) across at least two materials. Name each test
after the material and expected result, including `"verdict"` in each new
name (for example `"PLA minimum verdict is OK"`), so the guide selects it.

Save and watch your new boundary tests fail on the stub first: seeing that
intended failure helps you check that they reach `nozzle_verdict`. The guide
only observes a failing run for the group, which an existing starter failure
can satisfy. Inspect each new test's failure message yourself and check that
your inputs sit on the real edges.

Notice what you *don't* need to test any more: unknown materials.

## How to work through it

Start with **one language — the one you know best**. Completing the lesson in
one language is a full pass; repeating it in other languages (strongest first)
is optional when you want to compare enums, methods on enums, and string-literal
unions.

The guide walks you through it step by step: inspect the closed types and
starter tests, implement `density` and `nozzle_range`, implement
`needs_enclosure`, write your `nozzle_verdict` boundary tests first and watch
them fail, implement `nozzle_verdict`, then refactor. In a codespace, follow
the Measure Twice panel in the sidebar; anywhere else, start `./scripts/guide`.

| Language | Stub you edit | Tests |
| --- | --- | --- |
| PHP | `php/material.php` | `php/test.php` |
| Python | `python/material.py` | `python/test_material.py` |
| TypeScript | `ts/material.ts` | `ts/material.test.ts` |
| Rust | `rust/src/lib.rs` | `rust/tests/material.rs` |

<details>
<summary>Working without the guide</summary>

The same steps by hand, for each chosen language:

1. **Red:** `./scripts/check 04 rust` (or `php`, `python`, `ts`)
2. **Green:** implement density, nozzle range, and needs enclosure.
3. **Your tests:** write the `nozzle_verdict` boundary tests, see them fail on
   the stub, then implement it.
4. **Refactor:** make `nozzle_verdict` reuse the nozzle range method instead of
   repeating the table.

</details>

## What's different between the languages

Optional comparison if you try more than one language:

| Question | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| Can an enum value carry methods? | | | | |
| If you add a fifth material and forget to update `density`, when do you find out? | | | | |
| Can you get a list of every value? | | | | |
| Can you compare two values with `==` / `===`? | | | | |

Try the second row for real: add `NYLON` (or `Nylon`) to `Material` in each
language without updating anything else, and run the type checker, the
compiler, and the tests. Write down which one tells you first. Then undo it.

Then answer in your own words:

- Where did lesson 02's `"unknown material"` case go? What does that do to
  the number of tests you need?
- Rust's compiler checks every `match` covers every case. TypeScript can do
  the same with a `never` check in the `default` branch. Look it up: how does
  it work?

## Done when

- [ ] The guide has taken you through lesson 04 in your chosen language (or
  languages; without the guide: `./scripts/check 04 <lang>` passes)
- [ ] If you worked in TypeScript (and installed packages with `npm ci`),
  `npm run typecheck` passes
- [ ] You wrote boundary tests for `nozzle_verdict` before its code, and saw
  the intended failures first
- [ ] You can explain how a closed type removes the need for an "unknown" case
  inside domain functions

## Stopping point and next lesson

This is a clean place to stop: reopen the same workspace or codespace next time
to keep your code and `.guide-progress.json` history.

Where did the `"unknown material"` problem actually go? To the outer edge of
the program, where humans type text and files get parsed. Next up is
**[Lesson 05: Bad input](../05-bad-input/README.md)** — the final lesson in
this guided 01–05 workshop route — where you parse messy text into numbers and
`Material` values and make `Spool.consume` refuse oversized jobs cleanly.

**Read alongside:** *The Rust Programming Language*, chapter 6 ("Enums and
Pattern Matching"): <https://doc.rust-lang.org/book/>
