/* rule: R-1-4-6 禁止 switch 省略 default */
/* expect: compiler switch-default */
int fixture_switch_no_default(int code);

int fixture_switch_no_default(int code)
{
    int r = 0;
    switch (code) {
    case 1:
        r = 10;
        break;
    case 2:
        r = 20;
        break;
    }
    return r;
}
