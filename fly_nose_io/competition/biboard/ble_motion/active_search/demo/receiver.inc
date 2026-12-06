static void demoCases() {
    using namespace motionlink;
    const auto measured = [](float pitch, float roll, float accel) {
        observe(clockMs, pitch, roll, accel * accel, 0);
    };
    // One captured 2626-count (6.999 V) dip cannot authorize a write.
    // Both resamples must pass. Real low voltage, sensor rails and stock flags stop.
    unsigned reads=0, pauses=0;
    auto checkRail = [&](int first, bool low, int second, int third) {
        reads=0; pauses=0;
        return confirmRailSample(first, low, [&]{return ++reads==1?second:third;}, [&]{++pauses;});
    };
    assert(railOK(checkRail(2626,false,2750,2800),false) && reads==2 && pauses==2);
    assert(!railOK(checkRail(2626,false,2626,2800),false) && reads==1);
    assert(!railOK(checkRail(2626,false,2800,2613),false) && reads==2);
    assert(!railOK(checkRail(2400,false,3000,3000),false) && reads==0);
    assert(!railOK(checkRail(2626,true,3000,3000),true) && reads==0);
    assert(!railOK(checkRail(4095,false,3000,3000),false) && reads==0);
    // Floor observation #1: standing, with healthy tilt and a high acceleration norm.
    reachQualified();
    assert(cmd(13));
    measured(-3.35f, 2.44f, 12.591f);
    assert(snapshot().phase == standing);
    measured(5.30f, 7.19f, 6.178f);
    assert(snapshot().phase == standing);
    measured(18, 0, 12.591f);
    assert(snapshot().phase == fault);
    // Floor observation #2: ready, before any gait. A fresh normal sample
    // is required before an input that qualifies the target can start movement.
    reachReady();
    measured(-7.10f, -1.63f, 13.018f);
    assert(snapshot().phase == ready && !cmd(7));
    assert(cmd(14));
    ackTarget(snapshot().epoch);
    assert(snapshot().phase == waitingTarget);
    imu();
    ackTarget(snapshot().epoch);
    assert(snapshot().phase == pulse);
    measured(0, 0, 13.018f);
    assert(snapshot().phase == fault);
    reachQualified();
    assert(cmd(13));
    measured(0, 0, 3.0f);
    assert(snapshot().phase == fault);
    reachQualified();
    assert(cmd(13));
    measured(0, 0, 21.0f);
    assert(snapshot().phase == fault);
    // The dedicated demo opcode starts the scanner during leveling. No gait
    // and no leg writes happen from scanning or target evidence alone.
    reset();
    assert(cmd(3));
    wirelessMotionTick();
    imu();
    assert(cmd(15));
    const unsigned origin = clockMs, beforeWrites = writes;
    wirelessMotionTick();
    assert(classifier.running(clockMs) && snapshot().phase == leveling);
    for (unsigned i=1; i<=4010; i++) {
        ++clockMs;
        imu();
        if (i % 50 == 0) assert(cmd(6));
        if (i % 40 == 0) radioSamples();
        if (i == 1600 || i == 3100)
            assert(classifier.publish(clockMs, origin + i - 100, true, clockMs - 105));
        wirelessMotionTick();
    }
    assert(snapshot().phase == qualified && writes == beforeWrites);
    invalidate();
    wirelessMotionTick();
    assert(!classifier.running(clockMs));
    std::puts("Demo: both measured stand events, gait interlock and parallel sensing passed.");
}
