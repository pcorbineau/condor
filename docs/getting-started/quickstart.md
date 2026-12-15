# Quickstart

## 1. Try the demo

The Condor repository includes a small demo project, `examples/demo`. It's a C library called `access`, with
`can_edit()` and `password_ok()`, and its tests are deliberately incomplete.

```sh
cd examples/demo
cmake --preset mcdc          # Clang, build dir build-mcdc (use mcdc-gcc for GCC)
cmake --build --preset mcdc  # or --preset mcdc-check for the CI gate
```

```text
condor - MC/DC report (Clang 22.1.2)

src/access.c:5:9  partial  1/4 conditions
      5 |     if (!u->locked && (u->is_admin || (u->is_owner && u->has_share))) {
  Tested vectors (2, MC/DC needs at least 5):
     #  !u->locked  C2  C3  C4  -> result  tests
     1  T           F   F   -   -> false   test_access
     2  T           T   -   -   -> true    test_access
  Reached by: test_access
  Missing:
    • C1 `!u->locked`: add test with !u->locked=F, u->is_admin=-, u->is_owner=-, u->has_share=- -> false  (pairs with existing test_access: !u->locked=T, u->is_admin=T, u->is_owner=-, u->has_share=- -> true)
    • C3 `u->is_owner`: add test with !u->locked=T, u->is_admin=F, u->is_owner=T, u->has_share=T -> true  (pairs with existing test_access: !u->locked=T, u->is_admin=F, u->is_owner=F, u->has_share=- -> false)
    • C4 `u->has_share`: add test with !u->locked=T, u->is_admin=F, u->is_owner=T, u->has_share=F -> false  (pairs with suggested test: !u->locked=T, u->is_admin=F, u->is_owner=T, u->has_share=T -> true)

File          Decisions  Conditions    MC/DC
src/access.c        0/2         2/8   25.00%
TOTAL               0/2         2/8   25.00%
FAIL: 25.00% (threshold 100%)
```

How to read it:

- `-` means the condition wasn't evaluated, because of short-circuiting. Its value doesn't matter.
- Column headers show the condition text when it's 10 characters or shorter. Otherwise they show the condition's id (`C2`, ...).
- Each **Missing** line gives the test to write: the inputs and the expected result. It also names the existing test (or another
  suggested test) that the new one pairs with to show the condition matters.

## 2. Close the gaps (red → green)

Add the three suggested tests to `main()` in `examples/demo/tests/test_access.c`:

```c
/* C1: a locked user can't edit */
user_ctx locked = { .locked = true, .is_admin = true };
CHECK(!can_edit(&locked));
/* C3 + C4: an owner can edit only when the item is shared */
user_ctx owner_shared = { .is_owner = true, .has_share = true };
CHECK(can_edit(&owner_shared));
user_ctx owner_private = { .is_owner = true, .has_share = false };
CHECK(!can_edit(&owner_private));
```

!!! note
    For C1, the other conditions are `-` (any value), so you can choose them freely.

Run `cmake --build --preset mcdc` again. That decision is now `covered`. Next, fix the
`password_ok()` gaps the same way until the report shows `PASS`.

## 3. Add Condor to your own project

```cmake title="CMakeLists.txt"
cmake_minimum_required(VERSION 3.20)
project(myproj C)
enable_testing()

list(APPEND CMAKE_MODULE_PATH /path/to/condor/cmake)
include(Condor)
condor_setup()                       # must be called after project()

add_library(mylib src/mylib.c)
condor_instrument(mylib)             # measure MC/DC for this library only

add_executable(test_mylib tests/test_mylib.c)
target_link_libraries(test_mylib PRIVATE mylib)
condor_add_test(test_mylib)          # replaces add_test(...)
```

```sh
cmake -S . -B build-mcdc -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DCONDOR_ENABLE=ON
cmake --build build-mcdc --target condor
```

!!! info "Off by default"
    Condor does nothing unless you configure with `-DCONDOR_ENABLE=ON`. When it's off, `condor_add_test` acts like a plain
    `add_test`, so your normal builds don't change. Use a separate build directory for MC/DC builds.

## Next steps

- Learn the [MC/DC-driven workflow](../guide/mcdc-driven-development.md), including how to use it with AI agents.
- Gate your CI with [`condor-check`](../guide/ci.md).
- Learn the [concepts](../concepts/mcdc.md) behind the output.
