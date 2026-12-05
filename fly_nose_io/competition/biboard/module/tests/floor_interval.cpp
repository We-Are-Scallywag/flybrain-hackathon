#include "gate.h"
#include "follow.h"
#include <cassert>

int main() {
    using namespace flynose;
    static_assert(fly::windowMs==1500, "floor test requires 1.5 s reducer");
    fly::Queue q; fly::Window w; Gate g; FollowGate follow;
    assert(g.arm(0));
    assert(q.push(1450,0,-64));
    assert(q.close(1499,w)==fly::Close::waiting);
    assert(q.close(1500,w)==fly::Close::ready && w.size==1);
    fly::Decision d; d.selected=fly::Selection::target;
    d.counts[0]=d.counts[1]=10; d.levels[0]=-64; d.levels[1]=-72;
    d.scores[0]=.9; d.scores[1]=.01;
    // Rehearse actual paired compute of 991 and 967 ms plus host elapsed overhead.
    assert(g.publish(2491,1500,true,1440)); follow.observe(1500,d);
    assert(!g.trailEligible(2491));
    assert(g.publish(4023,3000,true,2930)); follow.observe(3000,d);
    assert(g.trailEligible(4023));
    assert(follow.poll(4023,g.running(4023),g.trailEligible(4023),Radio::valid)==Follow::advance);
    // Waiting for a new neural result cannot excuse stale live radio.
    assert(follow.poll(4024,true,true,Radio::loss)==Follow::loss);
    assert(!g.publish(6000,4500,true,4400)); // exact maximum compute/lag
    assert(!g.running(6000));
}
