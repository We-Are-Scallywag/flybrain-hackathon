#pragma once
#include "fly_nose.h"
#include "trail.h"

namespace flynose {
// This state machine has no servo interface. The owner calls poll before every
// gait write and holds/rests on any result except advance.
class FollowGate {
    int64_t lastEnd = -1, started = -1;
    unsigned nearWindows = 0;
    Follow latest = Follow::wait, state = Follow::wait;

  public:
    void observe(int64_t end, const fly::Decision &d) {
        const bool target = d.selected == fly::Selection::target && d.scores[0] >= .5 &&
                            d.scores[0] > d.scores[1];
        const bool near = target && d.counts[0] >= 2 && d.counts[1] >= 2 &&
                          d.levels[0] >= nearRssiDbm;
        nearWindows = near ? (nearWindows && end == lastEnd + intervalMs ? 2u : 1u) : 0u;
        lastEnd = end;
        if (near) latest = Follow::pauseNear;
        else if (d.counts[0] < 2 || d.counts[1] < 2) latest = Follow::loss;
        else if (d.selected == fly::Selection::decoy || d.selected == fly::Selection::tie ||
                 d.levels[1] - d.levels[0] >= 4.) latest = Follow::decoy;
        else latest = target ? Follow::advance : Follow::loss;
        // Do not lose negative evidence if the main task was busy for a window.
        if (state == Follow::advance && latest != Follow::advance) state = latest;
        if (state == Follow::pauseNear && nearWindows >= 2) state = Follow::near;
    }

    Follow poll(int64_t now, bool running, bool opening, Radio radio) {
        if (state != Follow::wait && state != Follow::advance && state != Follow::pauseNear)
            return state;
        if (!running || (started >= 0 && now - started >= 15000)) return state = Follow::expired;
        if (state == Follow::pauseNear) return state;
        if (state == Follow::wait) {
            if (!opening || latest != Follow::advance || radio != Radio::valid) return state;
            started = now;
            state = Follow::advance;
        }
        if (lastEnd < 0 || now >= lastEnd + 2*intervalMs) return state = Follow::stale;
        if (radio == Radio::near) return state = Follow::pauseNear;
        if (radio == Radio::loss) return state = Follow::loss;
        if (radio == Radio::decoy) return state = Follow::decoy;
        return state;
    }
};
}
