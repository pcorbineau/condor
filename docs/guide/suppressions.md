# Suppressions

To accept a gap on purpose, put a comment on the decision's line or on the line above it:

```c
// condor-ignore: defensive check, hardware guarantees ready && !busy
if (ready && !busy) { ... }

if (x > 0 && y > 0) { ... }  // condor-ignore: legacy API, covered by system tests
```

Like clang-tidy's `NOLINTNEXTLINE` and `NOLINTBEGIN`/`NOLINTEND`, you can also target the next line or a
block:

```c++
// condor-ignore-nextline: defensive check, hardware guarantees ready && !busy
if (ready && !busy) { ... }

// condor-ignore-begin: legacy API, covered by system tests
bool legacy_a(int x, int y) { return x > 0 && y > 0; }
bool legacy_b(int x, int y) { return x > 0 || y > 0; }
// condor-ignore-end
```

| Comment | Applies to |
|---|---|
| `condor-ignore[: reason]` | its own line and the next one |
| `condor-ignore-nextline[: reason]` | the next line |
| `condor-ignore-begin[: reason]` ... `condor-ignore-end` | every line in between (the reason goes on `begin`) |

A [template function that no test instantiates](cmake.md#template-functions) is exempted the same way: put
the comment on the line before `template <...>`, or wrap the template in a `begin`/`end` block.

- Suppressed decisions are left out of the totals. Reports show them with the status `suppressed`, and the JSON includes `suppressed_reason`.
- Always give a reason. A suppression without one still applies but triggers the warning
  `CONDOR_SUPPRESSION_NO_REASON`.

!!! tip
    Before you suppress a gap, check whether the condition is actually needed. A condition that can never change
    the outcome usually means the expression can be simplified. Condor already detects infeasible conditions
    automatically, so you don't need to suppress those.

To exclude entire directories, such as third-party code, use `EXCLUDE` in [`condor_setup`](cmake.md#condor_setup).
