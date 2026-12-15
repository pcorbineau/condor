# Quickstart

## 1. Try the demo

The Condor repository includes a small demo project, `examples/demo`. It's a C library called `access`, with
`can_edit()` and `password_ok()`, and its tests are deliberately incomplete.

```sh
cd examples/demo
cmake --preset mcdc          # Clang, build dir build-mcdc (use mcdc-gcc for GCC)
cmake --build --preset mcdc  # or --preset mcdc-check for the CI gate
```

--8<-- "snippets/terminal/quickstart-demo.html"

How to read it:

- The legend under the source line names each condition: `C1`, `C2`, ...
- `#1`, `#2` rows are the inputs your tests already used, followed by the tests that ran them.
- `+ C3` rows are the **tests to add**: the inputs to use and the expected outcome. Each also names the row it pairs with
  (`pairs with #1`, or another suggested test such as `pairs with + C3`) to show that the condition matters.
- `-` means the condition isn't evaluated because of short-circuiting, so its value doesn't matter.

## 2. Close the gaps (red → green)

Add the three `+` rows of the first decision as tests to `main()` in `examples/demo/tests/test_access.c`:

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

include(FetchContent)
FetchContent_Declare(condor
  GIT_REPOSITORY https://github.com/pcorbineau/condor.git
  GIT_TAG        main          # pin a release tag once available
  GIT_SHALLOW    TRUE)
FetchContent_MakeAvailable(condor)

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
