#include "choose.h"
#include <cstdio>

int main() {
    int16_t observations[4][four_site::windows];
    while (true) {
        for (int side = 0; side < 4; ++side) {
            for (int i = 0; i < four_site::windows; ++i) {
                int value;
                const int read = std::scanf("%d", &value);
                if (read == EOF && side == 0 && i == 0) return 0;
                if (read != 1 || value < INT16_MIN || value > INT16_MAX) return 2;
                observations[side][i] = static_cast<int16_t>(value);
            }
        }
        std::printf("%d\n", four_site::choose(observations));
        std::fflush(stdout);
    }
}
