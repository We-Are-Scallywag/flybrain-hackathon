// Compile the v2 production receiver and its servo-write loop against a fake
// clock, ADC, PWM and an unthreaded mux. Enrolled radio gates are production code.
#include "../motion_link.cpp"
#include "../../../module/gate.h"
#include "../../../module/trail.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
static uint32_t clockMs = 10000;
uint32_t millis() {
    return clockMs;
}
static flynose::Gate classifier;
static flynose::FreshPair pairs;
namespace flynose {
bool arm() {
    return classifier.arm(clockMs);
}
void stop() {
    classifier.stop();
}
bool trailEligible() {
    return classifier.trailEligible(clockMs) && pairs.eligible(clockMs);
}
} // namespace flynose
namespace remote {
int adcLast = 0;
uint32_t timeLast = 0;
void batterySample(int v, uint32_t at) {
    adcLast = v;
    timeLast = at;
}
} // namespace remote
enum class NoseMode { off };
static NoseMode flyMode = NoseMode::off;
namespace levelcheck {
bool active() {
    return false;
}
} // namespace levelcheck
static bool newBoard = false, icmQ = true, flyBench = false, motionStockRest = true, lowBatteryQ = false;
static int imuException = 0, token = 0, lastToken = 'd', T_REST = 'd', newCmdIdx = 0, rawAdc = 3090,
           VOLTAGE = 37;
struct Queue {
    bool tripOnce = false;
    bool cleared() {
        if (tripOnce) {
            tripOnce = false;
            return false;
        }
        return true;
    }
} q, *tQueue = &q;
struct Port {
    bool available() { return false; }
} Serial;
static int analogRead(int) {
    return rawAdc;
}
static unsigned writes = 0, killAt = 0, maxDelta = 0;
static const int8_t wkF[12] = {1, 0, 0, 1, 15, 16, 17, 18, 19, 20, 21, 22}, bkF[12] = {1}, vtL[12] = {1};
static const int8_t up[20] = {1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 30, 30, 30, 30, 30, 30, 30, 30};
static int currentAng[16] = {};
static int pgm_read_byte(const int8_t *p) {
    return *p;
}
static int constrain(int v, int a, int b) {
    return std::max(a, std::min(b, v));
}
static bool powered = false;
static void shutServos() {
    powered = false;
}
static void calibratedPWM(int j, int v) {
    maxDelta = std::max(maxDelta, unsigned(std::abs(currentAng[j] - v)));
    currentAng[j] = v;
    powered = true;
    if (++writes == killAt)
        motionlink::invalidate();
}
#include "../hooks.h"

