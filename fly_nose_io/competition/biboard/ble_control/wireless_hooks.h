// Included by the one OpenCat main translation unit after robot_hooks.h.
static bool bleOwnsSniff = false;

static void wirelessTick() {
    static bool measured = false;
    static uint32_t lastSample = 0;
    const uint32_t now = millis();
    if (!measured || now - lastSample >= 500) {
        remote::batterySample(analogRead(VOLTAGE), now);
        measured = true;
        lastSample = now;
    }
    if (bleOwnsSniff && Serial.available()) remote::cancelFromUsb();
    if (bleOwnsSniff && !remote::ownsActiveRequest()) {
        flynose::stop();
        sniffCancelled = true;
        bleOwnsSniff = false;
    }
    if (!remote::requested()) return;
    // The stock loop first processes its normal startup/rest. A wireless request
    // cannot cause a posture change, clear the task queue, or preempt USB control.
    const bool still = flyMode == NoseMode::off && !levelcheck::active() && !newBoard &&
                       tQueue && tQueue->cleared() && !newCmdIdx && !token &&
                       (lastToken == T_REST || (lowBatteryQ && safeRest)) && !Serial.available() && !imuException;
    if (!still) { remote::denyRequest(); return; }
    if (!remote::acceptRequest()) return;
    flyBench = true;
    flyMode = NoseMode::sniff;
    bleOwnsSniff = true;
    if (!flynose::arm()) {
        remote::finished("task_alloc");
        return;
    }
    if (!remote::ownsActiveRequest()) {
        flynose::stop();
        sniffCancelled = true;
        bleOwnsSniff = false;
    }
}
