/* rule: R-1-2-2 禁止 if、else if、else 省略大括号 */
/* expect: clang-tidy readability-braces-around-statements */
int fixture_missing_braces(int x);

int fixture_missing_braces(int x)
{
    if (x > 0)
        return 1;
    return 0;
}
