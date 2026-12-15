#pragma once

inline bool in_range(int v, int lo, int hi) { return v >= lo and v <= hi; }

inline int clamp_low(int x) {
    if (x < 0) {
        return 0;
    }
    return x;
}

inline int twice(int x) { return 2 * x; }
