#pragma once

constexpr int magnitude(int x) noexcept {
    if (x > 0) {
        return x;
    }
    return -x;
}
