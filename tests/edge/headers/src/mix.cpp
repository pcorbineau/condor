#include "mix.hpp"

bool in_band(int v) { return IN_RANGE(v, 10, 20); }

std::function<bool(int, int)> make_check()
{
    return [](int a, int b) { return a > 0 && b > 0; };
}
