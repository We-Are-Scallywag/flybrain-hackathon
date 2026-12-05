#pragma once
#include "window.h"

namespace flynose {
// Foreground paired-beacon trial settings, fixed before the bench experiment.
// RSSI is a proximity heuristic. It does not establish distance or direction.
#ifndef FLY_NOSE_TRAIL_NEAR_DBM
#define FLY_NOSE_TRAIL_NEAR_DBM -55
#endif
constexpr double nearRssiDbm = FLY_NOSE_TRAIL_NEAR_DBM;
static_assert(nearRssiDbm > -127 && nearRssiDbm < 0, "unusable near RSSI cutoff");

inline int64_t pairedReportMs(const fly::Window &w, const fly::Decision &d, int64_t epochMs) {
    if (d.selected != fly::Selection::target || d.scores[0] < .5 ||
        d.scores[0] <= d.scores[1] || d.counts[0] < 2 || d.counts[1] < 2 ||
        d.levels[0] >= nearRssiDbm || d.levels[0] - d.levels[1] < 4.) return -1;
    int64_t last[2] = {-1, -1};
    for (unsigned i = 0; i < w.size; ++i) {
        const auto &p = w.raw[i];
        if (p.id > 1 || p.ms >= w.end || w.end - p.ms > fly::windowMs) return -1;
        last[p.id] = p.ms;
    }
    if (last[0] < 0 || last[1] < 0) return -1;
    return epochMs + std::min(last[0], last[1]);
}
}
