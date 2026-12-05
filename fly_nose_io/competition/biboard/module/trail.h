#pragma once
#include "interval.h"
#include "window.h"

namespace flynose {
// Foreground paired-beacon trial settings, fixed before the bench experiment.
// RSSI is a proximity heuristic. It does not establish distance or direction.
#ifndef FLY_NOSE_TRAIL_NEAR_DBM
#define FLY_NOSE_TRAIL_NEAR_DBM -55
#endif
constexpr double nearRssiDbm = FLY_NOSE_TRAIL_NEAR_DBM;
static_assert(nearRssiDbm > -127 && nearRssiDbm < 0, "unusable near RSSI cutoff");

static_assert(fly::windowMs == intervalMs, "window reducer and gate configuration differ");

class FreshPair {
    struct Sample { int64_t ms = -1; int rssi = 0; };
    Sample samples[2][2];
  public:
    void push(unsigned role, int64_t ms, int rssi) {
        samples[role][0] = samples[role][1];
        samples[role][1].ms = ms;
        samples[role][1].rssi = rssi;
    }
    bool eligible(int64_t now) const {
        if (samples[0][0].ms < 0 || samples[1][0].ms < 0 ||
            now - samples[0][0].ms >= 750 || now - samples[1][0].ms >= 750) return false;
        const double target = .5 * (samples[0][0].rssi + samples[0][1].rssi);
        const double decoy = .5 * (samples[1][0].rssi + samples[1][1].rssi);
        return target < nearRssiDbm && target - decoy >= 4.;
    }
};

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
