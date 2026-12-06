#include <Arduino.h>
#include "motion_link.h"
namespace motionlink {
static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
static Gate gate;
struct Evidence {
    uint32_t end = 0;
    uint16_t target = 0, decoy = 0, n = 0, targetScore = 0, decoyScore = 0;
    uint8_t selection = 0, wins = 0;
};
static Evidence evidence;
void window(unsigned end, unsigned target, unsigned decoy, unsigned selected, float targetScore, float decoyScore) {
    portENTER_CRITICAL(&lock);
    if (gate.gait == 11 && (gate.phase == waitingTarget || gate.phase == pulse)) {
        evidence.end = end;
        evidence.target = target;
        evidence.decoy = decoy;
        evidence.selection = selected;
        if (selected == 2 && evidence.wins < 255) ++evidence.wins;
        if (evidence.n < 65535) ++evidence.n;
        evidence.targetScore = uint16_t(fmaxf(0.f, fminf(1.f, targetScore)) * 10000.f + .5f);
        evidence.decoyScore = uint16_t(fmaxf(0.f, fminf(1.f, decoyScore)) * 10000.f + .5f);
    }
    portEXIT_CRITICAL(&lock);
}
void encodeWindow(uint8_t *out) {
    portENTER_CRITICAL(&lock);
    const auto e = evidence;
    portEXIT_CRITICAL(&lock);
    for (unsigned i=0; i<4; ++i) out[4+i] = uint8_t(e.end >> (8*i));
    auto u16 = [&](unsigned i, uint16_t v) { out[i] = uint8_t(v); out[i+1] = uint8_t(v >> 8); };
    u16(8,e.target); u16(10,e.decoy);
    out[12] = e.selection; out[13] = e.wins;
    u16(14,e.n); u16(16,e.targetScore); u16(18,e.decoyScore);
}
bool submit(uint8_t op, uint32_t now) {
    portENTER_CRITICAL(&lock);
    bool allowed = millis() - now < freshMs && gate.submit(op, millis());
    if (allowed && (op == 3 || op == 11)) evidence = Evidence{};
    portEXIT_CRITICAL(&lock);
    return allowed;
}
void invalidate() { portENTER_CRITICAL(&lock); gate.invalidate(); portEXIT_CRITICAL(&lock); }
bool owns() { portENTER_CRITICAL(&lock); bool owned = gate.owns(); portEXIT_CRITICAL(&lock); return owned; }
Gate snapshot() {
    portENTER_CRITICAL(&lock);
    gate.advance(millis());
    Gate copy = gate;
    portEXIT_CRITICAL(&lock);
    return copy;
}
uint8_t phaseCode() { return snapshot().phase; }
uint8_t lastOutcome() { return snapshot().outcome; }
void observe(uint32_t t, bool valid) {
    portENTER_CRITICAL(&lock);
    const uint32_t now = millis();
    gate.observe(now, valid && now - t <= 20);
    portEXIT_CRITICAL(&lock);
}
void ackTarget(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch) gate.targetConfirmed(millis());
    portEXIT_CRITICAL(&lock);
}
void ackRest(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch) gate.restConfirmed(millis());
    portEXIT_CRITICAL(&lock);
}
void ackStand(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch) gate.standConfirmed(millis());
    portEXIT_CRITICAL(&lock);
}
void abort(uint32_t epoch, Outcome why) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch && gate.working()) gate.fail(why);
    portEXIT_CRITICAL(&lock);
}
}
