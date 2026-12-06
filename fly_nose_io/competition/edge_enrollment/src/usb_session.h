#pragma once
#include "pair.h"
#include <Arduino.h>
#include <mbedtls/sha256.h>

#if !ARDUINO_USB_CDC_ON_BOOT || ARDUINO_USB_MODE != 1
#error "This enrollment requires the XIAO ESP32-S3 hardware USB CDC serial endpoint"
#endif

namespace enrollment {
// RAM only. No scan, radio callback, LED intent or inference before waitForUsb returns.
static usbpair::Pair pair;
static const char *const target = pair.target.text;
static const char *const decoy = pair.decoy.text;
static const uint8_t *const targetChannels = pair.targetChannels;
static const uint8_t *const decoyChannels = pair.decoyChannels;

inline bool sha256(const uint8_t *data, size_t size, uint8_t *out) {
    return mbedtls_sha256_ret(data, size, out, 0) == 0;
}

inline void waitForUsb() {
    usbpair::Reader reader;
    uint32_t nextReady = millis();
    for (;;) {
        if (int32_t(millis() - nextReady) >= 0) {
            if (Serial)
                Serial.println("FLYNOSE USB-ENROLL/1 READY");
            nextReady = millis() + 500;
        }
        while (Serial.available()) {
            int c = Serial.read();
            if (c < 0)
                break;
            const auto status = reader.push(uint8_t(c), sha256, pair);
            if (status == usbpair::Status::rejected) {
                Serial.println("FLYNOSE USB-ENROLL/1 REJECTED");
            } else if (status == usbpair::Status::accepted) {
                Serial.printf("FLYNOSE USB-ENROLL/1 ACCEPTED %s %s %u,%u,%u %u,%u,%u\n", target,
                              decoy, targetChannels[0], targetChannels[1], targetChannels[2],
                              decoyChannels[0], decoyChannels[1], decoyChannels[2]);
                return;
            }
        }
        delay(2);
    }
}
} // namespace enrollment
