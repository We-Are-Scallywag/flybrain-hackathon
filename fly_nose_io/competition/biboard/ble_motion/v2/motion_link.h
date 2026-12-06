#pragma once
#include "diagnostic.h"
namespace motionlink {
bool submit(uint8_t op, uint32_t now);
void invalidate();
bool owns();
uint8_t phaseCode();
uint8_t lastOutcome();
Gate snapshot();
void observe(uint32_t t, float pitch, float roll, float gravity2, int exception);
bool guardInputs(uint32_t epoch, uint32_t sampled, int adc, bool stockLow, uint16_t local);
void encodeTrip(uint8_t *out, bool imuPage);
void window(unsigned end, unsigned target, unsigned decoy, unsigned selected, float targetScore,
            float decoyScore);
void encodeWindow(uint8_t *out);
void ackTarget(uint32_t epoch);
void ackRest(uint32_t epoch);
void ackStand(uint32_t epoch);
void abort(uint32_t epoch, Outcome why);
} // namespace motionlink
