// Negative control: two dwells from one stationary physical capture, no robot simulation.
#include "plan.h"
#include <iostream>

int main() {
    using namespace active_search;
    uint32_t start, t, role, count;
    int rssi;
    while (std::cin >> start >> count) {
        Plan p;
        p.start(start);
        const uint32_t second = start + dwellMs + moveMs + 300;
        // Advance the hypothetical stationary-stop clock across any packet gaps.
        // A silent second dwell must be evaluated even when its final packet never arrived.
        auto advance = [&](uint32_t now) {
            if (now >= start + dwellMs && p.step == dwell && p.entered == start)
                p.tick(start + dwellMs);
            if (now >= second && p.step == forward && p.moves == 1) {
                p.tick(start + dwellMs + moveMs);
                p.atStand(second);
            }
        };
        for (unsigned i=0; i<count; ++i) {
            if (!(std::cin >> t >> role >> rssi)) return 2;
            advance(t);
            p.packet(t,role,rssi);
        }
        advance(second + dwellMs);
        p.tick(second + dwellMs);
        std::cout << start << " " << unsigned(p.step) << " " << unsigned(p.reason) << "\n";
    }
}
