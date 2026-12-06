#pragma once

#include <algorithm>
#include <cstdint>

// Input ordering is robot-relative at the original centre pose. Every row is a
// dwell at a distinct, measured antenna position with the same height and yaw.
// The caller validates pose, enrolled UUID, circuit decision and packet age.
namespace four_site {
constexpr int16_t missing = INT16_MIN;
constexpr int no_direction = -1;
constexpr int windows = 12;
constexpr int half = windows / 2;

inline bool median4(const int16_t* values, int& result) {
    int16_t sorted[half];
    int n = 0;
    for (int i = 0; i < half; ++i) {
        if (values[i] >= -252 && values[i] < 0)
            sorted[n++] = values[i];
    }
    if (n < half / 2) return false;
    std::sort(sorted, sorted + n);
    // The input is in half-dBm. Sum the two middle values for quarter-dBm.
    result = sorted[(n-1)/2] + sorted[n/2];
    return true;
}

inline int choose(const int16_t (&target_rssi2)[4][windows]) {
    int best = no_direction;
    int best_gain4 = 0;
    for (int axis = 0; axis < 2; ++axis) {
        int gain4[2];
        bool available = true;
        for (int t = 0; t < 2; ++t) {
            int pos4 = 0, neg4 = 0;
            if (!median4(target_rssi2[axis] + t * half, pos4) ||
                !median4(target_rssi2[axis + 2] + t * half, neg4)) {
                available = false;
                break;
            }
            gain4[t] = pos4 - neg4;
        }
        if (!available) continue;
        // Both disjoint halves must show at least 3 dB in the same direction.
        // The reference policy breaks an equal axis margin in favour of forward/back.
        const bool positive = gain4[0] > 0;
        const int margin4 = positive ? std::min(gain4[0], gain4[1])
                                     : std::min(-gain4[0], -gain4[1]);
        if (margin4 >= 12 && margin4 > best_gain4) {
            best = positive ? axis : axis + 2;
            best_gain4 = margin4;
        }
    }
    return best;
}
}  // namespace four_site
