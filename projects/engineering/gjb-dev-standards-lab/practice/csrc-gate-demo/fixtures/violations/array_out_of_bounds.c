/* rule: R-1-6-8 禁止数组越界使用 */
/* expect: cppcheck arrayIndexOutOfBounds */
int fixture_array_out_of_bounds(void);

int fixture_array_out_of_bounds(void)
{
    int a[4] = {0, 1, 2, 3};
    return a[4];
}
