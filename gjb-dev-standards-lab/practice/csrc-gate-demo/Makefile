CC ?= cc
CXX ?= c++
CFLAGS ?= -std=c11 -Wall -Wextra -Wconversion -Wshadow -Wundef \
          -Wformat=2 -Wcast-align -Wstrict-prototypes -Wpointer-arith \
          -Wfloat-equal -Wswitch-default \
          -Werror -pedantic
CXXFLAGS ?= -std=c++17 -Wall -Wextra -Wconversion -Wshadow -Wundef \
            -Wformat=2 -Wcast-align -Wpointer-arith \
            -Wfloat-equal -Wswitch-default \
            -Werror -pedantic
CPPFLAGS ?= -Iinclude
BUILD ?= build

.PHONY: all test check test-gate clean

all: $(BUILD)/test_ring_buffer $(BUILD)/gate_demo $(BUILD)/test_counter $(BUILD)/gate_demo_cpp

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/ring_buffer.o: src/ring_buffer.c include/gate_demo/ring_buffer.h | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $< -o $@

$(BUILD)/test_ring_buffer: src/ring_buffer.c tests/test_ring_buffer.c | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ -o $@

$(BUILD)/gate_demo: src/main.c $(BUILD)/ring_buffer.o | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ -o $@

$(BUILD)/test_counter: src/counter.cpp tests/test_counter.cpp include/gate_demo/counter.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) src/counter.cpp tests/test_counter.cpp -o $@

$(BUILD)/gate_demo_cpp: src/counter.cpp src/main.cpp include/gate_demo/counter.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) src/counter.cpp src/main.cpp -o $@

test: $(BUILD)/test_ring_buffer $(BUILD)/test_counter
	./$(BUILD)/test_ring_buffer
	./$(BUILD)/test_counter

check: test
	./scripts/check.sh

test-gate:
	./scripts/test-gate.sh

clean:
	rm -rf $(BUILD)
