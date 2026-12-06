#pragma once
#include "fly_nose.h"
#include "interval.h"
#include <stdint.h>

namespace flynose {
// All times are milliseconds from the ESP monotonic clock, including windowEnd.
// Protected by the caller's critical section on the device.
class Gate {
    bool used = false, active = false, turned = false;
    int64_t sessionEnd = 0, validUntil = 0;
    int64_t pairUntil = 0, previousPairEnd = -1;
    unsigned pairedWindows = 0;
  public:
    bool arm(int64_t now) {
        if (used) return false;
        used = true;
        active = true;
        sessionEnd = now + 60000;
        return true;
    }
    bool running(int64_t now) const { return active && now < sessionEnd; }
    void stop() { active = false; validUntil = 0; }
    bool trailEligible(int64_t now) const {
        return running(now) && pairedWindows >= 2 && now < pairUntil;
    }
    bool publish(int64_t now, int64_t windowEnd, bool target, int64_t pairedReport = -1) {
        if (!running(now) || now < windowEnd || now >= windowEnd + intervalMs) {
            stop();
            return false;
        }
        // The next observation window must close AND finish computing by this time.
        validUntil = target ? windowEnd + 2 * intervalMs : 0;
        if (target && pairedReport >= 0 && pairedReport < windowEnd &&
            windowEnd - pairedReport <= 500) {
            pairedWindows = pairedWindows && windowEnd == previousPairEnd + intervalMs ? 2 : 1;
            previousPairEnd = windowEnd;
            // Limit the age of the neural result. The radio guard independently
            // checks four packets received during or after this computation.
            pairUntil = intervalMs == 500 ? pairedReport + 750 : windowEnd + intervalMs + 500;
        } else {
            pairedWindows = 0;
            pairUntil = 0;
        }
        return true;
    }
    Cue poll(int64_t now) {
        const bool wantTurn = running(now) && now < validUntil;
        if (wantTurn == turned) return Cue::unchanged;
        turned = wantTurn;
        return turned ? Cue::turn : Cue::center;
    }
};
}
