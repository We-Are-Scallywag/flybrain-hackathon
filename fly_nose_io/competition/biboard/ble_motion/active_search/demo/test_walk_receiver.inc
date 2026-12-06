enum class Trial { walk, targetSilent, wrongWinner, near, localStop, tilt, lowRail,
                   noHeartbeats, disconnected, noTarget };

static void driveTrial(Trial trial) {
    using namespace motionlink;
    reset();
    flynose::walkEvidence = flynose::WalkEvidence{};
    flynose::followGate = flynose::FollowGate{};
    flynose::contactGate = flynose::ContactGate{};
    fly::Queue fifo;
    fly::Responder model{};
    assert(cmd(3));
    wirelessMotionTick();
    imu();
    assert(cmd(15));
    wirelessMotionTick();
    const uint32_t start = clockMs;
    unsigned firstFrame = 0, lastTarget = 0, injectedAt = 0, frames = 0, nearWindows = 0;
    unsigned framesAtWinner = 0, admittedAt = 0;
    for (unsigned elapsed = 1; elapsed <= 20500; ++elapsed) {
        clockMs = start + elapsed;
        const bool inject = firstFrame && elapsed >= firstFrame + 40;
        if (inject && !injectedAt) injectedAt = elapsed;
        if (inject && trial == Trial::tilt) observe(clockMs, 25, 0, 9.81f * 9.81f, 0);
        else imu();
        if (elapsed % 50 == 0 && !(inject && trial == Trial::noHeartbeats))
            cmd(6);
        if (elapsed % 30 == 5) {
            for (unsigned role = 0; role < 2; ++role) {
                if (role == 0 && (trial == Trial::noTarget || (inject && trial == Trial::targetSilent)))
                    continue;
                // The decoy is always physically louder than the target.
                const int rssi = role == 1 ? -48 :
                    (trial == Trial::near && elapsed >= 6000 ? -52 : -65);
                assert(fifo.push(elapsed, role, rssi));
                pairs.push(role, clockMs, rssi);
                searchPacket(clockMs, role, rssi);
                if (role == 0) lastTarget = elapsed;
            }
        }
        if (elapsed % fly::windowMs == 0) {
            fly::Window window;
            assert(fifo.close(elapsed, window) == fly::Close::ready);
            auto decision = model.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);
            if (inject && trial == Trial::wrongWinner) {
                // Deliberate classified-window fault, after running the actual model.
                decision.selected = fly::Selection::decoy;
                decision.scores[0] = .25;
                decision.scores[1] = .9;
                framesAtWinner = frames;
            } else if (trial != Trial::noTarget && !(inject && trial == Trial::targetSilent)) {
                assert(decision.selected == (elapsed == fly::windowMs ?
                       fly::Selection::teaching : fly::Selection::target));
                assert(decision.levels[1] > decision.levels[0]);
            }
            flynose::publishDecision(window, decision, start);
            nearWindows = flynose::walkEvidence.nearWindows;
        }
        if (snapshot().phase == qualified) assert(cmd(13));
        if (snapshot().phase == ready) assert(cmd(14));
        if (inject && injectedAt == elapsed) {
            if (trial == Trial::lowRail) rawAdc = 2200;
            if (trial == Trial::localStop) q.tripOnce = true;
            if (trial == Trial::disconnected) killAt = writes + 3;
        }
        wirelessMotionTick();
        const auto gate = snapshot();
        uint8_t page[19];
        encodeSearch(page);
        frames = page[17] | (unsigned(page[18]) << 8);
        assert(page[0] == 2);
        if (gate.phase == pulse && !admittedAt) admittedAt = elapsed;
        if (frames && !firstFrame) firstFrame = elapsed;
        if (!gate.working()) {
            wirelessMotionTick();
            assert(!powered);
            if (trial == Trial::noTarget) {
                assert(!admittedAt && !frames && gate.outcome == session_timeout);
            } else {
                assert(admittedAt && firstFrame >= admittedAt + active_search::dwellMs);
                assert(!pairs.eligible(clockMs)); // the former packet-power rule would reject
                if (trial == Trial::walk) {
                    assert(gate.phase == done && page[2] == active_search::ambiguous);
                    assert(page[3] == 1 && frames == 150);
                } else if (trial == Trial::near) {
                    assert(gate.phase == done && page[2] == active_search::near && nearWindows >= 2);
                    assert(frames > 0 && frames < 150);
                } else if (trial == Trial::wrongWinner) {
                    assert(gate.outcome == radio && framesAtWinner > 0 && frames == framesAtWinner);
                } else if (trial == Trial::targetSilent) {
                    assert(gate.outcome == radio && elapsed <= lastTarget + 750);
                } else if (trial == Trial::noHeartbeats) {
                    assert(gate.outcome == lost_heartbeat && elapsed <= injectedAt + beatMs);
                } else if (trial == Trial::disconnected) {
                    assert(!gate.owns() && killAt == writes && gate.outcome == stopped);
                } else if (trial == Trial::tilt) {
                    assert(gate.outcome == sensor && elapsed == injectedAt);
                } else if (trial == Trial::lowRail) {
                    assert(gate.outcome == power && elapsed == injectedAt);
                } else {
                    assert(gate.outcome == local_interlock && elapsed == injectedAt);
                }
            }
            const unsigned atStop = writes;
            for (unsigned wait = 0; wait < 800; ++wait, ++clockMs) wirelessMotionTick();
            encodeSearch(page);
            assert(writes == atStop && (page[17] | (unsigned(page[18]) << 8)) == frames);
            std::printf("trial %u: first_frame=%u elapsed=%u forward_frames=%u outcome=%u reason=%u\n",
                        unsigned(trial), firstFrame, elapsed, frames, unsigned(gate.outcome), page[2]);
            return;
        }
    }
    assert(false && "trial exceeded the entire receiver session deadline");
}

int main() {
    for (auto trial : {Trial::walk, Trial::targetSilent, Trial::wrongWinner, Trial::near,
                       Trial::localStop, Trial::tilt, Trial::lowRail, Trial::noHeartbeats,
                       Trial::disconnected, Trial::noTarget})
        driveTrial(trial);
    std::puts("PASS: staged receiver, model, real OpenCat gait and terminal evidence");
}
