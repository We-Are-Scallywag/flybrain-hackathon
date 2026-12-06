// In-memory harness for production enrollment, advertisement parsing and model response.
#include "../src/pair.h"
#include "window.h"
#include <openssl/sha.h>
#include <iostream>

namespace {
bool hash(const uint8_t *data, size_t size, uint8_t *digest) {
    return SHA256(data, size, digest) != nullptr;
}
bool inject(const Selector (&ids)[2], int role, int rssi, unsigned at, fly::Queue &fifo) {
    uint8_t ad[18] = {17, 7};
    std::memcpy(ad + 2, ids[role].little_endian, 16);
    const int selected = fly::selectAdvertisement(ad, sizeof(ad), rssi, ids);
    return selected == role && fifo.push(at, selected, rssi);
}
bool verifyCircuit(const usbpair::Pair &pair) {
    Selector ids[2] = {pair.target, pair.decoy};
    fly::Responder responder;
    fly::Queue fifo;
    fly::Window window;
    if (!responder.selfTest() || !inject(ids, 0, -68, 10, fifo) ||
        fifo.close(500, window) != fly::Close::ready)
        return false;
    const auto teach = responder.evaluate(window, pair.targetChannels, pair.decoyChannels);
    if (teach.selected != fly::Selection::teaching || teach.forward ||
        !inject(ids, 0, -77, 610, fifo) || !inject(ids, 1, -55, 640, fifo) ||
        fifo.close(1000, window) != fly::Close::ready)
        return false;
    const auto decision = responder.evaluate(window, pair.targetChannels, pair.decoyChannels);
    return decision.selected == fly::Selection::target && decision.forward &&
           decision.counts[0] == 1 && decision.counts[1] == 1;
}
} // namespace

int main(int argc, char **) {
    usbpair::Reader reader;
    usbpair::Pair pair;
    char c;
    while (std::cin.get(c)) {
        auto status = reader.push(static_cast<uint8_t>(c), hash, pair);
        if (status == usbpair::Status::partial)
            continue;
        if (status == usbpair::Status::rejected) {
            std::cout << "R\n";
            continue;
        }
        std::cout << "A " << pair.target.text << " " << pair.decoy.text;
        for (auto group : {pair.targetChannels, pair.decoyChannels})
            std::cout << " " << unsigned(group[0]) << "," << unsigned(group[1]) << ","
                      << unsigned(group[2]);
        std::cout << "\n";
        if (argc > 1 && !verifyCircuit(pair))
            return 1;
    }
    return 0;
}
