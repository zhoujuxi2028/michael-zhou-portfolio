#ifndef GATE_DEMO_COUNTER_HPP
#define GATE_DEMO_COUNTER_HPP

#include <cstddef>
#include <cstdint>

/* 最小 C++ 样例：容量受限的计数器（RAII/封装，无动态内存）。 */
class Counter final {
public:
    explicit Counter(std::size_t capacity) noexcept : capacity_(capacity) {}

    bool add(std::uint32_t value) noexcept;
    std::size_t size() const noexcept;
    std::uint32_t total() const noexcept;

private:
    std::size_t capacity_;
    std::size_t size_ = 0U;
    std::uint32_t total_ = 0U;
};

#endif
