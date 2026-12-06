#pragma once
#include "trail.h"

namespace flynose {
// Identity comes from the circuit on a complete window. Packet timing is
// checked independently so a moving receiver never coasts on an old window.
struct WalkEvidence {
    int64_t end = -1;
    unsigned wins = 0, nearWindows = 0;

    void observe(const fly::Window &w, const fly::Decision &d, int64_t epoch) {
        const int64_t absoluteEnd = epoch + w.end;
        const bool adjacent = end >= 0 && absoluteEnd == end + intervalMs;
        end = absoluteEnd;
        bool seen[2]{};
        for (unsigned i = 0; i < w.size; ++i) {
            const auto &p = w.raw[i];
            if (p.id < 2 && p.ms < w.end && w.end - p.ms <= 500) {
                seen[p.id] = true;
            }
        }
        const bool recognized = seen[0] && seen[1] &&
            d.counts[0] >= 2 && d.counts[1] >= 2 && d.selected == fly::Selection::target &&
            d.scores[0] >= .5 && d.scores[0] > d.scores[1];
        wins = recognized ? (adjacent && wins ? 2 : 1) : 0;
        nearWindows = recognized && d.levels[0] >= nearRssiDbm ?
            (adjacent && nearWindows ? 2 : 1) : 0;
    }
    bool current(int64_t now) const {
        return wins >= 2 && now >= end && now < end + 2 * intervalMs;
    }
};
}
