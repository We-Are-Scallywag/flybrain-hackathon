// Include in the stock sketch after the USB and sensor hooks. This lane owns
// leg writes only while the authorized remote session owns the cooperative loop.
#include "motion_link.h"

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
    if (!gate.owns()) { previous = off; return false; }
    if (!gate.working()) return true;
    const uint32_t epoch = gate.epoch;
    // Exactly the ADC conversion used by T_POWER in the pinned BiBoard V1 build.
    const auto voltageOK = [] { return analogRead(VOLTAGE) / 515.0f + 1.9f >= 7.0f && !lowBatteryQ; };
    const auto localOK = [] {
        return flyMode == NoseMode::off && !levelcheck::active() && !newBoard && icmQ &&
               !imuException && tQueue && tQueue->cleared() && !newCmdIdx && !token &&
               lastToken == T_REST && !Serial.available();
    };
    if (!localOK() || !voltageOK()) {
        abort(epoch, !localOK() ? local_interlock : power);
        if (powered) { shutServos(); powered = false; }
        return true;
    }
    if (gate.phase == claiming) {
        // Stock full rest completed, queue empty. No stock command or posture is synthesized.
        if (!motionStockRest) { abort(epoch, local_interlock); return true; }
        flyBench = true;
        ackRest(epoch);
        previous = motionlink::rest;
        return true;
    }
    if (gate.phase == waitingTarget) {
        if (!scanOwned) {
            if (!flynose::arm()) { abort(epoch, radio); return true; }
            scanOwned = true;
            owner = epoch;
        }
        if (flynose::trailEligible()) ackTarget(epoch);
        return true;
    }
    if (gate.phase != standing && gate.phase != pulse) return true;
    const uint32_t now = millis();
    if (previous != gate.phase || owner != epoch) {
        previous = gate.phase;
        frameIndex = 0;
    } else if (now - frameAt < 8) return true;
    frameAt = now;
    owner = epoch;
    const int8_t *table = gate.gait == 8 ? bkF : (gate.gait == 9 || gate.gait == 10) ? vtL : wkF;
    bool inPose = true;
    for (unsigned j = 0; j < 8; ++j) {
        const int joint = 8 + j;
        const int goal = gate.phase == standing
            ? static_cast<int8_t>(pgm_read_byte(up + 4 + joint))
            : static_cast<int8_t>(pgm_read_byte(table + 4 + frameIndex * 8 + gaitColumn(gate.gait, j)));
        const int next = currentAng[joint] + constrain(goal - currentAng[joint], -4, 4);
        if (!localOK() || !voltageOK()) {
            abort(epoch, !localOK() ? local_interlock : power);
            break;
        }
        // Check disconnect, STOP, heartbeat, live IMU and phase deadline again
        // after the ADC read and immediately before this single servo write.
        if (gate.phase == pulse && gate.gait == 11 && (!scanOwned || !flynose::trailEligible())) {
            abort(epoch, radio);
            break;
        }
        auto permission = snapshot();
        if (permission.epoch != epoch || permission.phase != gate.phase) break;
        powered = true;
        calibratedPWM(joint, next);
        inPose &= currentAng[joint] == goal;
        if (j == 7 && inPose && gate.phase == standing) ackStand(epoch);
    }
    if (gate.phase == pulse) frameIndex = (frameIndex + 1) % pgm_read_byte(table);
    gate = snapshot();
    if (powered && (!gate.working() || gate.epoch != epoch)) { shutServos(); powered = false; }
    return true;
}
