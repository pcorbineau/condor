// Deliberately incomplete: the && decision has full MC/DC,
// single-condition decisions are measured (the default), so condor asks for a number that is not a multiple of 5.
#include <cstdio>

#include "fizzbuzz.hpp"

int main()
{
    int failures = 0;
    for (auto [n, want] : {std::pair{15, "FizzBuzz"}, {5, "Buzz"}, {3, "Fizz"}}) {
        if (fizzbuzz(n) != want) {
            std::fprintf(stderr, "FAILED: fizzbuzz(%d)\n", n);
            ++failures;
        }
    }
    return failures;
}
