# Lesson 05: Bad input

**Stage 1 · Basics + TDD rhythm** · Languages: PHP · Python · TypeScript · Rust

## What you're learning

Validating untrusted text at Jig's boundary (**exceptions** vs **errors as
values**), catching built-in number parsers that accept too much, and keeping
an object's state unchanged when an operation fails.

This standalone module finishes the **guided 01–05 workshop route**: by the end
you have strict parsers for weights and materials alongside a `Spool` that
protects its own inventory.

## The problem

Until now, every function trusted its caller. Real input comes from people
typing, files, and other programs, and it's often wrong: `"abc"`, `"-5 g"`,
an empty line. Jig has to turn that text into its own types, and when it
can't, say *why* instead of crashing or, worse, quietly carrying on with a
nonsense value.

Lesson 03 also left a promise open: `consume` relied on every caller checking
`can_print` first. In this lesson the spool stops trusting its callers.

## What you write

| Function | Takes | Success | Failure |
| --- | --- | --- | --- |
| `parse_grams` | text like `"250"`, `"12.5 g"`, `" 40g "` | the number of grams | empty, not a number, or negative |
| `parse_material` | text like `"PLA"`, `" petg "` | a `Material` | unknown material |
| `Spool.consume` | grams | the spool has less filament | not enough filament, and the spool is unchanged |

Rules for `parse_grams`:

- Ignore spaces around the text, and an optional `g` at the end (with or
  without a space before it).
- Empty input (after trimming) is **empty**.
- Zero is fine. A negative number is **negative**.
- Anything else that isn't an ordinary decimal number is **not a number**,
  including `"nan"`, `"inf"`, `"0x10"`, and `"1_000"`.

Rules for `parse_material`: ignore surrounding spaces and letter case. Anything
else, including empty input, is an unknown material.

## Two ways to fail

This is the lesson's real subject. There are two main styles:

- **Exceptions** (PHP and Python here): the function *throws*, and the error
  travels up the call stack until something catches it. The function's
  signature doesn't mention it.
- **Errors as values** (Rust here, and TypeScript in this lesson): the
  function *returns* either a success or an error, and its signature says so.
  The caller has to look at the result to get the value out.

| | How failure is reported | What the caller writes |
| --- | --- | --- |
| PHP | `throw new NotANumber(...)` | `try { ... } catch (InvalidAmount $e) { ... }` |
| Python | `raise NotANumber(...)` | `try: ... except InvalidAmount: ...` |
| TypeScript | `return { ok: false, error: "not a number" }` | `if (!result.ok) { ... }` |
| Rust | `return Err(GramsError::NotANumber)` | `match result { Ok(g) => ..., Err(e) => ... }` or `?` |

The error types are already declared in each stub file; you write the
functions that use them.

TypeScript code more often throws exceptions. This lesson uses a result type
so you can compare the two styles side by side; you'll see both in real code.

## Your parser accepts things you didn't mean

Every language's built-in number parser is more generous than "an ordinary
decimal number". Here's what each one does with some awkward input, as
measured on this course's toolchain (Node 22, Python 3.13, PHP 8.3, Rust 1.97):

| Input | JS `Number()` | Python `float()` | PHP `is_numeric()` | Rust `parse::<f64>()` |
| --- | --- | --- | --- | --- |
| `""` | `0` | error | `false` | error |
| `"0x10"` | `16` | error | `false` | error |
| `"nan"` | `NaN` | `nan` | `false` | `Ok(NaN)` |
| `"inf"` | `NaN` | `inf` | `false` | `Ok(inf)` |
| `"Infinity"` | `Infinity` | `inf` | `false` | `Ok(inf)` |
| `"1_000"` | `NaN` | `1000.0` | `false` | error |

The tests include these cases. In each language, you'll need to reject some of
them yourself. A regular expression that describes the numbers you *do* accept
is one good approach; checking that the result is finite is another.

