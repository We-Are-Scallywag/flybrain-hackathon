#ifdef NDEBUG
#error Assertions must be enabled
#endif
#include "plan.h"
#include <cassert>
#include <cstdio>

using namespace active_search;
static void sampleHalves(Plan& p, int a, int b, int decoy = -80) {
    const auto at = p.entered;
    for (unsigned i=0; i<2; ++i) for (unsigned j=0; j<3; ++j) {
        auto t = at + settleMs + i*halfMs + j*30;
        p.packet(t,0,i ? b : a);
        p.packet(t,1,decoy);
    }
    p.tick(at + dwellMs);
}
static void resetPose(Plan& p) {
    const auto at = p.entered;
    p.tick(at+moveMs-1);
    assert(p.moving());
    p.tick(at+moveMs);
    assert(p.step==restore);
    p.atStand(at+moveMs+100);
    assert(p.step==dwell);
}
static Plan probe() {
    Plan p;
    p.start(1000);
    sampleHalves(p,-67,-67);
    assert(p.step==forward);
    resetPose(p);
    return p;
}
int main() {
    auto toward=probe(), away=probe(), noisy=probe(), flat=probe(), changedDecoy=probe();
    sampleHalves(toward,-63,-63);
    sampleHalves(away,-71,-71);
    sampleHalves(noisy,-64,-70);
    sampleHalves(flat,-67,-67);
    sampleHalves(changedDecoy,-63,-63,-58);
    assert(toward.step==forward && away.step==turnLeft);
    assert(noisy.step==done && flat.step==done && noisy.reason==ambiguous);
    assert(changedDecoy.step==toward.step); // Signal trend excludes decoy amplitude.
    resetPose(away);
    sampleHalves(away,-75,-74); // New orientation needs its own baseline.
    assert(away.step==forward);
    resetPose(away);
    sampleHalves(away,-79,-79);
    assert(away.step==turnRight);
    resetPose(away);
    sampleHalves(away,-75,-75);
    assert(away.step==done && away.reason==budget && away.moves==4);
    auto overlapping=probe();
    for (unsigned h=0; h<2; ++h) {
        unsigned j=0;
        for (int strength : {-69,-62,-60}) {
            const auto t=overlapping.entered+settleMs+h*halfMs+j++;
            overlapping.packet(t,0,strength);
            overlapping.packet(t,1,-82);
        }
    }
    overlapping.tick(overlapping.entered+dwellMs);
    assert(overlapping.step==done && overlapping.reason==ambiguous); // +5 dB median, overlapping spread
    auto absent=probe();
    for (unsigned i=0;i<10;++i) absent.packet(absent.entered+settleMs+i*70,1,-40);
    absent.tick(absent.entered+dwellMs);
    assert(absent.step==failed && absent.reason==missing);
    auto overflowing=probe();
    for (unsigned i=0;i<=capacity;++i) overflowing.packet(overflowing.entered+settleMs+i,0,-57);
    assert(overflowing.step==failed && overflowing.reason==excessive);
    auto late=probe();
    late.tick(late.entered+dwellMs+100);
    assert(late.step==failed);
    auto timeout=probe();
    timeout.tick(timeout.began+totalMs);
    assert(timeout.step==failed);
    auto stalledStand=probe();
    sampleHalves(stalledStand,-60,-59);
    stalledStand.tick(stalledStand.entered+moveMs);
    stalledStand.atStand(stalledStand.entered+restoreMs);
    stalledStand.tick(stalledStand.entered+restoreMs);
    assert(stalledStand.step==failed);
    std::puts("mirrored longitudinal trends, decoy-only change, noisy/lost dwells, jitter, restore timeout and budgets passed");
}
