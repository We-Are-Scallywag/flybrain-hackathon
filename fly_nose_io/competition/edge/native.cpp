// FFI test surface for the identical headers linked into the ESP32-S3 image.
#include "session.h"
#include "src/window.h"

namespace {
fly::Circuit model;
fly::Responder receiver;
fly::Mask active, reference;
fly::Queue queue;
fly::Window window;
Selector selectors[2];
} // namespace

extern "C" {
bool edge_selftest() { return receiver.selfTest(); }
unsigned edge_cells() { return fly::cells; }
void edge_infer(bool present, double median, const uint8_t channels[3], bool teach, uint8_t *bits,
                double *similarity) {
    model.infer(present, median, channels, active);
    if (teach)
        reference = active;
    std::memcpy(bits, active.bits, sizeof(active.bits));
    *similarity = fly::score(active, reference);
}
void edge_reset() {
    receiver = fly::Responder{};
    queue = fly::Queue{};
    parse_selector(enrollment::target, selectors[0]);
    parse_selector(enrollment::decoy, selectors[1]);
}
int edge_report(uint32_t ms, const uint8_t *ad, unsigned n, int rssi) {
    int slot = fly::selectAdvertisement(ad, n, rssi, selectors);
    if (slot < 0)
        return -1;
    return queue.push(ms, unsigned(slot), rssi) ? slot : -2;
}
int edge_close(uint32_t now, unsigned *counts, double *scores, bool *forward) {
    auto ready = queue.close(now, window);
    if (ready == fly::Close::waiting)
        return -1;
    if (ready == fly::Close::overrun)
        return -2;
    auto d = receiver.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);
    for (unsigned i = 0; i < 2; ++i) {
        counts[i] = d.counts[i];
        scores[i] = d.scores[i];
    }
    *forward = d.forward;
    return int(d.selected);
}
}
