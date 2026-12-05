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

enum class Radio { valid, loss, near, decoy };

class FreshPair {
    struct Sample { int64_t ms = -1; int rssi = 0; };
    Sample samples[2][5];

    bool fresh(int64_t now) const {
        return samples[0][3].ms >= 0 && samples[1][3].ms >= 0 &&
               now - samples[0][3].ms < 750 && now - samples[1][3].ms < 750;
    }
    double level(unsigned role, int64_t now) const {
        int values[5], n = 0;
        for (const auto &p : samples[role])
            if (p.ms >= 0 && now - p.ms < 750) values[n++] = p.rssi;
        for (int j=1; j<n; ++j) {
            int k=j;
            while (k>0 && values[k] < values[k-1]) {
                std::swap(values[k], values[k-1]);
                --k;
            }
        }
        return .5 * (values[n / 2] + values[(n - 1) / 2]);
    }
  public:
    void push(unsigned role, int64_t ms, int rssi) {
        for (unsigned j = 1; j < 5; ++j) samples[role][j-1] = samples[role][j];
        samples[role][4].ms = ms;
        samples[role][4].rssi = rssi;
    }
    bool eligible(int64_t now) const {
        if (!fresh(now)) return false;
        const double target = .5 * (samples[0][3].rssi + samples[0][4].rssi);
        const double decoy = .5 * (samples[1][3].rssi + samples[1][4].rssi);
        return target < nearRssiDbm && target - decoy >= 4.;
    }
    Radio contactRadio(int64_t now, bool opening) const {
        if (!fresh(now)) return Radio::loss;
        const double target=level(0,now), decoy=level(1,now);
        if ((opening && target-decoy < 4.) || decoy-target >= 4.) return Radio::decoy;
        return target >= nearRssiDbm ? Radio::near : Radio::valid;
    }
    Radio followRadio(int64_t now) const {
        if (!fresh(now)) return Radio::loss;
        const double target = level(0,now), decoy = level(1,now);
        if (target >= nearRssiDbm) return Radio::near;
        return decoy - target >= 4. ? Radio::decoy : Radio::valid;
    }
};

inline int64_t pairedReportMs(const fly::Window &w, const fly::Decision &d, int64_t epochMs, bool allowNear = false) {
    if (d.selected != fly::Selection::target || d.scores[0] < .5 ||
        d.scores[0] <= d.scores[1] || d.counts[0] < 2 || d.counts[1] < 2 ||
        (!allowNear && d.levels[0] >= nearRssiDbm) || d.levels[0] - d.levels[1] < 4.) return -1;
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
