// Test-only C ABI for calling the scanner's own parser on delivered HCI payloads.
#include "../scanner/src/enrollment.h"

extern "C" int select_enrolled(const char *first, const char *second,
                                const uint8_t *payload, size_t size) {
    Selector selectors[2]{};
    if (!parse_selector(first, selectors[0]) || !parse_selector(second, selectors[1])) {
        return -2;
    }
    return enrolled_service(payload, size, selectors);
}
