CC ?= cc
CFLAGS ?= -std=c11 -Wall -Wextra -Wconversion -Wshadow -Wundef \
          -Wformat=2 -Wcast-align -Wstrict-prototypes -Wpointer-arith \
          -Wfloat-equal -Wswitch-default \
          -Werror -pedantic
CPPFLAGS ?= -Iinclude
BUILD ?= build

.PHONY: all test check test-gate clean

all: $(BUILD)/test_ring_buffer $(BUILD)/gate_demo

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/ring_buffer.o: src/ring_buffer.c include/gate_demo/ring_buffer.h | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $< -o $@

$(BUILD)/test_ring_buffer: src/ring_buffer.c tests/test_ring_buffer.c | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ -o $@

$(BUILD)/gate_demo: src/main.c $(BUILD)/ring_buffer.o | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ -o $@

test: $(BUILD)/test_ring_buffer
	./$(BUILD)/test_ring_buffer

check: test
	./scripts/check.sh

test-gate:
	./scripts/test-gate.sh

clean:
	rm -rf $(BUILD)
