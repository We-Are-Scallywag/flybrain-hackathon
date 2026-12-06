#pragma once
#include <cstdint>
namespace remote {
struct Power {
    uint16_t mv = UINT16_MAX;
    uint32_t railMs = 0, flagMs = 0;
    bool hasMv = false, hasFlag = false, low = false;
    void sample(int adc, uint32_t now) {
        railMs = now; hasMv = adc > 0 && adc < 4095;
        // Petoi B10 RevDE, GPIO37. Identical fit to stock T_POWER.
        mv = hasMv ? uint16_t(1900 + (adc * 1000 + 257) / 515) : UINT16_MAX;
    }
    void flag(bool value, uint32_t now) { low = value; flagMs = now; hasFlag = true; }
    void encode(uint8_t out[12], uint32_t now) const {
        const uint32_t ra = hasMv ? now - railMs : UINT32_MAX;
        const uint32_t fa = hasFlag ? now - flagMs : UINT32_MAX;
        const bool valid = ra < 2500;
        out[0] = 1;
        out[1] = (valid ? 1 : 0) | (hasFlag && low ? 2 : 0) | (fa < 2500 ? 4 : 0);
        const uint16_t v = valid ? mv : UINT16_MAX;
        out[2] = uint8_t(v); out[3] = uint8_t(v >> 8);
        for (unsigned i=0;i<4;++i) { out[4+i] = uint8_t(ra >> (8*i)); out[8+i] = uint8_t(fa >> (8*i)); }
    }
};
}
