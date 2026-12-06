#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "gate_demo/ring_buffer.h"

int main(void)
{
    uint8_t storage[3] = {0U, 0U, 0U};
    rb_t rb = {0};
    uint8_t value = 0U;

    bool ok = rb_init(&rb, storage, sizeof(storage));
    assert(ok);
    assert(rb_size(&rb) == 0U);

    ok = rb_pop(&rb, &value);
    assert(!ok);

    ok = rb_push(&rb, 1U);
    assert(ok);
    ok = rb_push(&rb, 2U);
    assert(ok);
    ok = rb_push(&rb, 3U);
    assert(ok);
    ok = rb_push(&rb, 4U);
    assert(!ok);
    assert(rb_size(&rb) == 3U);

    for (size_t index = 1U; index <= 3U; ++index) {
        ok = rb_pop(&rb, &value);
        assert(ok);
        assert(value == index);
    }

    ok = rb_pop(&rb, &value);
    assert(!ok);
    assert(rb_size(&rb) == 0U);

    /* 回绕：再写入 2 个元素，验证 head/tail 回绕后仍正确 */
    ok = rb_push(&rb, 7U);
    assert(ok);
    ok = rb_push(&rb, 8U);
    assert(ok);
    ok = rb_pop(&rb, &value);
    assert(ok);
    assert(value == 7U);
    ok = rb_push(&rb, 9U);
    assert(ok);
    ok = rb_pop(&rb, &value);
    assert(ok);
    assert(value == 8U);
    ok = rb_pop(&rb, &value);
    assert(ok);
    assert(value == 9U);

    rb_t invalid = {0};
    ok = rb_init(&invalid, NULL, 0U);
    assert(!ok);
    ok = rb_push(&invalid, 1U);
    assert(!ok);
    ok = rb_pop(&invalid, NULL);
    assert(!ok);
    assert(rb_size(NULL) == 0U);
    return 0;
}
