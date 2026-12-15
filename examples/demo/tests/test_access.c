/* Deliberately incomplete: run `cmake --build <build> --target condor`
 * and add the test cases condor asks for. */
#include <stdio.h>

#include "access.h"

static int failures = 0;

#define CHECK(expr)                                                  \
    do {                                                             \
        if (!(expr)) {                                               \
            fprintf(stderr, "%s:%d: CHECK(%s) failed\n", __FILE__,   \
                    __LINE__, #expr);                                \
            failures++;                                              \
        }                                                            \
    } while (0)

int main(void)
{
    user_ctx admin = {.is_admin = true};
    user_ctx guest = {0};

    CHECK(can_edit(&admin));
    CHECK(!can_edit(&guest));

    CHECK(password_ok(16, false, false));
    CHECK(!password_ok(4, true, true));

    return failures ? 1 : 0;
}
