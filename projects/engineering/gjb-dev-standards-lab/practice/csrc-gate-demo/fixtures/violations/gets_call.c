/* rule: R-1-6-18 禁止使用 gets 函数 */
/* expect: cppcheck getsCalled */
#include <stdio.h>

int fixture_gets_call(void);

int fixture_gets_call(void)
{
    char buffer[16];
    if (gets(buffer) == NULL) {
        return -1;
    }
    return (int)buffer[0];
}
