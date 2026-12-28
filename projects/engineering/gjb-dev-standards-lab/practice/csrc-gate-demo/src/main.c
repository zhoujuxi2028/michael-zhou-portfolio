#include <stddef.h>
#include <stdint.h>

#include "gate_demo/ring_buffer.h"

int main(void)
{
    uint8_t storage[4] = {0U, 0U, 0U, 0U};
    rb_t rb;
    uint8_t value = 0U;

    if (!rb_init(&rb, storage, sizeof(storage))) {
        return 1;
    }
    if (!rb_push(&rb, 42U)) {
        return 2;
    }
    if (!rb_pop(&rb, &value)) {
        return 3;
    }
    if (value != 42U) {
        return 4;
    }
    if (rb_size(&rb) != 0U) {
        return 5;
    }
    return 0;
}
