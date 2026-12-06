// rule: R-1-12-3 禁止浮点数相等比较（C++ 样例）
// expect: compiler float-equal
bool fixture_cpp_float_equality(double a, double b);

bool fixture_cpp_float_equality(double a, double b)
{
    return a == b;
}
