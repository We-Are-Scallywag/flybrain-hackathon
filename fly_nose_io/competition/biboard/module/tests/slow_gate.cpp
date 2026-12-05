#include "gate.h"
#include "follow.h"
#include <cassert>

int main() {
    using namespace flynose;
    Gate g; FreshPair fresh;
    assert(g.arm(1000));
    // Measured single-role compute 431 ms; simulate a paired compute of 900 ms.
    assert(g.publish(2900, 2000, true, 1975)); assert(!g.trailEligible(2900));
    assert(g.publish(3900, 3000, true, 2950)); assert(g.trailEligible(3900));
    assert(!fresh.eligible(3900));
    fresh.push(0, 3200, -60); fresh.push(0, 3250, -62);
    fresh.push(1, 3650, -68); fresh.push(1, 3800, -66);
    assert(fresh.eligible(3949)); assert(!fresh.eligible(3950));
    fresh.push(0, 3951, -45); assert(!fresh.eligible(3951));  // too near
    assert(!g.trailEligible(4500)); // stale neural result
    assert(g.publish(4900, 4000, false)); assert(!g.trailEligible(4900));
    assert(!g.publish(6000, 5000, true, 4970)); assert(!g.running(6000));

    fly::Decision d; d.selected=fly::Selection::target;
    d.scores[0]=.9; d.scores[1]=.2; d.counts[0]=d.counts[1]=3;
    d.levels[0]=-60; d.levels[1]=-69;
    FollowGate base; base.observe(1000,d);
    assert(base.poll(1850,true,false,Radio::valid)==Follow::wait);
    base.observe(2000,d);
    assert(base.poll(2850,true,true,Radio::valid)==Follow::advance);
    auto stale=base, loss=base, rival=base, timely=base, near=base, cap=base;
    assert(stale.poll(4000,true,false,Radio::valid)==Follow::stale);
    assert(loss.poll(2860,true,false,Radio::loss)==Follow::loss);
    assert(loss.poll(2890,true,true,Radio::valid)==Follow::loss);
    assert(rival.poll(2860,true,false,Radio::decoy)==Follow::decoy);
    assert(near.poll(2860,true,false,Radio::near)==Follow::pauseNear);
    assert(near.poll(2900,true,true,Radio::valid)==Follow::pauseNear);
    d.levels[0]=-53; near.observe(3000,d);
    assert(near.poll(3850,true,false,Radio::near)==Follow::pauseNear);
    near.observe(4000,d);
    assert(near.poll(4850,true,false,Radio::near)==Follow::near);
    d.levels[0]=-67; // within the hysteresis band; valid previous start required
    timely.observe(3000,d); assert(timely.poll(3850,true,false,Radio::valid)==Follow::advance);
    d.levels[1]=-62; timely.observe(4000,d);
    assert(timely.poll(4850,true,true,Radio::valid)==Follow::decoy);
    d.levels[1]=-75;
    for(unsigned end=3000; end<=17000; end+=1000) {
        cap.observe(end,d); assert(cap.poll(end+849,true,true,Radio::valid)==Follow::advance);
    }
    assert(cap.poll(17850,true,true,Radio::valid)==Follow::expired);
    auto disarmed=base; assert(disarmed.poll(2851,false,true,Radio::valid)==Follow::expired);
    auto absent=base; d.counts[0]=0; absent.observe(3000,d);
    assert(absent.poll(3850,true,true,Radio::valid)==Follow::loss);

    fly::Queue q; fly::Window w;
    assert(q.push(950,0,-60));
    assert(q.close(999,w) == fly::Close::waiting);
    assert(q.close(1000,w) == fly::Close::ready && w.end == 1000 && w.size == 1);
}
