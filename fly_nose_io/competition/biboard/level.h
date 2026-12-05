// The ICM task publishes a snapshot after the stock exception check. All fields
// come from that single task and fusion update. Serial I/O stays on the main task.
#pragma once
#include <Arduino.h>

namespace levelcheck {
struct Sample {
    uint32_t ms;
    float pitch, roll, ax, ay, az;
    int exception;
};
static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
static Sample rows[16];
static bool collecting = false;
static bool fresh = false; // owned by the ICM task
static unsigned head, count, drops, emitted;
static uint32_t started;

static bool active() {
    portENTER_CRITICAL(&lock);
    bool result = collecting;
    portEXIT_CRITICAL(&lock);
    return result;
}
static void begin() {
    started = millis();
    portENTER_CRITICAL(&lock);
    head = count = drops = emitted = 0;
    collecting = true;
    portEXIT_CRITICAL(&lock);
    Serial.println("FN level start");
}
static void record(uint32_t ms, float pitch, float roll, const float *xyz, int exception) {
    portENTER_CRITICAL(&lock);
    if (collecting && ms - started < 4000) {
        if (count == 16) ++drops;
        else {
            rows[(head + count++) % 16] = {ms, pitch, roll, xyz[0], xyz[1], xyz[2], exception};
        }
    }
    portEXIT_CRITICAL(&lock);
}
static void tick() {
    Sample row{};
    bool has, finished = false;
    portENTER_CRITICAL(&lock);
    has = count != 0;
    if (has) {
        row = rows[head];
        head = (head + 1) % 16;
        --count;
    } else if (millis() - started >= 4000) {
        collecting = false;
        finished = true;
    }
    portEXIT_CRITICAL(&lock);
    if (has) {
        Serial.printf("FN level ms=%u pitch=%.2f roll=%.2f ax=%.2f ay=%.2f az=%.2f imu=%d\n",
                      row.ms, row.pitch, row.roll, row.ax, row.ay, row.az, row.exception);
        ++emitted;
    } else if (finished) Serial.printf("FN level end samples=%u drops=%u\n", emitted, drops);
    else delay(1);
}
}
