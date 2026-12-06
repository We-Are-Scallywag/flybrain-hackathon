#include "../gate.h"
#include <cassert>
#include <cstdio>
using namespace motionlink;

static Gate qualifiedGate() {
    Gate g;
    assert(!g.submit(7, 0) && !g.submit(5, 0) && !g.submit(4, 0));
    assert(g.submit(3, 1)); g.restConfirmed(2);
    assert(!g.submit(4, 3));  // no real input yet
    g.observe(4, true); assert(g.submit(4, 5));
    for (unsigned t = 10; t <= 4010; t += 50) {
        assert(g.phase == leveling); g.observe(t, true); assert(g.submit(6, t));
    }
    assert(g.phase == qualified && !g.submit(7, 4011));
    assert(g.submit(5, 4011)); g.standConfirmed(4020);
    assert(g.phase == ready); return g;
}

int main() {
    for (unsigned op = 7; op <= 10; ++op) {
        Gate g = qualifiedGate();
        assert(g.submit(op, 4020) && !g.submit(op, 4020));
        g.observe(4150, true);
        g.advance(4219); assert(g.phase == pulse);
        g.advance(4220); assert(g.phase == done && g.outcome == pulse_complete);
        assert(!g.submit(op, 4221));
    }
    for (unsigned j = 0; j < 8; ++j) {
        assert(gaitColumn(9,j) == j && gaitColumn(10,j) == (j ^ 1));
    }
    Gate g = qualifiedGate();
    g.observe(4221, true); assert(g.phase == fault && g.outcome == sensor);
    g = qualifiedGate(); g.observe(4190,true); g.observe(4380,true);
    assert(!g.submit(6,4460) && g.outcome == lost_heartbeat);
    g = qualifiedGate(); assert(g.submit(7,4021)); g.invalidate(); assert(!g.working() && !g.submit(7,4022));
    g = qualifiedGate(); assert(g.submit(11,4021)); g.advance(4050); assert(g.phase == waitingTarget);
    g.targetConfirmed(4051); assert(g.phase == pulse); g.fail(radio); assert(!g.working());
    g = qualifiedGate(); g.observe(4030, false); assert(!g.submit(7,4031));
    puts("PASS commissioning gate: rest, qualification, stand, four capped pulses, loss, STOP and stale inputs");
}
