#include "gate_demo/counter.hpp"

int main()
{
    Counter counter(4U);
    bool ok = counter.add(1U);
    if (!ok) {
        return 1;
    }
    if (counter.total() != 1U) {
        return 2;
    }
    return 0;
}
