#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

struct Selector {
    char text[37];
    uint8_t little_endian[16];
};

inline bool parse_selector(const char *text, Selector &out) {
    if (strlen(text) != 36) return false;
    size_t nibble = 0;
    for (size_t i = 0; i < 36; ++i) {
        char c = text[i];
        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (c != '-') return false;
            continue;
        }
        int value;
        if (c >= '0' && c <= '9') value = c - '0';
        else if (c >= 'a' && c <= 'f') value = c - 'a' + 10;
        else return false;
        uint8_t &octet = out.little_endian[15 - nibble / 2];
        if ((nibble++ % 2) == 0) octet = value << 4;
        else octet |= value;
    }
    memcpy(out.text, text, sizeof(out.text));
    return true;
}

// Return one unambiguous enrolled 128-bit service, or -1. No device address,
// name, manufacturer payload, solicited service, or GATT connection is used.
inline int enrolled_service(const uint8_t *ad, size_t length, const Selector (&ids)[2]) {
    int found = -1;
    size_t offset = 0;
    while (offset < length) {
        size_t field_size = ad[offset++];
        if (!field_size) break;  // End of significant advertising data.
        if (field_size > length - offset) return -1;
        uint8_t type = ad[offset];
        if (type == 0x06 || type == 0x07) {
            if ((field_size - 1) % 16) return -1;
            for (size_t i = 1; i < field_size; i += 16) {
                for (int id = 0; id < 2; ++id) {
                    if (memcmp(ad + offset + i, ids[id].little_endian, 16) == 0) {
                        if (found != -1 && found != id) return -1;
                        found = id;
                    }
                }
            }
        }
        offset += field_size;
    }
    return found;
}
