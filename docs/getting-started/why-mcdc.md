# Why MC/DC: a bug that 100% coverage missed

This page follows a real C++ function with Catch2 tests. Line coverage and decision coverage were both 100%, and every
test passed, yet the function had a bug. MC/DC found it.

??? info "Reproduce it"
    The example is in [`examples/catch2-overheat/`](https://github.com/pcorbineau/condor/tree/main/examples/catch2-overheat), in its "before" state.

    ```sh
    cmake -S examples/catch2-overheat -B build-overheat -G Ninja \
      -DCMAKE_CXX_COMPILER=clang++ -DCONDOR_ENABLE=ON
    cmake --build build-overheat --target condor
    ```

    Catch2 v3 comes from `find_package(Catch2 3)`, or FetchContent downloads it if it isn't installed. The project uses
    `condor_setup(THRESHOLD 100 REPORTS terminal json html)`, `condor_instrument(overheat)` and `condor_add_test(test_overheat)`.

## The code

```cpp title="include/overheat.hpp"
// Requirement REQ-42: raise the overheat alarm when the temperature is
// above 90 °C, or above 70 °C while the cooling fan is broken.
bool overheat_alarm(int temperature_c, bool fan_broken);
```

```cpp title="src/overheat.cpp"
bool overheat_alarm(int temperature_c, bool fan_broken)
{
    return temperature_c > 70 || (temperature_c > 90 && fan_broken);
}
```

The two thresholds were swapped by a copy-paste mistake. Can you see the problem? The tests below didn't catch it.

## Step 1: Green tests, 100% coverage

```cpp title="tests/test_overheat.cpp"
TEST_CASE("alarm when the motor is very hot", "[REQ-42]")
{
    CHECK(overheat_alarm(95, false));
}

TEST_CASE("no alarm when the motor is cool", "[REQ-42]")
{
    CHECK_FALSE(overheat_alarm(50, false));
}
```

- Catch2 reports `All tests passed (2 assertions in 2 test cases)`.
- `llvm-cov` reports 100% of functions and 100% of lines (3/3).
- The `return` expression evaluated to both true (95 °C) and false (50 °C), so decision coverage is also complete.

The bug ships: at 80 °C with a working fan, the alarm fires. Worse, the "fan broken" logic never has any effect.

!!! note
    LLVM's per-condition branch counters do show 3/6 (50%). But they only say that some condition outcomes
    were never seen. They don't tell you which test to write, or that one of those tests is impossible.

Condor's output:

--8<-- "snippets/terminal/overheat-before.html"

In the HTML report, the dashed red arcs from C2 and C3 are branches that no test ever took:

![Decision graph before](../assets/overheat-before-light.png){ .condor-shot .condor-light }
![Decision graph before](../assets/overheat-before-dark.png){ .condor-shot .condor-dark }

[Open this report](../demo/report/files/src_overheat.cpp.html){ .md-button }

## Step 2: The suggested test is impossible

Condor asks for a test where `temperature_c > 70` is **false** and `temperature_c > 90` is **true**. No integer
meets both conditions. This means `temperature_c > 90 && fan_broken` can never change the result: it's dead logic.

MC/DC requires every condition to show that it affects the result. When a condition can't, the code either has a bug or
contains something redundant. Re-reading REQ-42 shows that the thresholds are swapped.

Write the tests that REQ-42 actually needs for the "fan broken" clause: 80 °C with the fan broken, and 80 °C with the fan working.

```diff title="tests/test_overheat.cpp"
 TEST_CASE("no alarm when the motor is cool", "[REQ-42]")
 {
     CHECK_FALSE(overheat_alarm(50, false));
 }
+
+// condor C2/C3: "above 70 °C while the fan is broken" must matter on its own.
+TEST_CASE("alarm when warm and the fan is broken", "[REQ-42]")
+{
+    CHECK(overheat_alarm(80, true));
+}
+
+TEST_CASE("no alarm when warm and the fan works", "[REQ-42]")
+{
+    CHECK_FALSE(overheat_alarm(80, false));
+}
```

Run against the buggy code, the new test fails:

--8<-- "snippets/terminal/catch2-failure.html"

## Step 3: Fix the code

```diff title="src/overheat.cpp"
-    return temperature_c > 70 || (temperature_c > 90 && fan_broken);
+    return temperature_c > 90 || (temperature_c > 70 && fan_broken);
```

--8<-- "snippets/terminal/overheat-after.html"

Each condition now has an independence pair. Four tests is the minimum for three conditions (N+1).

| Condition | Pair | Catch2 tests |
|---|---|---|
| C1 `> 90` | #4 vs #1 | 95 °C vs 50 °C |
| C2 `> 70` | #3 vs #1 | 80 °C with the fan broken vs 50 °C |
| C3 `fan_broken` | #3 vs #2 | 80 °C with the fan broken vs 80 °C with the fan working |

![Decision graph after](../assets/overheat-after-light.png){ .condor-shot .condor-light }
![Decision graph after](../assets/overheat-after-dark.png){ .condor-shot .condor-dark }

## Summary

| | Before | After |
|---|---|---|
| Line / decision coverage | 100% / 100% | 100% / 100% |
| Tests | 2, all passing | 4, all passing |
| MC/DC | 33% | 100% |
| Bug | Shipped | Fixed |

!!! tip "Don't suppress impossible gaps without investigating"
    When Condor asks for an input combination that can't happen, the cause is often a bug or a redundant condition.
    Use `// condor-ignore-nextline: <reason>` only when the logic really is intended.
    See [Suppressions](../guide/suppressions.md).
