# MC/DC concepts

**Modified Condition/Decision Coverage** (MC/DC) requires that every condition in a decision be shown to
change the decision's outcome on its own. It's required by standards such as DO-178C (DAL A) and ISO 26262 (ASIL D).

## Vocabulary

Decision
:   A boolean expression with two or more conditions that controls a branch, for example `a && (b || c)`.
    With `DECISIONS all`, a single condition such as `if (a)` counts as a decision too.

Condition
:   A boolean sub-expression that contains no `&&` or `||` operator: `a`, `b`, `c`. Condor numbers them `C1`, `C2`, ...

Test vector
:   The values the conditions had during one evaluation, plus the result. Each condition is `T`, `F`, or `-`. A `-` means the condition wasn't
    evaluated because of short-circuiting, for example `b` and `c` when `a` is false.

Independence pair
:   Two executed vectors with different outcomes, where the condition differs and every other condition is
    either equal in both or not evaluated in one of them. This is unique-cause MC/DC with short-circuit, as defined by LLVM.
    See [Which MC/DC definition](#which-mcdc-definition).
    A condition is **covered** once such a pair exists.

Coverage %
:   Covered conditions divided by measurable conditions. Infeasible and suppressed conditions aren't counted.

MC/DC needs **at least N+1 tests** for N conditions.

## Worked example: `a && (b || c)`

A minimal test set:

| # | a | b | c | result |
|---|---|---|---|---|
| 1 | T | T | - | true |
| 2 | F | - | - | false |
| 3 | T | F | F | false |
| 4 | T | F | T | true |

- **C1 `a`**: vectors 1 and 2. `b` and `c` aren't evaluated in vector 2, so they don't count against the pair.
- **C2 `b`**: vectors 1 and 3. `c` isn't evaluated in vector 1.
- **C3 `c`**: vectors 3 and 4.

## Which MC/DC definition

Condor uses LLVM's **unique-cause MC/DC with short-circuit**: in a pair, only the condition under test may change;
the others must be equal or not evaluated.

DO-178C also accepts **masking MC/DC**, where other conditions may change if their effect on the outcome is masked.
Every unique-cause pair is also a masking pair, so Condor is conservative: a condition it reports as covered is covered
under masking MC/DC too, but it may report gaps that masking MC/DC would accept.

## Suggested tests

Suggestions are **logical condition vectors** (`T`/`F`/`-` per condition plus the expected outcome), not concrete
function inputs. Choosing argument values that produce those condition values is up to you.

## Decision statuses

| Status | Meaning |
|---|---|
| `covered` | Every measurable condition has an independence pair |
| `partial` | The decision ran, but some conditions are missing a pair |
| `not_reached` | No test executed the decision |
| `suppressed` | Excluded with [`condor-ignore`](../guide/suppressions.md) |

## Infeasible conditions

Some conditions can never change the outcome on their own:

- **Coupled conditions**: the same expression appears twice, as in `x && y && x` (whitespace ignored), so they can't be varied independently. Conditions with calls, `++`, `--` or assignments are never treated as coupled.
- **Masked by structure**: the shape of the expression means the condition never decides the result.

Condor leaves these out of the percentage and lists each one with the reason (shown dimmed in the terminal and in the `infeasible[]` list in JSON).
They often point to code that can be simplified.

## What is measured

Condor reports every source file of the instrumented targets, including files that no test reaches.
Those files are listed at 0%, with their decisions marked `not_reached`:

--8<-- "snippets/terminal/untested-files.html"

Code in headers is measured too: templates, inline and `constexpr` functions, class methods defined in the header, and lambdas.

- **Templates**: a template instantiated for several types is reported as **one** decision, and the tested inputs from all instantiations are combined.
  A template that's never instantiated generates no code; Condor still lists it and reports its decisions as not reached
  (see [Template functions](../guide/cmake.md#template-functions)).
- **`constexpr`**: only evaluations at run time count. Compile-time uses, such as `static_assert` and constant expressions, aren't coverage.
- **Macros**: the decision is reported at the macro definition, and all expansions of the macro are merged into that one decision. This is a current limitation.
- **Headers**: header code is only measured when the code that includes it is instrumented. Use an INTERFACE library or
  `condor_instrument(<lib> CONSUMERS)`. See [`condor_instrument`](../guide/cmake.md#condor_instrument).
