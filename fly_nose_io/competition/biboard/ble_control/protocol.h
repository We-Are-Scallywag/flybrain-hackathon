#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace remote {
enum class State : uint8_t { idle, running, complete, stopped, disconnected, fault, requested };
enum class Op : uint8_t { sniff = 1, stop = 2 };
enum class Result { ok, invalid, unauthorized, busy };
struct Status {
    State state = State::idle;
    uint8_t selection = 0, reason = 0;
    uint32_t endMs = 0;
    int16_t medianHalfDbm[2]{INT16_MIN, INT16_MIN};
    uint16_t counts[2]{}, scores[2]{};
    bool disconnect() {
        if (state != State::running && state != State::requested) return false;
        state = State::disconnected;
        return true;
    }
    bool accept() {
        if (state != State::requested) return false;
        state = State::running;
        return true;
    }
    void encode(uint8_t out[20], bool diagnostics) const {
        std::memset(out, 0, 20);
        out[0] = 1; out[1] = static_cast<uint8_t>(state);
        if (!diagnostics) return;
        out[2] = selection; out[3] = reason;
        for (unsigned i = 0; i < 4; ++i) {
            out[4+i] = uint8_t(endMs >> (8*i));
        }
        for (unsigned i = 0; i < 2; ++i) {
            const auto median = static_cast<uint16_t>(medianHalfDbm[i]);
            out[16+2*i] = uint8_t(median); out[17+2*i] = uint8_t(median >> 8);
            out[8+2*i] = uint8_t(counts[i]); out[9+2*i] = uint8_t(counts[i] >> 8);
            out[12+2*i] = uint8_t(scores[i]); out[13+2*i] = uint8_t(scores[i] >> 8);
        }
    }
};

inline bool tagMatches(const uint8_t *actual, const uint8_t expected[16]) {
    volatile uint8_t diff = 0;
    for (unsigned i = 0; i < 16; ++i) diff |= actual[i] ^ expected[i];
    return diff == 0;
}

inline Result validate(const uint8_t *value, size_t size, const uint8_t expectedTag[16],
                       State state, bool prepared, uint16_t offset, bool confirmedWrite) {
    if (prepared || offset || !confirmedWrite || size != 17 || (value[0] != 1 && value[0] != 2))
        return Result::invalid;
    if (!tagMatches(value + 1, expectedTag)) return Result::unauthorized;
    const bool allowed = value[0] == uint8_t(Op::sniff) ? state == State::idle : (state == State::running || state == State::requested);
    return allowed ? Result::ok : Result::busy;
}

inline uint8_t finishReason(const char *reason) {
    const char *const reasons[] = {"session_ended","scan_ended","expired","queue_overflow",
        "window_overrun","radio_init","self_test","model_alloc","enrollment","scan_start",
        "scan_config","scan_stopped","task_alloc","not_at_full_rest"};
    for (unsigned i = 0; i < sizeof(reasons)/sizeof(*reasons); ++i)
        if (!std::strcmp(reason, reasons[i])) return i + 1;
    return 255;
}
}