static bool cmd(unsigned op) {
    return motionlink::submit(op, clockMs);
}
static void imu() {
    motionlink::observe(clockMs, 1, -2, 9.81f * 9.81f, 0);
}
static void reset() {
    motionlink::invalidate();
    wirelessMotionTick();
    rawAdc = 3090;
    killAt = 0;
    clockMs += 100;
    classifier = flynose::Gate{};
    pairs = flynose::FreshPair{};
    for (int i = 8; i < 16; ++i)
        currentAng[i] = i < 12 ? 75 : -55;
}
static void reachQualified() {
    reset();
    assert(cmd(3));
    wirelessMotionTick();
    imu();
    assert(cmd(4));
    for (int i = 0; i <= 400; i++) {
        clockMs += 10;
        imu();
        assert(cmd(6));
        wirelessMotionTick();
    }
    assert(motionlink::snapshot().phase == motionlink::qualified);
}
static void reachReady(bool soft = true) {
    reachQualified();
    assert(cmd(soft ? 13 : 5));
    maxDelta = 0;
    const uint32_t start = clockMs;
    while (motionlink::snapshot().phase == motionlink::standing) {
        unsigned before = writes;
        wirelessMotionTick();
        assert(writes - before <= (soft ? 1 : 8));
        clockMs += 8;
        imu();
        assert(cmd(6));
    }
    assert(motionlink::snapshot().phase == motionlink::ready && maxDelta <= (soft ? 2 : 4));
    if (soft)
        assert(clockMs - start >= 2600 && clockMs - start < 4000);
}
static void radioSamples(int target = -65, int decoy = -78) {
    pairs.push(0, clockMs, target);
    pairs.push(1, clockMs, decoy);
}
static unsigned arm() {
    reachReady();
    assert(cmd(12));
    wirelessMotionTick();
    unsigned start = clockMs;
    unsigned before = writes;
    for (unsigned i = 8; i <= 3000; i += 8) {
        clockMs += 8;
        imu();
        assert(cmd(6));
        radioSamples();
        if (i == 1496 || i == 2992) {
            // Keep exactly 1500 ms between the two classifier window ends.
            unsigned end = start + (i == 1496 ? 1492 : 2992);
            assert(classifier.publish(clockMs, end, true, end - 10));
        }
        wirelessMotionTick();
        if (i < 2992)
            assert(writes == before);
    }
    assert(motionlink::snapshot().phase == motionlink::pulse);
    return start + 2992;
}
static uint16_t u16(uint8_t *b, int i) {
    return b[i] | (b[i + 1] << 8);
}
int main() {
    using namespace motionlink;
    // Fixed existing ops retain their shorter lease; extended walk requires explicit soft stand.
    reachReady(false);
    assert(!cmd(12));
    assert(cmd(7));
    unsigned t = clockMs;
    while (clockMs < t + 200) {
        clockMs += 8;
        imu();
        assert(cmd(6) || clockMs >= t + 200);
        wirelessMotionTick();
    }
    assert(snapshot().phase == done);
    // Exercise all 6 seconds with new qualifying windows, IMU, radio and heartbeat.
    unsigned on = arm();
    while (clockMs < on + walkMs) {
        clockMs += 8;
        imu();
        cmd(6);
        radioSamples();
        unsigned window = (clockMs - on) / 1500;
        if (window > 0 && (clockMs - on) % 1500 < 8)
            assert(classifier.publish(clockMs, on + 1500 * window, true, on + 1500 * window - 10));
        wirelessMotionTick();
        if (clockMs < on + walkMs)
            assert(snapshot().phase == pulse && powered);
    }
    assert(snapshot().phase == done && !powered && !cmd(12));
    arm();
    unsigned current = writes;
    killAt = current + 2;
    clockMs += 8;
    imu();
    wirelessMotionTick();
    assert(writes == current + 2 && !powered && !owns());
    arm();
    current = writes;
    radioSamples(-80, -56);
    radioSamples(-80, -56);
    clockMs += 8;
    imu();
    wirelessMotionTick();
    assert(writes == current && snapshot().outcome == radio && !powered);
    arm();
    unsigned silence = clockMs;
    while (clockMs < silence + 460) {
        clockMs += 8;
        imu();
        radioSamples();
        wirelessMotionTick();
    }
    assert(snapshot().outcome == lost_heartbeat && !powered);
    arm();
    unsigned starved = clockMs;
    while (clockMs < starved + 800) {
        clockMs += 8;
        imu();
        cmd(6);
        wirelessMotionTick();
    }
    assert(snapshot().outcome == radio && !powered);
    reachReady();
    assert(cmd(12));
    wirelessMotionTick();
    current = writes;
    for (unsigned i = 0; i < 2500 && snapshot().working(); ++i) {
        clockMs += 8;
        imu();
        cmd(6);
        pairs.push(1, clockMs, -55);
        wirelessMotionTick();
    }
    assert(snapshot().outcome == session_timeout && writes == current && !powered);
    reachQualified();
    assert(cmd(13));
    wirelessMotionTick();
    rawAdc = 2626;
    clockMs += 8;
    imu();
    wirelessMotionTick();
    assert(snapshot().outcome == power && remote::adcLast == 2626 && remote::timeLast == clockMs && !powered);
    uint8_t b[20], a[20], old[20];
    encodeTrip(b, false);
    encodeTrip(a, true);
    assert(b[1] == standing && b[2] == power && u16(b, 8) == 2626 && u16(b, 18) == 2626 && u16(b, 10) == 0);
    assert(u16(a, 8) == 100 && int16_t(u16(a, 10)) == -200 && u16(a, 12) == 9810);
    memcpy(old, b, 20);
    rawAdc = 3100;
    clockMs += 1000;
    wirelessMotionTick();
    assert(remote::adcLast == 3100);
    invalidate();
    encodeTrip(b, false);
    assert(!memcmp(b, old, 20));
    reachQualified();
    assert(cmd(13));
    clockMs += 8;
    observe(clockMs, 17, 2, 100, 3);
    encodeTrip(a, true);
    assert((a[1] & tilt) && (a[1] & exceptionSet) && a[3] == 3 && u16(a, 8) == 1700);
    reachQualified();
    assert(cmd(13));
    clockMs += 201;
    imu();
    encodeTrip(a, true);
    assert(snapshot().outcome == sensor && (a[1] & stale));
    reachQualified();
    assert(cmd(13));
    q.tripOnce = true;
    wirelessMotionTick();
    encodeTrip(b, false);
    assert(snapshot().outcome == local_interlock && u16(b, 12) == queueBusy && u16(b, 8) == 3090);
    assert(railOK(2627, false) && !railOK(4095, false) && !railOK(3100, true));
    puts("PASS v2: soft ramp, 6s target walk, per-joint disconnect, stale/decoy radio, heartbeat/session "
         "expiry, frozen rail/IMU details");
}
