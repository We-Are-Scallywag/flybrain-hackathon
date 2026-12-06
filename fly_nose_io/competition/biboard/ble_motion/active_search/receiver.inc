// Appends integration tests to V2's native receiver fixture in a temporary build.
static void driveSearchOnce(int direction, unsigned trip) {
    using namespace motionlink;
    reachReady();
    assert(cmd(14));
    wirelessMotionTick(); // starts scanner
    unsigned base = clockMs;
    unsigned first = writes, gaitAt = 0, prevWrites = writes, previousAt = 0;
    bool sawTurn = false, stopped = false;
    for (unsigned i=1; i<=14500; ++i) {
        ++clockMs;
        imu();
        if (!(trip==2 && gaitAt) && i%25==0) cmd(6);
        const int rssi = gaitAt && clockMs-gaitAt>active_search::moveMs ? -66+4*direction : -66;
        if (i%35==0 && !(trip==3 && gaitAt)) {
            radioSamples(rssi,-82);
            searchPacket(clockMs,0,rssi);
            searchPacket(clockMs,1,-82);
        }
        if (i >= 2500 && (i-1000)%1500==0) {
            // The real sensor packet window closes 1,000 ms before model publication.
            const auto end = clockMs - 1000;
            assert(classifier.publish(clockMs,end,true,end-5));
        }
        if (trip==1 && gaitAt && clockMs-gaitAt==45) { invalidate(); stopped = true; }
        if (trip==4 && gaitAt && clockMs-gaitAt==25) rawAdc=2613;
        if (trip==5 && gaitAt && clockMs-gaitAt==25) { radioSamples(-75,-55); radioSamples(-75,-55); }
        if (trip==6 && gaitAt && clockMs-gaitAt==25) observe(clockMs,18,0,96,0);
        if (trip==7 && gaitAt && clockMs-gaitAt==25) killAt=writes+1;
        const auto previous = writes;
        wirelessMotionTick();
        if (i < 4000) assert(writes == first); // both qualifying windows precede any gait
        assert(writes-previous<=1); // one joint maximum; no slew catch-up
        if (writes>prevWrites) {
            constexpr int expectedOrder[] = {8, 10, 9, 11, 12, 14, 13, 15};
            assert(maxDelta <= 2);
            if (writes - first <= 8) assert(lastWriteJoint == expectedOrder[writes - first - 1]);
            assert(!stopped && (!previousAt || clockMs-previousAt>=4));
            prevWrites = writes; previousAt=clockMs;
        }
        uint8_t page[17];
        encodeSearch(page);
        if (page[1]==active_search::forward && writes>first && !gaitAt) gaitAt=clockMs;
        if (page[1]==active_search::turnLeft) sawTurn=true;
        const auto g=snapshot();
        if (stopped || (trip==7 && !g.owns())) { assert(!powered && !g.owns()); return; }
        if (!g.working()) {
            wirelessMotionTick();
            assert(!powered && gaitAt && clockMs-base < 14500);
            if (trip==2) assert(g.outcome==lost_heartbeat);
            else if (trip==3 || trip==5) assert(g.outcome==radio);
            else if (trip==4) assert(g.outcome==power);
            else if (trip==6) assert(g.outcome==sensor);
            else { assert(g.phase==done); assert(sawTurn == (direction<0)); }
            return;
        }
    }
    assert(false);
}
int main() {
    v2_cases();
    // Exact cadence gap that stopped the previous candidate during its first dwell.
    flynose::Gate g;
    assert(g.arm(0));
    assert(g.publish(4000,3000,true,2990));
    assert(g.publish(5500,4500,true,4490));
    assert(g.trailEligible(6499) && !g.trailEligible(6500));
    assert(g.searchEligible(6999));
    assert(g.publish(7000,6000,true,5990));
    assert(g.searchEligible(8999) && !g.searchEligible(9000));
    assert(g.publish(8500,7500,false,-1)); // explicit non-target overrides older valid result
    assert(!g.searchEligible(8500));
    driveSearchOnce(1,0);
    driveSearchOnce(-1,0);
    for (unsigned fault=1; fault<=7; ++fault) driveSearchOnce(1,fault);
    std::puts("staged V2 hook regression plus search PWM, mirror, STOP, heartbeat, dropout, rail, decoy, IMU, mid-frame disconnect passed");
}
