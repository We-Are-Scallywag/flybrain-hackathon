// Native HAL for the staged ESP32 motion and circuit sources. Neither ground-truth position
// nor phone coordinates are arguments to this layer. Each trial loads a fresh instance.
#include "motion_link.cpp"
#include "module/gate.h"
#include "module/trail.h"
#include "session.h"
#include <algorithm>
#include <cassert>
#include <cstring>
#define PROGMEM
#include "stock/InstinctBittleESP.h"
static uint32_t clockMs = 1000, epochMs, beginMs;
uint32_t millis() { return clockMs; }
static flynose::Gate classifier;
static flynose::FreshPair recent;
static fly::Queue fifo;
static fly::Window window;
static fly::Responder model;
static fly::Decision pending;
static int64_t pairStamp;
static uint32_t publishAt = 0, circuitDelay = 1000, imuOffset = 0;
static unsigned decisions = 0, lastChoice = 0;
namespace flynose {
bool arm() {
    epochMs = clockMs;
    return classifier.arm(clockMs);
}
void stop() { classifier.stop(); }
bool trailEligible() { return classifier.trailEligible(clockMs) && recent.eligible(clockMs); }
#ifdef FR_SEARCH_LEASE
bool searchEligible() { return classifier.searchEligible(clockMs) && recent.eligible(clockMs); }
#endif
} // namespace flynose
namespace remote {
void batterySample(int, uint32_t) {}
} // namespace remote
enum class NoseMode { off };
static NoseMode flyMode = NoseMode::off;
namespace levelcheck {
bool active() { return false; }
} // namespace levelcheck
static bool newBoard = false, icmQ = true, flyBench = false, motionStockRest = true, lowBatteryQ = false;
static int imuException = 0, token = 0, lastToken = 'd', T_REST = 'd', newCmdIdx = 0, VOLTAGE = 37;
struct Queue {
    bool cleared() { return true; }
} queue, *tQueue = &queue;
struct Port {
    bool available() { return false; }
} Serial;
static int analogRead(int) { return 3090; }
static int currentAng[16], writes = 0;
static bool power = false;
static int pgm_read_byte(const int8_t *p) { return *p; }
static int constrain(int v, int a, int b) { return std::max(a, std::min(v, b)); }
static void calibratedPWM(int j, int v) {
    const int low = j < 10 ? -200 : -80, high = j < 10 ? 80 : 200;
    currentAng[j] = constrain(v, low, high);
    power = true;
    ++writes;
}
static void shutServos() { power = false; }
#include "hooks.h"

extern "C" int room_init(unsigned latency, unsigned offset) {
    circuitDelay = latency;
    imuOffset = offset;
    if (!model.selfTest())
        return -1;
    for (int j = 8; j < 16; ++j)
        currentAng[j] = j < 12 ? 75 : -55;
    if (!motionlink::submit(3, clockMs))
        return -2;
    wirelessMotionTick();
    motionlink::observe(clockMs, 0, 0, 96.2361f, 0);
    if (!motionlink::submit(4, clockMs))
        return -3;
    for (unsigned i = 0; i < 405; i++) {
        clockMs += 10;
        motionlink::observe(clockMs, 0, 0, 96.2361f, 0);
        motionlink::submit(6, clockMs);
        wirelessMotionTick();
    }
    if (!motionlink::submit(13, clockMs))
        return -4;
    while (motionlink::snapshot().phase == motionlink::standing) {
        clockMs += 8;
        motionlink::observe(clockMs, 0, 0, 96.2361f, 0);
        motionlink::submit(6, clockMs);
        wirelessMotionTick();
    }
    if (!motionlink::submit(14, clockMs))
        return -5;
    wirelessMotionTick();
    beginMs = clockMs;
    writes = 0;
    return 0;
}
extern "C" void room_tick(unsigned relative, int r0, int r1, int heartbeat, double pitch, double roll,
                          double g2, int calibrationStep, int *out) {
    clockMs = beginMs + relative;
    if (relative % 8 == imuOffset)
        motionlink::observe(clockMs, pitch, roll, g2, 0);
    if (heartbeat && relative % 50 == 0)
        motionlink::submit(6, clockMs);
    for (int role = 0; role < 2; ++role) {
        int r = role == 0 ? r0 : r1;
        if (r == -999)
            continue;
        recent.push(role, clockMs, r);
        if (!fifo.push(clockMs - epochMs, role, r))
            classifier.stop();
        motionlink::searchPacket(clockMs, role, r);
    }
    if (publishAt && clockMs >= publishAt) {
        bool target = pending.selected == fly::Selection::target;
        if (!classifier.publish(clockMs, epochMs + window.end, target, pairStamp))
            classifier.stop();
        lastChoice = unsigned(pending.selected);
        ++decisions;
        publishAt = 0;
        motionlink::window(window.end, pending.counts[0], pending.counts[1], lastChoice, pending.scores[0],
                           pending.scores[1]);
    }
    if (!publishAt && fifo.close(clockMs - epochMs, window) == fly::Close::ready) {
        pending = model.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);
        pairStamp = pending.levels[0] >= flynose::nearRssiDbm
                        ? -1
                        : flynose::pairedReportMs(window, pending, epochMs, true);
        publishAt =
            clockMs +
            circuitDelay; // explicit synthetic ESP32 computation delay, based on measured paired windows
    }
    // Independent mechanical-authority control only. Normal search always passes zero;
    // it cannot select its direction using trial positions or this diagnostic override.
    if (calibrationStep && motionlink::snapshot().phase == motionlink::pulse) {
        const auto step = motionlink::searchStep(motionlink::snapshot().epoch);
        if (step == active_search::forward && motionlink::search.moves == 1)
            motionlink::search.step = static_cast<active_search::Step>(calibrationStep);
    }
    wirelessMotionTick();
    auto g = motionlink::snapshot();
    uint8_t page[17];
    motionlink::encodeSearch(page);
    out[0] = g.phase;
    out[1] = g.outcome;
    out[2] = page[1];
    out[3] = page[2];
    out[4] = page[3];
    out[5] = power;
    out[6] = writes;
    out[7] = decisions;
    out[8] = lastChoice;
    for (int j = 0; j < 8; j++)
        out[9 + j] = currentAng[j + 8];
    uint8_t imu[20];
    motionlink::encodeTrip(imu, true);
    out[17] = imu[1];
    out[18] = imu[12] | (imu[13] << 8);
    out[19] = int16_t(imu[8] | (imu[9] << 8));
    out[20] = int16_t(imu[10] | (imu[11] << 8));
    out[21] = int16_t(page[13] | (page[14] << 8));
    out[22] = int16_t(page[15] | (page[16] << 8));
    out[23] = page[4];
}
