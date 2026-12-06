#pragma once
#include "diagnostic.h"

namespace motionlink {
// For the 2S B10 pack, the Petoi source uses 7.0 V low and 6.8 V no-battery.
// Return a passing ADC sample only after both independent confirmations pass.
template <class Read, class Pause>
int confirmRailSample(int first, bool stockLow, Read read, Pause pause) {
    if (stockLow || railOK(first, false) || first <= 0 || first >= 4095 ||
        first * 1000 < (6800 - 1900) * 515)
        return first;
    for (unsigned i = 0; i < 2; ++i) {
        pause();
        const int next = read();
        if (!railOK(next, false)) return next;
        if (i == 1) return next;
    }
    return first;
}
}
