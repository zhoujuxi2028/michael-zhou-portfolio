/* rule: R-1-3-5 禁止使用或释放未分配或已释放的指针 */
/* expect: clang-tidy clang-analyzer-unix.Malloc */
/* expect: cppcheck deallocret */
#include <stdlib.h>

int fixture_use_after_free(void);

int fixture_use_after_free(void)
{
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return -1;
    }
    *p = 1;
    free(p);
    return *p;
}
