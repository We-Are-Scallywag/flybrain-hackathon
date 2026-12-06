#pragma once
#include <stdint.h>

namespace standtrace {
struct Sample {
    uint32_t ms;
    int16_t pitch100, roll100;
    uint16_t acceleration1000;
    uint8_t flags;
};

// Access under the same lock as the IMU publisher. One capture per boot.
class Trace {
public:
    static constexpr unsigned before = 16, after = 32, capacity = before + 1 + after;
    void record(Sample s, uint8_t cause) {
        if (marked && following == after) return;
        rows[head] = s;
        head = (head + 1) % capacity;
        if (marked) { ++following; return; }
        if (cause) {
            marked = true;
            trigger = cause;
            return;
        }
        if (history < before) ++history;
    }
    bool take(Sample &s, int &relative, uint8_t &cause) {
        if (!marked || following != after || emitted == history + 1 + after) return false;
        const unsigned first = (head + capacity - history - 1 - after) % capacity;
        s = rows[(first + emitted) % capacity];
        relative = int(emitted++) - int(history);
        cause = trigger;
        return true;
    }
private:
    Sample rows[capacity]{};
    unsigned head = 0, history = 0, following = 0, emitted = 0;
    bool marked = false;
    uint8_t trigger = 0;
};
}
