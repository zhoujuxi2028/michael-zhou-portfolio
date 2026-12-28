#include "gate_demo/counter.hpp"

bool Counter::add(std::uint32_t value) noexcept
{
    if (size_ == capacity_) {
        return false;
    }
    total_ += value;
    ++size_;
    return true;
}

std::size_t Counter::size() const noexcept
{
    return size_;
}

std::uint32_t Counter::total() const noexcept
{
    return total_;
}
