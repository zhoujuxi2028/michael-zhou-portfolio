#include <cassert>
#include <cstddef>
#include <cstdint>

#include "gate_demo/counter.hpp"

int main()
{
    Counter counter(2U);

    bool ok = counter.add(10U);
    assert(ok);
    ok = counter.add(20U);
    assert(ok);
    ok = counter.add(30U);
    assert(!ok);

    assert(counter.size() == 2U);
    assert(counter.total() == 30U);
    return 0;
}
