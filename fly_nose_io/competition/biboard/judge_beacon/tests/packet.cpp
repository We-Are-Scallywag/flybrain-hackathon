#include "../src/advertisement.h"
#include <cstdio>
#include <cstring>
int main() {
    Selector enrolled[2];
    for (unsigned i=0;i<2;++i) {
        if (!parse_selector(beacon::sessions[i],enrolled[i])) return 1;
    }
    for (unsigned i=0;i<2;++i) {
        uint8_t bytes[21];
        if (!beacon::payload(i,bytes) || enrolled_service(bytes,sizeof(bytes),enrolled) != int(i))
            return 2;
        for (auto octet:bytes) std::printf("%02x",octet);
        std::putchar('\n');
    }
    uint8_t invalid[21];
    return beacon::payload(2,invalid) ? 3 : 0;
}
