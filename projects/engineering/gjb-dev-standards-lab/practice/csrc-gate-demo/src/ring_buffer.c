#include "gate_demo/ring_buffer.h"

bool rb_init(rb_t *rb, uint8_t *storage, size_t capacity)
{
    if ((rb == NULL) || (storage == NULL) || (capacity == 0U)) {
        return false;
    }

    rb->storage = storage;
    rb->capacity = capacity;
    rb->head = 0U;
    rb->tail = 0U;
    rb->size = 0U;
    return true;
}

bool rb_push(rb_t *rb, uint8_t value)
{
    if ((rb == NULL) || (rb->storage == NULL) || (rb->capacity == 0U)) {
        return false;
    }
    if (rb->size == rb->capacity) {
        return false;
    }

    rb->storage[rb->head] = value;
    rb->head = (rb->head + (size_t)1U) % rb->capacity;
    rb->size += (size_t)1U;
    return true;
}

bool rb_pop(rb_t *rb, uint8_t *value)
{
    if ((rb == NULL) || (value == NULL)) {
        return false;
    }
    if ((rb->storage == NULL) || (rb->capacity == 0U)) {
        return false;
    }
    if (rb->size == 0U) {
        return false;
    }

    *value = rb->storage[rb->tail];
    rb->tail = (rb->tail + (size_t)1U) % rb->capacity;
    rb->size -= (size_t)1U;
    return true;
}

size_t rb_size(const rb_t *rb)
{
    if (rb == NULL) {
        return 0U;
    }
    return rb->size;
}
