// Included inside motionlink with the existing motion lock, Gate and diagnostic latch.
static active_search::Plan search;
static uint32_t searchOwner = 0;
void searchPacket(uint32_t measured, unsigned role, int rssi) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == searchOwner && gate.gait == 14 && gate.phase == pulse)
        search.packet(measured,role,rssi);
    portEXIT_CRITICAL(&lock);
}
active_search::Step searchStep(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    const uint32_t now = millis();
    advance(now);
    if (gate.epoch == epoch && gate.gait == 14 && gate.phase == pulse) {
        if (searchOwner != epoch) { search.start(now); searchOwner = epoch; }
        search.tick(now);
        if (search.step == active_search::done) {
            gate.enter(done,now);
            gate.outcome = pulse_complete;
        } else if (search.step == active_search::failed) {
            gate.fail(search.reason == active_search::deadline ? session_timeout : radio);
            firstTrip.freeze(gate, latest, pulse, now);
        }
    }
    const auto s = gate.epoch == epoch && gate.phase == pulse ? search.step : active_search::idle;
    portEXIT_CRITICAL(&lock);
    return s;
}
void searchStanding(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch && gate.phase == pulse && searchOwner == epoch)
        search.atStand(millis());
    portEXIT_CRITICAL(&lock);
}
void encodeSearch(uint8_t *out) {
    portENTER_CRITICAL(&lock);
    out[0] = 1; out[1] = search.step; out[2] = search.reason;
    out[3] = search.moves; out[4] = search.tumbles;
    for (unsigned i=0; i<2; ++i) {
        out[5+i] = search.bins[i].n; out[7+i] = search.bins[i].second;
        const int16_t vals[] = {int16_t(search.latest[i]),int16_t(search.delta2[i])};
        for (unsigned j=0;j<2;++j) {
            const unsigned offset=9+4*j+2*i;
            out[offset]=uint8_t(vals[j]); out[offset+1]=uint8_t(uint16_t(vals[j])>>8);
        }
    }
    portEXIT_CRITICAL(&lock);
}
