#pragma once
#include "fly_nose.h"
#include "trail.h"

namespace flynose {
// An operator must stop at actual contact; this robot has no verified contact
// detector. Crossing the RSSI cutoff reduces speed and cannot certify arrival.
class ContactGate {
    Contact state = Contact::wait, latest = Contact::wait;
    int64_t lastEnd = -1, started = -1;
    unsigned paired = 0;

  public:
    bool waiting() const { return state==Contact::wait; }

    void observe(int64_t end, const fly::Decision &d, int64_t pairedReport) {
        if (pairedReport >= 0 && pairedReport < end && end-pairedReport <= 500)
            paired = paired && end==lastEnd+intervalMs ? 2u : 1u;
        else paired=0;
        lastEnd=end;
        if (d.counts[0]<2 || d.counts[1]<2) latest=Contact::loss;
        else if (d.selected==fly::Selection::decoy || d.selected==fly::Selection::tie ||
                 d.levels[1]-d.levels[0]>=4.) latest=Contact::decoy;
        else if (d.selected!=fly::Selection::target || d.scores[0]<.5 || d.scores[0]<=d.scores[1])
            latest=Contact::loss;
        else latest=d.levels[0]>=nearRssiDbm ? Contact::slow : Contact::advance;

        if (state==Contact::advance || state==Contact::slow) {
            if (latest!=Contact::advance) state=latest;
        }
    }

    Contact poll(int64_t now, bool running, Radio radio) {
        if (state!=Contact::wait && state!=Contact::advance && state!=Contact::slow) return state;
        if (!running || (started>=0 && now-started>=8000)) return state=Contact::expired;
        if (waiting()) {
            if (paired<2 || lastEnd<0 || now>=lastEnd+intervalMs+500 ||
                (latest!=Contact::advance && latest!=Contact::slow) ||
                (radio!=Radio::valid && radio!=Radio::near)) return state;
            started=now;
            state=Contact::advance;
        }
        if (now>=lastEnd+2*intervalMs) return state=Contact::stale;
        if (radio==Radio::loss) return state=Contact::loss;
        if (radio==Radio::decoy) return state=Contact::decoy;
        if (radio==Radio::near || latest==Contact::slow) state=Contact::slow;
        return state;  // near slows for the remainder of the single approach
    }
};
}
