#pragma once

#include "model.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace fly {
constexpr unsigned cells = sizeof(weights::KC) / sizeof(weights::KC[0]);
constexpr unsigned maskBytes = (cells + 7) / 8;

struct Mask {
    uint8_t bits[maskBytes]{};
    unsigned count = 0;
    bool on(unsigned i) const { return (bits[i / 8] >> (i % 8)) & 1; }
};

class Circuit {
    float rates[weights::n], inputs[weights::n];

    void clampOrns(float level, const uint8_t channels[3]) {
        for (unsigned i = 0; i < sizeof(weights::ORN) / sizeof(weights::ORN[0]); ++i) {
            int g = weights::ornGlom[i];
            rates[weights::ORN[i]] =
                (g == channels[0] || g == channels[1] || g == channels[2]) ? level : 0;
        }
    }

  public:
    void infer(bool present, double median, const uint8_t channels[3], Mask &out) {
        const float level = present ? std::min(1., std::max(0., (median + 100.) / 50.)) : 0.;
        // Zero input is a fixed point of the zero-initialized, rectified circuit.
        if (level == 0) {
            out = Mask{};
            return;
        }
        std::memset(rates, 0, sizeof(rates));
        clampOrns(level, channels);
        for (unsigned tick = 0; tick < weights::steps; ++tick) {
            double pn = 0.;
            for (auto j : weights::PN)
                pn += rates[j];
            double norm = std::min(weights::maxNorm, weights::pnRef / std::max(pn, 1e-6));
            for (unsigned j = 0; j < weights::n; ++j) {
                float sum = 0.0f;
                for (unsigned e = weights::offset[j]; e < weights::offset[j + 1]; ++e)
                    sum += weights::weight[e] * rates[weights::pre[e]];
                inputs[j] = sum;
            }
            for (auto j : weights::KC)
                inputs[j] = float(double(inputs[j]) * norm);
            for (unsigned j = 0; j < weights::n; ++j) {
                float scaled = inputs[j] * weights::gain[j];
                float shifted = scaled - weights::theta[j];
                double activation = std::min(weights::maxRate, std::max(0., double(shifted)));
                rates[j] = float((1. - weights::leak) * rates[j] + weights::leak * activation);
            }
            clampOrns(level, channels);
        }
        out = Mask{};
        for (unsigned k = 0; k < cells; ++k) {
            if (rates[weights::KC[k]] > 0) {
                out.bits[k / 8] |= uint8_t(1u << (k % 8));
                ++out.count;
            }
        }
    }
};

inline double score(const Mask &active, const Mask &taught) {
    double mass = 0., reference = 0., overlap = 0.;
    for (unsigned i = 0; i < cells; ++i) {
        double w = weights::kcWeight[i];
        if (active.on(i))
            mass += w;
        if (taught.on(i))
            reference += w;
        if (active.on(i) && taught.on(i))
            overlap += w;
    }
    return (mass && reference) ? overlap / std::sqrt(mass * reference) : 0.;
}
} // namespace fly
