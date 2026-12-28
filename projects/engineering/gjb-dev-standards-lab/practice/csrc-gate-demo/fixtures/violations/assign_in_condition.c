/* rule: R-1-6-3 禁止将赋值语句作为逻辑表达式 */
/* expect: compiler parentheses */
int fixture_assign_in_condition(int x, int y);

int fixture_assign_in_condition(int x, int y)
{
    if (x = y) {
        return 1;
    }
    return 0;
}
