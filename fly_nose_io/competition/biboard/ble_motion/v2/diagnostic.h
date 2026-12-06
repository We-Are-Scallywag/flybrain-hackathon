#pragma once
#include "gate.h"
#include <math.h>
#include <stdint.h>

namespace motionlink {
enum ImuIssue : uint8_t {
    nonfinite = 1,
    tilt = 2,
    acceleration = 4,
    exceptionSet = 8,
    deliveryLate = 16,
    noSample = 32,
    stale = 64
};
enum LocalIssue : uint16_t {
    otherMode = 1,
    levelActive = 2,
    boardConfig = 4,
    noIcm = 8,
    stockException = 16,
    queueBusy = 32,
    pendingCommand = 64,
    activeToken = 128,
    notRest = 256,
    usbPending = 512,
    restIncomplete = 1024
};

inline bool railOK(int raw, bool low) {
    // Preserve the exact unrounded 7.0 V cutoff. Reject either ADC rail.
    return raw > 0 && raw < 4095 && raw * 1000 >= (7000 - 1900) * 515 && !low;
}
inline uint16_t age16(uint32_t t) {
    return t < 65535 ? uint16_t(t) : 65534;
}
inline int16_t angle100(float v) {
    return isfinite(v) && fabsf(v) <= 327.67f ? int16_t(lroundf(v * 100.f)) : INT16_MIN;
}
struct ImuReading {
    uint32_t at = 0;
    int16_t pitch = INT16_MIN, roll = INT16_MIN;
    uint16_t gravity = UINT16_MAX, delivery = UINT16_MAX, gap = UINT16_MAX;
    int8_t exception = 0;
    uint8_t flags = noSample;

    void update(uint32_t measured, uint32_t received, float p, float r, float g2, int ex) {
        gap = (flags & noSample) ? UINT16_MAX : age16(measured - at);
        at = measured;
        delivery = age16(received - measured);
        pitch = angle100(p);
        roll = angle100(r);
        gravity =
            isfinite(g2) && g2 >= 0 && g2 < 4294.7f ? uint16_t(lroundf(sqrtf(g2) * 1000.f)) : UINT16_MAX;
        exception = int8_t(ex);
        flags = 0;
        if (!isfinite(p) || !isfinite(r) || !isfinite(g2))
            flags |= nonfinite;
        if (fabsf(p) > 15 || fabsf(r) > 15)
            flags |= tilt;
        if (g2 < 7.5f * 7.5f || g2 > 12.5f * 12.5f)
            flags |= acceleration;
        if (ex)
            flags |= exceptionSet;
        if (delivery > 20)
            flags |= deliveryLate;
    }
};

struct Inputs {
    uint32_t railAt = 0;
    uint16_t adc = UINT16_MAX, minimum = UINT16_MAX, local = 0;
    bool low = false;
    ImuReading imu;
};

struct Trip {
    Phase phase = off;
    Outcome cause = none;
    uint8_t gait = 0;
    uint32_t at = 0;
    uint16_t railAge = UINT16_MAX, imuAge = UINT16_MAX, beatAge = UINT16_MAX, samples = 0;
    Inputs captured;
    void freeze(const Gate &g, const Inputs &in, Phase previous, uint32_t t) {
        if (cause != none || g.phase != fault)
            return;
        phase = previous;
        cause = g.outcome;
        gait = g.gait;
        at = t;
        captured = in;
        railAge = in.adc == UINT16_MAX ? UINT16_MAX : age16(t - in.railAt);
        imuAge = (in.imu.flags & noSample) ? UINT16_MAX : age16(t - in.imu.at);
        if (imuAge != UINT16_MAX && imuAge > freshMs)
            captured.imu.flags |= stale;
        beatAge = age16(t - g.beat);
        samples = age16(g.samples);
    }
    void encode(uint8_t *p, bool imuPage) const {
        auto put16 = [&](unsigned i, uint16_t v) {
            p[i] = uint8_t(v);
            p[i + 1] = uint8_t(v >> 8);
        };
        p[0] = 1;
        for (unsigned i = 0; i < 4; ++i)
            p[4 + i] = uint8_t(at >> (8 * i));
        if (imuPage) {
            auto &s = captured.imu;
            p[1] = s.flags;
            p[2] = captured.low;
            p[3] = uint8_t(s.exception);
            put16(8, s.pitch);
            put16(10, s.roll);
            put16(12, s.gravity);
            put16(14, s.gap);
            put16(16, s.delivery);
            put16(18, samples);
        } else {
            p[1] = phase;
            p[2] = cause;
            p[3] = gait;
            put16(8, captured.adc);
            put16(10, railAge);
            put16(12, captured.local);
            put16(14, imuAge);
            put16(16, beatAge);
            put16(18, captured.minimum);
        }
    }
};
} // namespace motionlink
