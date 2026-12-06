#pragma once

#include "../../../scanner/src/enrollment.h"
#include "circuit.h"

namespace fly {
constexpr unsigned windowMs = 500, capacity = 128;
struct Packet {
    uint32_t ms;
    uint8_t id;
    int8_t rssi;
};

inline int selectAdvertisement(const uint8_t *ad, size_t length, int rssi,
                               const Selector (&ids)[2]) {
    return length <= 31 && rssi >= -127 && rssi <= 20 ? enrolled_service(ad, length, ids) : -1;
}

struct Window {
    Packet raw[capacity];
    unsigned size = 0;
    uint32_t end = 0;
    // Bounded workspace for exact median; the input contains only the two enrolled IDs.
    bool median(unsigned id, unsigned &count, double &result) const {
        int8_t values[capacity];
        count = 0;
        for (unsigned k = 0; k < size; ++k)
            if (raw[k].id == id)
                values[count++] = raw[k].rssi;
        if (!count)
            return false;
        std::sort(values, values + count);
        result = (values[(count - 1) / 2] + values[count / 2]) * .5;
        return true;
    }
};

enum class Close { waiting, ready, overrun };
class Queue {
    Packet buffer[capacity];
    unsigned head = 0, size = 0;
    uint32_t nextEnd = windowMs;

  public:
    bool push(uint32_t ms, unsigned id, int rssi) {
        if (size == capacity)
            return false;
        buffer[(head + size) % capacity] = {ms, uint8_t(id), int8_t(rssi)};
        ++size;
        return true;
    }
    Close close(uint32_t ms, Window &out) {
        if (ms < nextEnd)
            return Close::waiting;
        if (ms - nextEnd >= windowMs)
            return Close::overrun;
        out.size = 0;
        out.end = nextEnd;
        while (size && buffer[head].ms < nextEnd) {
            out.raw[out.size++] = buffer[head];
            head = (head + 1) % capacity;
            --size;
        }
        nextEnd += windowMs;
        return Close::ready;
    }
};

enum class Selection { none, teaching, target, decoy, tie };
struct Decision {
    Selection selected = Selection::none;
    bool forward = false;
    unsigned counts[2]{};
    double scores[2]{}, levels[2]{};
};

class Responder {
    Circuit network;
    Mask taught, target, decoy;

  public:
    bool selfTest() {
        Mask learned, observed;
        for (unsigned i = 0; i < sizeof(weights::referencePresent) / sizeof(bool); ++i) {
            network.infer(weights::referencePresent[i], weights::referenceMedian[i],
                          weights::referenceChannels + 3 * i, observed);
            if (i == 0)
                learned = observed;
            if (std::memcmp(observed.bits, weights::referenceBits + i * maskBytes, maskBytes) !=
                    0 ||
                std::abs(score(observed, learned) - weights::referenceScore[i]) > 1e-5)
                return false;
        }
        return true;
    }
    Decision evaluate(const Window &window, const uint8_t targetChannels[3],
                      const uint8_t decoyChannels[3]) {
        Decision d;
        bool targetSeen = window.median(0, d.counts[0], d.levels[0]);
        bool decoySeen = window.median(1, d.counts[1], d.levels[1]);
        network.infer(targetSeen, d.levels[0], targetChannels, target);
        if (!taught.count) {
            if (targetSeen && target.count) {
                taught = target;
                d.selected = Selection::teaching;
            }
            return d;
        }
        // Missing and zero-drive observations always exclude forward intent.
        network.infer(decoySeen, d.levels[1], decoyChannels, decoy);
        d.scores[0] = score(target, taught);
        d.scores[1] = score(decoy, taught);
        const bool t = targetSeen && d.scores[0] >= .5;
        const bool other = decoySeen && d.scores[1] >= .5;
        if (t && other && d.scores[0] == d.scores[1])
            d.selected = Selection::tie;
        else if (t && (!other || d.scores[0] > d.scores[1]))
            d.selected = Selection::target;
        else if (other)
            d.selected = Selection::decoy;
        d.forward = d.selected == Selection::target;
        return d;
    }
};
} // namespace fly
