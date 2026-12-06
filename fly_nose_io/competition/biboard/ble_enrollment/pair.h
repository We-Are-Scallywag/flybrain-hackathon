#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace scentpair {
struct Pair {
    char uuid[2][37]{};
    uint8_t channels[2][3]{};
};

// GATT UUID fields use RFC 9562 byte order. GAP AD fields are reversed by
// the existing parse_selector when the scanner initializes its two selectors.
inline bool format(const uint8_t raw[16], char out[37]) {
    constexpr char hex[] = "0123456789abcdef";
    size_t pos = 0;
    uint8_t nonzero = 0;
    for (size_t i = 0; i < 16; ++i) {
        if (i == 4 || i == 6 || i == 8 || i == 10) out[pos++] = '-';
        out[pos++] = hex[raw[i] >> 4];
        out[pos++] = hex[raw[i] & 15];
        nonzero |= raw[i];
    }
    out[pos] = 0;
    return nonzero != 0;
}
inline bool selectChannels(const uint8_t digest[32], uint8_t out[3]) {
    size_t count = 0;
    for (size_t i = 0; i < 32; i += 2) {
        const uint8_t item = ((unsigned(digest[i]) << 8) | digest[i+1]) % 53;
        bool seen = false;
        for (size_t j=0; j<count; ++j) seen |= out[j] == item;
        if (!seen) out[count++] = item;
        if (count == 3) return true;
    }
    return false;
}
template<class Sha256>
bool makePair(const uint8_t raw[32], Pair& out, Sha256 hash) {
    if (!std::memcmp(raw, raw+16, 16)) return false;
    Pair candidate;
    for (size_t i=0; i<2; ++i) {
        if (!format(raw + 16*i, candidate.uuid[i])) return false;
        uint8_t input[41] = {'u','u','i','d',':'};
        std::memcpy(input+5, candidate.uuid[i], 36);
        uint8_t digest[32];
        if (!hash(input, sizeof(input), digest) || !selectChannels(digest, candidate.channels[i]))
            return false;
    }
    out = candidate;
    return true;
}

enum class Result { staged, verified, invalid, unauthenticated, cryptoError };
class Transaction {
    uint8_t bytes_[32]{};
    unsigned count_ = 0;
public:
    void reset() { count_ = 0; }

    template<class Hmac256, class Sha256>
    Result write(const uint8_t *frame, size_t size, const uint8_t challenge[16],
                 Pair& out, Hmac256 hmac, Sha256 hash) {
        if (size == 17 && frame[0] == 1) {
            std::memcpy(bytes_, frame+1, 16);
            count_ = 1;
            return Result::staged;
        }
        if (size == 17 && frame[0] == 2 && count_ == 1) {
            std::memcpy(bytes_+16, frame+1, 16);
            count_ = 2;
            return Result::staged;
        }
        bool commit = size == 17 && frame[0] == 3 && count_ == 2;
        reset(); // each complete or malformed transaction requires two new fragments
        if (!commit) return Result::invalid;
        constexpr char domain[] = "FlyNoseEnroll1";
        uint8_t input[sizeof(domain)-1 + 16 + 32];
        std::memcpy(input, domain, sizeof(domain)-1);
        std::memcpy(input+sizeof(domain)-1, challenge, 16);
        std::memcpy(input+sizeof(domain)-1+16, bytes_, 32);
        uint8_t digest[32];
        if (!hmac(input, sizeof(input), digest)) return Result::cryptoError;
        volatile uint8_t diff = 0;
        for (size_t i=0; i<16; ++i) diff |= digest[i] ^ frame[1+i];
        if (diff) return Result::unauthenticated;
        return makePair(bytes_, out, hash) ? Result::verified : Result::invalid;
    }
};

// Guard with the same lock as scanner arm. Readers access value only after freeze.
class Registry {
    Pair pair_{};
    bool frozen_ = false, custom_ = false;
public:
    bool install(const Pair& pair) {
        if (frozen_) return false;
        pair_ = pair;
        custom_ = true;
        return true;
    }
    void freeze() { frozen_ = true; }
    const Pair* active() const { return custom_ ? &pair_ : nullptr; }
};
}
