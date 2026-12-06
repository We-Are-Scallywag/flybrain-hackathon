#include "gate.h"
#include "session.h"
#include "trail.h"
#include <cassert>
#include <cstring>

using flynose::Gate;
using flynose::Cue;

static void testLease() {
    Gate gate;
    assert(gate.poll(10) == Cue::unchanged);
    assert(!gate.publish(510, 500, true));
    assert(gate.arm(100));
    assert(!gate.arm(101));
    assert(gate.publish(590, 550, true));
    assert(gate.poll(590) == Cue::turn);
    assert(gate.poll(1549) == Cue::unchanged);
    assert(gate.poll(1550) == Cue::center);
    assert(!gate.publish(1550, 1050, true)); // delayed publication cannot resurrect cue
    assert(!gate.running(1550));
    assert(!gate.arm(1600));

    Gate interrupted;
    assert(interrupted.arm(100));
    assert(interrupted.publish(800, 600, true));
    assert(interrupted.poll(800) == Cue::turn);
    interrupted.stop();
    assert(!interrupted.publish(801, 600, true));
    assert(interrupted.poll(801) == Cue::center);
    assert(interrupted.poll(802) == Cue::unchanged);

    Gate timeLimit;
    assert(timeLimit.arm(0));
    assert(timeLimit.publish(59900, 59800, true));
    assert(timeLimit.poll(59901) == Cue::turn);
    assert(timeLimit.poll(60000) == Cue::center);
    assert(!timeLimit.running(60000));
}

static void testLiveCircuitPath() {
    Selector ids[2];
    assert(parse_selector(enrollment::target, ids[0]));
    assert(parse_selector(enrollment::decoy, ids[1]));
    uint8_t ad[18] = {17, 0x07};
    std::memcpy(ad + 2, ids[0].little_endian, 16);
    const int target = fly::selectAdvertisement(ad, sizeof(ad), -50, ids);
    assert(target == 0);
    std::memcpy(ad + 2, ids[1].little_endian, 16);
    assert(fly::selectAdvertisement(ad, sizeof(ad), -50, ids) == 1);
    ad[2] ^= 0x10;
    assert(fly::selectAdvertisement(ad, sizeof(ad), -50, ids) == -1);
    fly::Responder responder;
    assert(responder.selfTest());
    fly::Queue fifo; fly::Window w; Gate gate;
    gate.arm(0);
    // Fresh teaching, signal, empty, same signal. Target RSSI is synthetic.
    for (unsigned i = 1; i <= 4; ++i) {
        unsigned end = i * 500;
        if (i != 3) assert(fifo.push(end - 25, target, -50));
        assert(fifo.close(end, w) == fly::Close::ready);
        auto d = responder.evaluate(w, enrollment::targetChannels, enrollment::decoyChannels);
        const fly::Selection expected[] = {fly::Selection::teaching, fly::Selection::target,
            fly::Selection::none, fly::Selection::target};
        assert(d.selected == expected[i-1]);
        assert(gate.publish(end + 198, end, d.forward));
        const Cue cues[] = {Cue::unchanged, Cue::turn, Cue::center, Cue::turn};
        assert(gate.poll(end + 198) == cues[i-1]);
    }
}

static void testPair() {
    fly::Decision d;
    d.selected = fly::Selection::target;
    d.counts[0] = d.counts[1] = 2;
    d.levels[0] = -58;
    d.levels[1] = -62;
    d.scores[0] = .8; d.scores[1] = .4;
    fly::Window w; w.end=500; w.size=4;
    w.raw[0] = {330,0,-58}; w.raw[1] = {345,1,-62};
    w.raw[2] = {470,1,-62}; w.raw[3] = {495,0,-58};
    assert(flynose::pairedReportMs(w,d,3000)==3470);
    d.levels[0] = -55; assert(flynose::pairedReportMs(w,d,0)<0);
    d.levels[0] = -59; assert(flynose::pairedReportMs(w,d,0)<0);
    d.levels[0] = -58; d.counts[1]=0; assert(flynose::pairedReportMs(w,d,0)<0);
    d.counts[1]=2; d.scores[1]=.8; assert(flynose::pairedReportMs(w,d,0)<0);
    d.scores[1]=.4; d.selected=fly::Selection::decoy; assert(flynose::pairedReportMs(w,d,0)<0);
    Gate g; assert(g.arm(0));
    assert(g.publish(890,500,true,470)); assert(!g.trailEligible(890));
    assert(g.publish(1390,1000,true,975)); assert(g.trailEligible(1390));
    assert(g.trailEligible(1724)); assert(!g.trailEligible(1725));
    assert(g.publish(1890,1500,false)); assert(!g.trailEligible(1890));
    assert(g.publish(2390,2000,true,1975)); assert(!g.trailEligible(2390));
    assert(g.publish(3390,3000,true,2975)); assert(!g.trailEligible(3390));
    assert(g.publish(3890,3500,true,3475)); assert(g.trailEligible(3890));
    g.stop(); assert(!g.trailEligible(3890));
}
int main() { testLease(); testLiveCircuitPath(); testPair(); }
