// c++ -std=c++11 -Wall -Wextra -Werror -I <OpenCat checkout>/src test_walk_profile.cpp -o test_walk
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include "../plan.h"

namespace petoi {
#define PROGMEM
#include "InstinctBittleESP.h"
#undef PROGMEM
}
using petoi::up;
using petoi::vtL;
using petoi::wkF;
static_assert(sizeof(wkF) == 4 + 116 * 8, "Expected the pinned Bittle forward table");
static_assert(sizeof(vtL) == 4 + 72 * 8, "Expected the pinned Bittle turn table");
static_assert(sizeof(up) == 4 + 16, "Expected the pinned Bittle stand");

static uint32_t clockMs;
static uint32_t millis() { return clockMs; }
static uint8_t pgm_read_byte(const int8_t *p) { return static_cast<uint8_t>(*p); }
static int constrain(int x, int lo, int hi) { return std::max(lo, std::min(hi, x)); }
static int currentAng[16];
static unsigned writes, interruptAfter, completedFrames, radioChecks;
static unsigned mode;
static bool radioFresh, inputsHealthy;
static bool powered;
static active_search::Step step;
static uint32_t owner = 0;
namespace motionlink {
enum Fault { radio };
static bool aborted;
static void abort(uint32_t, Fault) { aborted = true; step = active_search::idle; }
static active_search::Step searchStep(uint32_t epoch) {
    return owner == epoch ? step : active_search::idle;
}
static void searchStanding(uint32_t) { step = active_search::dwell; }
static void recordForwardFrame(uint32_t epoch) {
    assert(epoch == owner && step == active_search::forward && writes % 8 == 0);
    ++completedFrames;
}
}
namespace flynose {
static bool searchContinuing() { ++radioChecks; return radioFresh; }
}
static bool motionInputs(uint32_t epoch, bool) { return inputsHealthy && epoch == owner; }
static void calibratedPWM(unsigned joint, int next) {
    assert(joint == 8 + writes % 8);
    assert(std::abs(currentAng[joint] - next) <= 4);
    currentAng[joint] = next;
    ++writes;
    if (writes != interruptAfter) return;
    if (mode == 1) radioFresh = false;
    if (mode == 2) ++owner;
    if (mode == 3) inputsHealthy = false;
    if (mode == 4) step = active_search::idle;
}
#include "walk_profile.h"

static void reset(active_search::Step first) {
    ++owner;
    step = first;
    std::copy(up + 4, up + 20, currentAng);
    writes = completedFrames = radioChecks = 0;
    interruptAfter = 0;
    radioFresh = inputsHealthy = true;
    motionlink::aborted = powered = false;
    clockMs = UINT32_MAX - 60; // Exercise frame scheduling across wrap.
}

static void cycle(active_search::Step gait, const int8_t *table, bool mirror) {
    reset(gait);
    int expected[8];
    std::copy(up + 12, up + 20, expected);
    const int frames = table[0];
    for (int elapsed = 0; elapsed < 1500; ++elapsed, ++clockMs) {
        const unsigned beforeChecks = radioChecks;
        assert(searchGaitTick(owner, true, powered));
        assert(radioChecks - beforeChecks == (elapsed % 10 == 0 ? 9U : 1U));
        assert(writes == 8U * (1 + elapsed / 10));
        assert(completedFrames == (gait == active_search::forward ? writes / 8 : 0));
        if (gait == active_search::forward && elapsed == 1150) assert(completedFrames == 116);
        if (elapsed % 10) continue;
        const unsigned frame = static_cast<unsigned>(elapsed / 10) % frames;
        for (unsigned j = 0; j < 8; ++j) {
            const int goal = table[4 + 8 * frame + (mirror ? j ^ 1U : j)];
            expected[j] += constrain(goal - expected[j], -4, 4);
            assert(currentAng[8 + j] == expected[j]);
        }
    }
    const unsigned before = writes;
    clockMs += 120;
    assert(searchGaitTick(owner, true, powered));
    assert(writes == before + 8); // no burst after a missed frame
    step = active_search::restore;
    unsigned restoreMs = 0;
    while (step != active_search::dwell && restoreMs < 1800) {
        searchGaitTick(owner, true, powered);
        ++clockMs;
        ++restoreMs;
    }
    assert(step == active_search::dwell);
    assert(std::equal(currentAng + 8, currentAng + 16, up + 12));
    const unsigned atRest = writes;
    for (unsigned i = 0; i < 1100; ++i, ++clockMs)
        searchGaitTick(owner, true, powered);
    assert(writes == atRest);
}

int main() {
    cycle(active_search::forward, wkF, false);
    cycle(active_search::turnLeft, vtL, false);
    cycle(active_search::turnRight, vtL, true);
    for (mode = 1; mode <= 4; ++mode) {
        reset(active_search::forward);
        const uint32_t epoch = owner;
        interruptAfter = 3;
        searchGaitTick(epoch, true, powered);
        clockMs += 100;
        searchGaitTick(epoch, true, powered);
        assert(writes == 3);
        assert(completedFrames == 0);
        assert(motionlink::aborted == (mode == 1));
    }
    reset(active_search::forward);
    searchGaitTick(owner, false, powered);
    assert(writes == 0 && !powered && motionlink::aborted);
    std::puts("PASS: real OpenCat wkF/vtL, 150 frames per 1500 ms, paired-leg mirror, stand restore, no catch-up, four mid-frame stops");
}
