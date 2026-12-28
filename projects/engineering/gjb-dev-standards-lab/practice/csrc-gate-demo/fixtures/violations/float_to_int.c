/* rule: R-1-10-1 禁止浮点数变量赋给整型变量（未经强制转换） */
/* expect: compiler conversion */
int fixture_float_to_int(double d);

int fixture_float_to_int(double d)
{
    int i = d;
    return i;
}
