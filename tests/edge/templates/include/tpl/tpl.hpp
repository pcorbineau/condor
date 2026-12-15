#pragma once

template <typename T>
bool in_range(T v, T lo, T hi) { return v >= lo && v <= hi; }

template <typename T>
bool never_used(T a, T b) { return a > 0 || b > 0; }

template <typename T>
T twice(T x) { return 2 * x; }

template <class T>
struct Box {
    T v;
    explicit Box(T x) : v{x} {}
    bool ok() const { return v > 0 && v < 9; }
    bool bad() const { return v < 0 || v > 9; }
    bool out_of_line() const;
    template <class U>
    bool same(U u) const;
};

template <class T>
bool Box<T>::out_of_line() const { return v == 0 || v == 1; }

template <class T>
template <class U>
bool Box<T>::same(U u) const { return v == u && u != 0; }

// condor-ignore-nextline: generic helper kept for API compatibility
template <typename T>
bool ignored(T a, T b) { return a && b; }

// condor-ignore-begin: legacy API, covered by system tests
template <typename T>
bool legacy_any(T a, T b) { return a || !b; }

template <typename T>
bool legacy_all(T a, T b) { return !a && b; }
// condor-ignore-end

inline auto positive = [](auto x) { return x > 0 && x < 100; };
