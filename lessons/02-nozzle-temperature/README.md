# Lesson 02: Nozzle temperature

**Stage 1 · Basics + TDD rhythm** · Languages: PHP · Python · TypeScript · Rust

## What you're learning

Writing tests yourself, before the code, and choosing inputs that catch bugs.

**The setup:** you swap roles. In lesson 01 a teammate wrote the tests and you
made them pass. `nozzle_verdict` still comes with their tests, but
`needs_enclosure` comes with just one, and you write the rest before its code.
This back-and-forth, where one person writes a failing test and the other makes
it pass, is called **ping-pong pairing**. You don't need a partner: here you
play both sides.

You also meet **boundary values**: the inputs at the very edge of a range,
where bugs cluster. Both are how you check code you didn't write, including
code an AI wrote.

## The problem

Before Jig starts a print job, it should catch obvious mistakes, such as
printing PETG at a PLA temperature. Each material has a range of nozzle
temperatures that usually works. Outside it, the plastic doesn't melt
properly (too cold) or degrades and strings (too hot).

Jig's starting ranges, in °C:

| Material | Min | Max |
| --- | --- | --- |
| PLA | 190 | 220 |
| PETG | 220 | 250 |
| ABS | 230 | 260 |
| TPU | 210 | 230 |

These are typical starting points, not universal truths. Every filament maker
prints its own range on the spool. For this lesson, the table is the spec.

Some materials also want an **enclosure**, a box around the printer that
keeps warm air in. ABS shrinks as it cools, and drafts make it warp and
crack. Of the four materials above, only ABS needs an enclosure.

## What you write

| Function | Takes | Returns |
| --- | --- | --- |
| `nozzle_verdict` | material name, nozzle temperature (°C, whole number) | `"too cold"`, `"ok"`, `"too hot"`, or `"unknown material"` |
| `needs_enclosure` | material name | `true` or `false` (unknown materials: `false`) |

(TypeScript: `nozzleVerdict` and `needsEnclosure`.)

Material names are exact: `"PLA"`, not `"pla"`. Both ends of each range count
as `"ok"`.

## New this lesson: you write some of the tests

`nozzle_verdict` comes with tests, as in lesson 01. `needs_enclosure` comes
with **one** example test. Before you write any of its code:

1. Write the rest of its tests as separate test functions (put `"enclosure"`
   in each test's name so the guide selects it). Ask: what inputs could the
   code get wrong? Cover every material in the table (`PLA`, `PETG`, `TPU`,
   alongside the given `ABS` test), plus one that isn't in it (five
   `enclosure` tests in total).
2. Run them and watch them fail on the unfinished stub.
3. Then write the code.

Watching a new test fail for the intended reason checks that your test
actually reaches the unfinished behaviour. (Later, once code exists, a new
test can legitimately pass right away if existing logic already covers that
case — what matters is checking *why* it failed or passed.) Note that the
guide can only count matching test names and observe a failing run; making
each test cover a distinct case is up to you.

## Boundary values

Look at the `nozzle_verdict` tests. Most of them sit right at the edge of a
range: 190 and 189, 220 and 221. Bugs cluster at boundaries: `<` where you
meant `<=`, or a range off by one. Testing the middle of a range (205) finds
almost nothing that testing 190, 189, 220 and 221 wouldn't.

When you write your own tests from now on, ask where the boundaries are.

## How to work through it

Start with **one language — the one you know best**. Completing the lesson in
one language is a full pass; repeating it in other languages (strongest first)
is optional when you want to compare how each language handles multi-way
branching.

The guide takes you through this one step at a time: make the
`nozzle_verdict` tests pass, write the `needs_enclosure` tests and watch them
fail, make them pass, then refactor. It re-runs the tests every time you save,
and it only counts your `needs_enclosure` tests once it has seen them fail. In
a codespace, the Measure Twice panel in the sidebar takes you through it, with
the guide running in a terminal behind it; anywhere else, start it with
`./scripts/guide`.

| Language | Stub you edit | Tests |
| --- | --- | --- |
| PHP | `php/temperature.php` | `php/test.php` |
| Python | `python/temperature.py` | `python/test_temperature.py` |
| TypeScript | `ts/temperature.ts` | `ts/temperature.test.ts` |
| Rust | `rust/src/lib.rs` | `rust/tests/temperature.rs` |

<details>
<summary>Working without the guide</summary>

The same steps by hand, for each language:

1. **Red:** `./scripts/check 02 rust` (or `php`, `python`, `ts`)
2. **Green:** make the `nozzle_verdict` tests pass.
3. **Your tests:** write the `needs_enclosure` tests, see them fail, then make
   them pass.
4. **Refactor:** with everything green, make it clearer.

</details>

## What's different between the languages

Optional comparison if you try more than one language — all four have a way to
choose between several cases, and they behave differently:

| Question | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| What's the multi-way branch called? | | | | |
| Is it an expression (gives a value) or a statement? | | | | |
| What happens if no case matches? | | | | |
| Does it fall through to the next case if you forget something? | | | | |
| Does the compiler or interpreter check you covered every case? | | | | |

Hints for finding out: PHP 8 has both `switch` and `match`. Python 3.10 added
`match`. TypeScript has `switch`. In Rust, try deleting the `_` arm of your
`match` and read the compiler error.

Then answer in your own words:

- The verdicts are plain strings. What happens if a caller checks for
  `"too_cold"` instead of `"too cold"`? Which of the four languages would
  catch that mistake, and when? (Lesson 04 fixes this with enums.)

## Done when

- [ ] The guide has taken you through lesson 02 in your chosen language (or
  languages; without the guide: `./scripts/check 02 <lang>` passes)
- [ ] You wrote the `needs_enclosure` tests (covering all four materials plus
  an unknown one) before its code, and saw the intended failures first
- [ ] You can explain why the tests use 189, 190, 220 and 221 rather than 205

## Stopping point and next lesson

This is a clean place to stop: your files and `.guide-progress.json` save your
place when you reopen the same workspace or codespace.

Next up is **[Lesson 03: Spool](../03-spool/README.md)**, where Jig moves from
loose functions taking separate numbers and strings to an encapsulated `Spool`
object — and you write every test for a state-changing method (`consume`) from
scratch.

**Read alongside:** *The Rust Programming Language*, chapter 3.5 ("Control
Flow") and chapter 6.2 ("The `match` Control Flow Construct"):
<https://doc.rust-lang.org/book/>
