/* rule: R-1-2-1 禁止循环体省略大括号 */
/* expect: clang-tidy readability-braces-around-statements */
int fixture_loop_missing_braces(int n);

int fixture_loop_missing_braces(int n)
{
    int sum = 0;
    for (int i = 0; i < n; i++)
        sum += i;
    return sum;
}
