#pragma once
#include "../../../../scanner/src/enrollment.h"

namespace beacon {
constexpr char sessions[2][37] = {"707832c4-b2f2-4f2b-86c6-2a4950960bc3",
                                  "99967528-0625-472c-8271-6963cb45c351"};
// Legacy advertising data: Flags followed by one complete 128-bit service list.
// No scan response or connection is needed to read the selector.
inline bool payload(unsigned role, uint8_t (&out)[21]) {
    Selector service;
    if (role > 1 || !parse_selector(sessions[role], service)) return false;
    const uint8_t fields[] = {2, 0x01, 0x06, 17, 0x07};
    memcpy(out, fields, sizeof(fields));
    memcpy(out + sizeof(fields), service.little_endian, 16);
    return true;
}
}
