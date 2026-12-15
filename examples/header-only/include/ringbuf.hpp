#pragma once

#include <array>
#include <cstddef>

namespace rb {

// Fixed-capacity FIFO. push() fails when full unless overwrite is enabled.
template <typename T, std::size_t N>
class RingBuffer {
public:
    explicit RingBuffer(bool overwrite = false) : overwrite_(overwrite) {}

    bool push(const T& value)
    {
        if (full() && !overwrite_) {
            return false;
        }
        if (full()) {
            tail_ = (tail_ + 1) % N;
            --size_;
        }
        data_[head_] = value;
        head_ = (head_ + 1) % N;
        ++size_;
        return true;
    }

    bool pop(T& out)
    {
        if (size_ == 0) {
            return false;
        }
        out = data_[tail_];
        tail_ = (tail_ + 1) % N;
        --size_;
        return true;
    }

    bool full() const { return size_ == N; }

private:
    std::array<T, N> data_{};
    std::size_t head_ = 0;
    std::size_t tail_ = 0;
    std::size_t size_ = 0;
    bool overwrite_;
};

} // namespace rb
