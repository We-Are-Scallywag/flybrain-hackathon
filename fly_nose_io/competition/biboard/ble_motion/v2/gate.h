#pragma once
#include <stdint.h>

// All times use one receiver's monotonic millisecond counter.
namespace motionlink {
enum Phase : uint8_t {
    off,
    claiming,
    rest,
    leveling,
    qualified,
    standing,
    ready,
    waitingTarget,
    pulse,
    done,
    fault
};
enum Outcome : uint8_t {
    none,
    local_interlock,
    sensor,
    power,
    lost_heartbeat,
    session_timeout,
    stand_timeout,
    pulse_complete,
    stopped,
    radio
};
constexpr uint32_t beatMs = 450, maxSessionMs = 20000, pulseMs = 200, standMs = 250, freshMs = 200;

constexpr uint32_t softStandMs = 4000, walkMs = 6000;
inline bool needsTarget(uint8_t op) {
    return op == 11 || op == 12;
}

struct Gate {
    Phase phase = off;
    Outcome outcome = none;
    uint32_t epoch = 0, begun = 0, beat = 0, phaseAt = 0, lastSample = 0, firstGood = 0;
    unsigned samples = 0;
    bool haveSample = false, sampleOK = false;
    uint8_t gait = 0;
    bool softStand = false;

    bool owns() const { return phase != off; }
    bool working() const { return phase >= claiming && phase <= pulse; }
    void invalidate() {
        ++epoch;
        phase = off;
        outcome = stopped;
        haveSample = false;
        samples = 0;
    }
    void fail(Outcome why) {
        phase = fault;
        outcome = why;
    }
    void enter(Phase next, uint32_t t) {
        phase = next;
        phaseAt = t;
    }
    void advance(uint32_t t) {
        if (!working())
            return;
        if (t - beat >= beatMs)
            fail(lost_heartbeat);
        else if (t - begun >= maxSessionMs)
            fail(session_timeout);
        else if (phase >= leveling && (!haveSample || !sampleOK || t - lastSample > freshMs))
            fail(sensor);
        else if (phase == standing && t - phaseAt >= (softStand ? softStandMs : standMs))
            fail(stand_timeout);
        else if (phase == pulse && t - phaseAt >= (gait == 12 ? walkMs : pulseMs)) {
            enter(done, t);
            outcome = pulse_complete;
        }
    }
    void observe(uint32_t t, bool valid) {
        // Check the preceding gap before replacing the old sample's timestamp.
        advance(t);
        haveSample = true;
        lastSample = t;
        sampleOK = valid;
        if (phase >= leveling && phase <= pulse && !valid)
            fail(sensor);
        if (phase == leveling && valid) {
            if (++samples == 1)
                firstGood = t;
            if (samples >= 40 && t - firstGood >= 4000)
                enter(qualified, t);
        }
    }
    bool submit(uint8_t op, uint32_t t) {
        advance(t);
        if (op == 3 && phase == off) {
            ++epoch;
            begun = beat = t;
            gait = 0;
            softStand = false;
            outcome = none;
            enter(claiming, t);
        } else if (op == 6 && working()) {
            beat = t;
        } else if (op == 4 && phase == rest && haveSample && sampleOK && t - lastSample <= freshMs) {
            samples = 0;
            enter(leveling, t);
        } else if ((op == 5 || op == 13) && phase == qualified) {
            softStand = op == 13;
            enter(standing, t);
        } else if ((op == 11 || (op == 12 && softStand)) && phase == ready) {
            gait = op;
            enter(waitingTarget, t);
        } else if (op >= 7 && op <= 10 && phase == ready) {
            gait = op;
            enter(pulse, t);
        } else
            return false;
        return true;
    }
    void targetConfirmed(uint32_t t) {
        advance(t);
        if (phase == waitingTarget)
            enter(pulse, t);
    }
    void restConfirmed(uint32_t t) {
        advance(t);
        if (phase == claiming)
            enter(rest, t);
    }
    void standConfirmed(uint32_t t) {
        advance(t);
        if (phase == standing)
            enter(ready, t);
    }
};

inline unsigned gaitColumn(uint8_t op, unsigned j) {
    return op == 10 ? j ^ 1U : j;
}
} // namespace motionlink
