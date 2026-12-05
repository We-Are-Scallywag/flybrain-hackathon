#pragma once

#include "../../../scanner/src/enrollment.h"
#include <algorithm>
#include <cstdint>
#include <cstring>

namespace usbpair {
struct Pair {
    Selector target{}, decoy{};
    uint8_t targetChannels[3]{}, decoyChannels[3]{};
};

using Hash = bool (*)(const uint8_t *, size_t, uint8_t *);

inline bool channels(const Selector &selector, Hash sha256, uint8_t (&out)[3]) {
    // Match model_export.channels: SHA256("uuid:" + canonical lowercase text),
    // distinct big-endian uint16 digest words modulo the 53 model glomeruli.
    char token[42] = "uuid:";
    std::memcpy(token + 5, selector.text, sizeof(selector.text));
    uint8_t digest[32];
    if (!sha256(reinterpret_cast<const uint8_t *>(token), sizeof(token) - 1, digest))
        return false;
    unsigned count = 0;
    for (unsigned i = 0; i < sizeof(digest); i += 2) {
        uint8_t channel = ((uint16_t(digest[i]) << 8) | digest[i + 1]) % 53;
        if (std::find(out, out + count, channel) == out + count) {
            out[count++] = channel;
            if (count == 3)
                return true;
        }
    }
    return false;
}

inline bool decode(char *line, size_t len, Hash sha256, Pair &out) {
    constexpr char prefix[] = "ENROLL ";
    constexpr char nil[] = "00000000-0000-0000-0000-000000000000";
    if (len != 80 || std::memcmp(line, prefix, 7) != 0 || line[43] != ' ')
        return false;
    line[43] = '\0';
    Pair candidate;
    if (!parse_selector(line + 7, candidate.target) ||
        !parse_selector(line + 44, candidate.decoy) ||
        !std::strcmp(candidate.target.text, candidate.decoy.text) ||
        !std::strcmp(candidate.target.text, nil) || !std::strcmp(candidate.decoy.text, nil) ||
        !channels(candidate.target, sha256, candidate.targetChannels) ||
        !channels(candidate.decoy, sha256, candidate.decoyChannels))
        return false;
    // The circuit clamps an unordered set: permuting the same channels is also ambiguous.
    if (std::is_permutation(candidate.targetChannels, candidate.targetChannels + 3,
                            candidate.decoyChannels))
        return false;
    out = candidate;
    return true;
}

enum class Status { partial, rejected, accepted };
class Reader {
    char line[82]{};
    unsigned length = 0;
    bool bad = false;

  public:
    Status push(uint8_t byte, Hash sha256, Pair &out) {
        if (byte != '\n') {
            if (length >= sizeof(line) - 1 || (byte != '\r' && (byte < 32 || byte > 126)))
                bad = true;
            else
                line[length++] = char(byte);
            return Status::partial;
        }
        if (length && line[length - 1] == '\r')
            --length;
        line[length] = '\0';
        bool ok = !bad && decode(line, length, sha256, out);
        length = 0;
        bad = false;
        return ok ? Status::accepted : Status::rejected;
    }
};
} // namespace usbpair
