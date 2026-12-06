// Included as gait.inc by the demo's stock OpenCat loop, after motionInputs().
static bool searchGaitTick(uint32_t epoch, bool scanOwned, bool &powered) {
    using namespace active_search;
    using namespace motionlink;
    static uint32_t owner, frameAt;
    static Step previous = idle;
    static unsigned frame;
    constexpr uint32_t frameMs = 10;
    const Step step = searchStep(epoch);
    if (step == idle) return true;
    if (!scanOwned || !flynose::searchContinuing()) {
        abort(epoch, radio);
        return true;
    }

    const uint32_t now = millis();
    if (epoch != owner || step != previous) {
        frame = 0;
        owner = epoch;
        previous = step;
    } else if (now - frameAt < frameMs) {
        return true;
    }
    if (step != forward && step != turnLeft && step != turnRight && step != restore)
        return true;
    frameAt = now; // A late main loop plays one frame, never a backlog.
    const int8_t *table = step == forward ? wkF : vtL;
    bool atStand = true;
    for (unsigned legJoint = 0; legJoint < 8; ++legJoint) {
        const unsigned joint = 8 + legJoint;
        const unsigned column = step == turnRight ? legJoint ^ 1U : legJoint;
        const int8_t *angle = step == restore ? up + 4 + joint
                                               : table + 4 + 8 * frame + column;
        const int goal = static_cast<int8_t>(pgm_read_byte(angle));
        const int current = currentAng[joint];
        const int next = current + constrain(goal - current, -4, 4);
        if (!motionInputs(epoch, false)) return true;
        if (!flynose::searchContinuing()) {
            abort(epoch, radio);
            return true;
        }
        if (searchStep(epoch) != step) return true;
        powered = true;
        calibratedPWM(joint, next);
        atStand &= currentAng[joint] == goal;
    }
    if (step == restore) {
        if (atStand) searchStanding(epoch);
    } else {
        if (step == forward) recordForwardFrame(epoch);
        frame = (frame + 1) % pgm_read_byte(table);
    }
    return true;
}
