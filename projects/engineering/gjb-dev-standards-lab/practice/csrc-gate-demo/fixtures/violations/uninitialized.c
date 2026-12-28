/* rule: R-1-11-1 禁止使用未初始化变量 */
/* expect: compiler uninitialized */
/* expect: cppcheck uninitvar */
int fixture_uninitialized(void);

int fixture_uninitialized(void)
{
    int x;
    return x + 1;
}
