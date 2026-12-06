// Include in the stock sketch after the USB and sensor hooks. This lane owns
// leg writes only while the authorized remote session owns the cooperative loop.
#include "motion_link.h"

// Report the very sample used by the interlock. Limit the extra telemetry lock
// during normal frames; publish a rejected rail sample immediately.
static void motionRailReport(int adc, uint32_t now, bool rejected) {
    static uint32_t reported = 0;
    static bool measured = false;
    if (!measured || now - reported >= 50 || rejected) {
        remote::batterySample(adc, now);
        reported = now;
        measured = true;
    }
}

static uint16_t motionLocalIssues() {
    using namespace motionlink;
    uint16_t why = 0;
    if (flyMode != NoseMode::off)
        why |= otherMode;
    if (levelcheck::active())
        why |= levelActive;
    if (newBoard)
        why |= boardConfig;
    if (!icmQ)
        why |= noIcm;
    if (imuException)
        why |= stockException;
    if (!tQueue || !tQueue->cleared())
        why |= queueBusy;
    if (newCmdIdx)
        why |= pendingCommand;
    if (token)
        why |= activeToken;
    if (lastToken != T_REST)
        why |= notRest;
    if (Serial.available())
        why |= usbPending;
    return why;
}

static bool motionInputs(uint32_t epoch, bool needRest) {
    using namespace motionlink;
    uint16_t local = motionLocalIssues();
    if (needRest && !motionStockRest)
        local |= restIncomplete;
    const int adc = analogRead(VOLTAGE);
    const uint32_t now = millis();
    const bool low = lowBatteryQ;
    motionRailReport(adc, now, !railOK(adc, low));
    return guardInputs(epoch, now, adc, low, local);
}

static bool wirelessMotionTick() {
    using namespace motionlink;
    static bool powered = false, scanOwned = false;
    static uint32_t owner = 0, frameAt = 0;
    static Phase previous = off;
    static unsigned frameIndex = 0;
    auto gate = snapshot();
    if (scanOwned && (!gate.working() || gate.epoch != owner)) {
        flynose::stop();
        scanOwned = false;
    }
    if (powered && (owner != gate.epoch || !gate.working())) {
        shutServos();
        powered = false;
    }
    if (!gate.owns()) {
        previous = off;
        return false;
    }
    if (!gate.working()) {
        // Keep the live POWER read current even with a terminal motion owner.
        // The separate first-trip packet retains the sample that caused the stop.
        static uint32_t lastTerminalSample = 0;
        const uint32_t now = millis();
        if (now - lastTerminalSample >= 500) {
            motionRailReport(analogRead(VOLTAGE), now, false);
            lastTerminalSample = now;
        }
        return true;
    }
    const uint32_t epoch = gate.epoch;
    if (!motionInputs(epoch, gate.phase == claiming)) {
        if (powered) {
            shutServos();
            powered = false;
        }
        return true;
    }
    if (gate.phase == claiming) {
        // Stock full rest completed, queue empty. No stock command or posture is synthesized.
        flyBench = true;
        ackRest(epoch);
        previous = motionlink::rest;
        return true;
    }
    if (gate.phase == waitingTarget) {
        if (!scanOwned) {
            if (!flynose::arm()) {
                abort(epoch, radio);
                return true;
            }
            scanOwned = true;
            owner = epoch;
        }
        if (flynose::trailEligible())
            ackTarget(epoch);
        return true;
    }
    if (gate.phase != standing && gate.phase != pulse)
        return true;
    const uint32_t now = millis();
    if (previous != gate.phase || owner != epoch) {
        previous = gate.phase;
        frameIndex = 0;
    } else if (now - frameAt < 8)
        return true;
    frameAt = now;
    owner = epoch;
    const int8_t *table = gate.gait == 8 ? bkF : (gate.gait == 9 || gate.gait == 10) ? vtL : wkF;
    bool inPose = true;
    // One joint per soft-stand tick, alternating diagonal pairs of legs.
    // Every group of eight ticks visits all hip and knee channels.
    static const uint8_t jointOrder[] = {0, 2, 1, 3, 4, 6, 5, 7};
    const bool soft = gate.phase == standing && gate.softStand;
    const unsigned step = soft ? 2 : 4;
    for (unsigned i = 0; i < (soft ? 1U : 8U); ++i) {
        const unsigned j = soft ? jointOrder[frameIndex % 8] : i;
        const int joint = 8 + j;
        const int goal =
            gate.phase == standing
                ? static_cast<int8_t>(pgm_read_byte(up + 4 + joint))
                : static_cast<int8_t>(pgm_read_byte(table + 4 + frameIndex * 8 + gaitColumn(gate.gait, j)));
        const int next = currentAng[joint] + constrain(goal - currentAng[joint], -int(step), int(step));
        if (!motionInputs(epoch, false))
            break;
        // Check disconnect, STOP, heartbeat, live IMU and phase deadline again
        // after the ADC read and immediately before this single servo write.
        if (gate.phase == pulse && needsTarget(gate.gait) && (!scanOwned || !flynose::trailEligible())) {
            abort(epoch, radio);
            break;
        }
        auto permission = snapshot();
        if (permission.epoch != epoch || permission.phase != gate.phase)
            break;
        powered = true;
        calibratedPWM(joint, next);
        inPose &= currentAng[joint] == goal;
        if (!soft && j == 7 && inPose && gate.phase == standing)
            ackStand(epoch);
    }
    if (soft && ++frameIndex % 8 == 0) {
        bool allAtGoal = true;
        for (unsigned j = 8; j < 16; ++j)
            allAtGoal &= currentAng[j] == static_cast<int8_t>(pgm_read_byte(up + 4 + j));
        if (allAtGoal)
            ackStand(epoch);
    }
    if (gate.phase == pulse)
        frameIndex = (frameIndex + 1) % pgm_read_byte(table);
    gate = snapshot();
    if (powered && (!gate.working() || gate.epoch != epoch)) {
        shutServos();
        powered = false;
    }
    return true;
}
