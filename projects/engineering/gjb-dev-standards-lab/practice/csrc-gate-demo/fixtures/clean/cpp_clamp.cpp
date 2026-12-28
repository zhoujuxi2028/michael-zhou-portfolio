// C++ 正向样例：门禁对干净的 C++ 代码必须通过
#include <cmath>

namespace gate_demo {

bool nearly_equal(double a, double b, double eps)
{
    return std::fabs(a - b) <= eps;
}

int clamp(int v, int lo, int hi)
{
    if (v < lo) {
        return lo;
    }
    if (v > hi) {
        return hi;
    }
    return v;
}

}  // namespace gate_demo
