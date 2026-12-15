// Deliberately incomplete: condor asks for the missing push() cases.
#include <cstdio>

#include "ringbuf.hpp"

static int failures = 0;

static void check(bool ok, const char* what)
{
    // This decision lives in the test, not in the library: condor ignores it.
    if (!ok && what != nullptr) {
        std::fprintf(stderr, "FAILED: %s\n", what);
        ++failures;
    }
}

int main()
{
    rb::RingBuffer<int, 2> buf;
    int v = 0;

    check(buf.push(1), "push into empty buffer");
    check(buf.pop(v) && v == 1, "pop returns pushed value");
    check(!buf.pop(v), "pop from empty buffer fails");

    return failures ? 1 : 0;
}
