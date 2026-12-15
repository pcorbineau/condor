#include "mix.hpp"

static_assert(both(true, true), "compile-time use is not runtime coverage");

int main()
{
    int bad = 0;
    bad += !clamp_ok(5, 0, 10);
    bad += !clamp_ok(5.0, 0.0, 10.0);
    bad += clamp_ok(-1.0, 0.0, 10.0);
    volatile bool t = true;
    bad += !both(t, t);
    bad += !either(t, false);
    Gate g;
    bad += g.pass(true);
    bad += !in_band(15);
    bad += !make_check()(1, 1);
    return bad;
}
