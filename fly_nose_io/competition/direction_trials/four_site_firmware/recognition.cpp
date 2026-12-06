// The deployed Responder uses packet presence and median for each enrolled role.
#include "session.h"
#include "window.h"
#include <new>

namespace {
constexpr int missing = -32768;

void addMedian(fly::Window &window, uint8_t role, int halfDbm) {
    if (halfDbm == missing)
        return;
    int first = halfDbm / 2;
    window.raw[window.size++] = {0, role, static_cast<int8_t>(first)};
    if (halfDbm % 2)
        window.raw[window.size++] = {0, role, static_cast<int8_t>(halfDbm - first)};
}
} // namespace

extern "C" {
void *recognition_open() { return new (std::nothrow) fly::Responder{}; }
void recognition_close(void *instance) { delete static_cast<fly::Responder *>(instance); }

int recognition_reference_vectors() {
    fly::Responder receiver{};
    constexpr unsigned n = sizeof(weights::referencePresent) / sizeof(weights::referencePresent[0]);
    return receiver.selfTest() ? int(n) : -1;
}
int recognition_evaluate(void *instance, int target, int decoy, double scores[2]) {
    auto valid = [](int v) { return v == missing || (v >= -254 && v <= 40); };
    if (!instance || !valid(target) || !valid(decoy))
        return -1;
    fly::Window window;
    addMedian(window, 0, target);
    addMedian(window, 1, decoy);
    auto d = static_cast<fly::Responder *>(instance)->evaluate(window, enrollment::targetChannels,
                                                               enrollment::decoyChannels);
    scores[0] = d.scores[0];
    scores[1] = d.scores[1];
    return static_cast<int>(d.selected);
}
}
