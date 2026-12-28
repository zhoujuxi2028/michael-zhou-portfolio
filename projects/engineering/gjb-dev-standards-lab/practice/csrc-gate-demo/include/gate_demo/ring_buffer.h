#ifndef GATE_DEMO_RING_BUFFER_H
#define GATE_DEMO_RING_BUFFER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t *storage;
    size_t capacity;
    size_t head;
    size_t tail;
    size_t size;
} rb_t;

/* 初始化：storage 由调用方提供，容量必须大于 0。 */
bool rb_init(rb_t *rb, uint8_t *storage, size_t capacity);

/* 入队：队列满返回 false。 */
bool rb_push(rb_t *rb, uint8_t value);

/* 出队：队列空返回 false。 */
bool rb_pop(rb_t *rb, uint8_t *value);

/* 当前元素个数；rb 为空指针时返回 0。 */
size_t rb_size(const rb_t *rb);

#endif
