// Called only from the owning Arduino task; fixed-phase receiver guards surround every write.
static bool searchGaitTick(uint32_t epoch, bool scanOwned, bool &powered) {
    using namespace motionlink;
    using namespace active_search;
    static uint32_t lastOwner, lastWrite;
    static Step previous = idle;
    static unsigned slot;
    const auto s = searchStep(epoch);
    if (s == idle) return true; // terminal/STOP; enclosing loop releases PWM on its next tick
    if (!scanOwned || !flynose::searchEligible()) { abort(epoch,radio); return true; }
    if (s != previous || epoch != lastOwner) {
        slot = 0;
        previous = s;
        lastOwner = epoch;
    }
    if (s == dwell) return true; // no leg writes; trim 200 ms before stationary sampling
    const uint32_t now = millis();
    if (now - lastWrite < 4) return true;
    // Stagger both hips and knees; all eight see the same table frame before it advances.
    constexpr unsigned order[8] = {0,2,1,3,4,6,5,7};
    const unsigned j = order[slot % 8];
    const int joint = 8 + j;
    const int8_t *table = s == forward ? wkF : vtL;
    const unsigned column = s == turnRight ? j ^ 1U : j;
    const unsigned frame = (slot / 8) % pgm_read_byte(table);
    const int goal = int8_t(pgm_read_byte(s == restore ? up+4+joint : table+4+8*frame+column));
    if (!motionInputs(epoch,false)) return true;
    if (!flynose::searchEligible()) { abort(epoch,radio); return true; }
    if (searchStep(epoch) != s) return true;
    lastWrite = millis();
    powered = true;
    calibratedPWM(joint, currentAng[joint] + constrain(goal-currentAng[joint],-2,2));
    if (++slot % 8 == 0 && s == restore) {
        bool atStand = true;
        for (unsigned k=8; k<16; ++k) atStand &= currentAng[k] == int8_t(pgm_read_byte(up+4+k));
        if (atStand) searchStanding(epoch);
    }
    return true;
}
