#pragma once
// A dedicated ESP32-S3 bench image. It runs a synthetic window through the
// production Responder without starting the BLE stack or driving the indicator.
#include "usb_session.h"
#include "window.h"
#include <esp_timer.h>

namespace {
fly::Responder timingResponder;
fly::Window timingWindow;
}

void setup() {
    Serial.begin(115200);
    enrollment::waitForUsb();
    if (!timingResponder.selfTest()) {
        Serial.println("FLYNOSE_TIMING SELF_TEST_FAILED");
        return;
    }
    for (unsigned sample = 0; sample < 5; ++sample) {
        const int8_t target[] = {-60, -65, -75, -55, -68};
        const int8_t decoy[] = {-60, -65, -50, -82, -66};
        timingWindow.raw[0] = {100, 0, target[sample]};
        timingWindow.raw[1] = {100, 1, decoy[sample]};
        timingWindow.size = sample == 0 ? 1 : 2;
        const int64_t started = esp_timer_get_time();
        const auto decision = timingResponder.evaluate(timingWindow, enrollment::targetChannels,
                                                        enrollment::decoyChannels);
        const int64_t elapsed = esp_timer_get_time() - started;
        Serial.printf("FLYNOSE_TIMING %u %d %d %u %u %lld %.6f %.6f\n", sample, target[sample],
                      decoy[sample], timingWindow.size, static_cast<unsigned>(decision.selected),
                      static_cast<long long>(elapsed), decision.scores[0], decision.scores[1]);
    }
    Serial.println("FLYNOSE_TIMING DONE");
}

void loop() { delay(100); }
