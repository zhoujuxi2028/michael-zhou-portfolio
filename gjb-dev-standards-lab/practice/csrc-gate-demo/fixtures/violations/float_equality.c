/* rule: R-1-12-3 禁止浮点数相等比较 */
/* expect: compiler float-equal */
int fixture_float_equality(double a, double b);

int fixture_float_equality(double a, double b)
{
    if (a == b) {
        return 1;
    }
    return 0;
}
