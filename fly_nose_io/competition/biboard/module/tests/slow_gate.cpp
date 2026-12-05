#include "gate.h"
#include "trail.h"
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

    fly::Queue q; fly::Window w;
    assert(q.push(950,0,-60));
    assert(q.close(999,w) == fly::Close::waiting);
    assert(q.close(1000,w) == fly::Close::ready && w.end == 1000 && w.size == 1);
}