## New this lesson: you write the tests for `parse_material`

`parse_grams` and `consume` come with tests. `parse_material` comes with one
example. Write the rest as separate test functions (at least three more, so
there are four or more `parse_material` tests in total, with `"material"` in
each new test's name so the guide groups them cleanly) before writing
`parse_material`'s code: different letter cases, surrounding spaces, an unknown
material, and empty input.

Save and watch your new tests fail on the stub first: seeing that intended
failure helps you check that they reach `parse_material`. The guide only
observes a failing run for the group, which an existing starter failure can
satisfy. Inspect each new test's failure message yourself and check that your
cases cover distinct inputs.

## How to work through it

Start with **one language — the one you know best**. Completing the lesson in
one language is a full pass; repeating it in another language (strongest first)
is optional, and particularly rewarding here if you compare an exception
language (PHP or Python) with a result-value language (TypeScript or Rust).

The guide takes you through it step by step: inspect the error types and parser
traps, implement `parse_grams`, implement `Spool.consume`, write your
`parse_material` tests first and watch them fail, implement `parse_material`,
then refactor. In a codespace, follow the Measure Twice panel in the sidebar;
anywhere else, start `./scripts/guide`.

| Language | Stub you edit | Tests |
| --- | --- | --- |
| PHP | `php/parse.php` | `php/test.php` |
| Python | `python/parse.py` | `python/test_parse.py` |
| TypeScript | `ts/parse.ts` | `ts/parse.test.ts` |
| Rust | `rust/src/lib.rs` | `rust/tests/parse.rs` |

<details>
<summary>Working without the guide</summary>

The same steps by hand, for each chosen language:

1. **Red:** `./scripts/check 05 rust` (or `php`, `python`, `ts`)
2. **Green:** `parse_grams` first, then `consume`.
3. **Your tests:** write the `parse_material` tests, see them fail on the stub,
   then implement it.
4. **Refactor:** is the "strip spaces and a trailing g" step easy to read?

</details>

## What's different between the languages

Optional comparison if you try more than one language:

| Question | PHP | Python | TypeScript | Rust |
| --- | --- | --- | --- | --- |
| Does the function signature say it can fail? | | | | |
| What happens if the caller ignores the failure? | | | | |
| How do you pass an error up to *your* caller? | | | | |
| How do you trim spaces from a string? | | | | |

Then answer in your own words:

- Rust's `?` operator and an uncaught exception both pass an error upward.
  What's the difference for someone *reading* the code?
- Why must `consume` leave the spool unchanged when it fails? What would go
  wrong later if it subtracted first and checked afterwards?

## Done when

- [ ] The guide has taken you through lesson 05 in your chosen language (or
  languages; without the guide: `./scripts/check 05 <lang>` passes)
- [ ] You wrote the `parse_material` tests before its code, and saw the
  intended failures first
- [ ] You can explain, for your chosen language, why `"nan"` or `"0x10"` needed
  explicit handling

## Where next: end of the guided 01–05 route

Finishing lesson 05 in your chosen language completes Measure Twice's **guided
workshop route (lessons 01–05)**. It's a clean place to stop: your code and
`.guide-progress.json` history stay in your workspace or codespace when you
return.

When you want to keep going, you have two good options:

- **Continue to [Lesson 06: Batch](../06-batch/README.md):** lessons 06–10 are
  not guided yet, so work directly from each lesson's `README.md` and run
  `./scripts/check 06 <lang>` (for example `./scripts/check 06 python`). Lesson
  06 moves from single spools and materials to collections of print jobs.
- **Optional language comparison:** if you worked in one language, try a second
  one (say pairing Python or PHP exceptions with TypeScript or Rust result
  values) by updating your language list with `./scripts/guide start ...` and
  using the comparison tables in lessons 01–05.

**Read alongside:** *The Rust Programming Language*, chapter 9 ("Error
Handling"): <https://doc.rust-lang.org/book/>
