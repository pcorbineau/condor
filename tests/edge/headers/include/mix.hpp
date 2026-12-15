#pragma once
#include <functional>

#define IN_RANGE(x, lo, hi) ((x) >= (lo) && (x) <= (hi))

template <typename T>
bool clamp_ok(T v, T lo, T hi) { return v >= lo && v <= hi; }

template <typename T>
bool never_used(T a, T b) { return a > 0 || b > 0; }

constexpr bool both(bool a, bool b) { return a && b; }

inline bool either(bool a, bool b) { return a || b; }

struct Gate {
    bool open = false;
    bool armed = false;
    bool pass(bool badge) const { return open || (armed && badge); }
};

bool in_band(int v);
std::function<bool(int, int)> make_check();
