// Compile against build.py's staged board headers with the same window flag.
#include "window.h"
#include <cassert>
static_assert(fly::windowMs == 1500 && fly::capacity == 256, "unexpected BiBoard acquisition profile");
int main() {
    fly::Queue fifo;
    fly::Window window;
    // Buffer a burst of two full windows, including the exact window boundary.
    for (unsigned k = 0; k < 256; ++k) {
        const unsigned ms = k < 128 ? k * 10 : 1500 + (k - 128) * 10;
        assert(fifo.push(ms, k % 2, -65));
    }
    assert(!fifo.push(2800, 0, -65));
    assert(fifo.close(1500, window) == fly::Close::ready && window.size == 128);
    assert(window.raw[0].ms == 0 && window.raw[127].ms == 1270);
    assert(fifo.close(3000, window) == fly::Close::ready && window.size == 128);
    assert(window.raw[0].ms == 1500 && window.raw[127].ms == 2770);
    assert(fifo.close(6000, window) == fly::Close::overrun);
}
