/* rule: R-1-6-12 禁止零除 */
/* expect: cppcheck zerodiv */
#include <stdint.h>

int32_t fixture_zero_division(void);

int32_t fixture_zero_division(void)
{
    int32_t divisor = 0;
    int32_t value = 10;
    return value / divisor;
}
