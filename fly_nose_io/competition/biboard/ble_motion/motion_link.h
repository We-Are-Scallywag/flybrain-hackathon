#pragma once
#include "gate.h"
namespace motionlink {
bool submit(uint8_t op, uint32_t now);
void invalidate();
bool owns();
uint8_t phaseCode();
uint8_t lastOutcome();
Gate snapshot();
void observe(uint32_t t, bool valid);
void window(unsigned end, unsigned target, unsigned decoy, unsigned selected, float targetScore, float decoyScore);
void encodeWindow(uint8_t *out);
void ackTarget(uint32_t epoch);
void ackRest(uint32_t epoch);
void ackStand(uint32_t epoch);
void abort(uint32_t epoch, Outcome why);
}
