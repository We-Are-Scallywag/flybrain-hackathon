#pragma once
#include <algorithm>
#include <cstdint>

namespace active_search {
enum Step : uint8_t { idle, dwell, forward, turnLeft, turnRight, restore, done, failed };
enum Reason : uint8_t { none, ambiguous, missing, excessive, deadline, budget, invalid };
constexpr uint32_t settleMs = 200, halfMs = 450, dwellMs = settleMs + 2 * halfMs;
constexpr uint32_t moveMs = 320, restoreMs = 1800, totalMs = 8500;
constexpr uint8_t maxMoves = 4, capacity = 32;
struct Bin {
    int8_t radio[capacity]{};
    uint8_t n = 0, second = 0;

    bool add(unsigned role, int rssi) {
        if (role == 1) {
            if (second < 255) ++second;
            return true;
        }
        if (n >= capacity) return false;
        radio[n++] = int8_t(rssi);
        return true;
    }
    // Twice the median preserves half-integer dBm for even sample counts.
    int median2() {
        std::sort(radio, radio+n);
        return int(radio[(n-1)/2]) + radio[n/2];
    }
};

struct Plan {
    Step step = idle;
    Reason reason = none;
    uint32_t began = 0, entered = 0;
    unsigned moves = 0, tumbles = 0;
    int prior[2]{}, latest[2]{}, delta2[2]{};
    int previousLow[2]{}, previousHigh[2]{};
    bool baseline = false;
    Bin bins[2];

    void enter(Step s, uint32_t now) {
        step = s;
        entered = now;
        if (s == dwell) {
            bins[0] = Bin{};
            bins[1] = Bin{};
        }
    }
    void start(uint32_t now) {
        *this = Plan{};
        began = now;
        enter(dwell,now);
    }
    void stop(Reason why) {
        step = failed;
        reason = why;
    }
    bool moving() const { return step == forward || step == turnLeft || step == turnRight; }

    // Called from the real enrolled GAP packet callback. Never backfill a dwell with scan-window data.
    void packet(uint32_t now, unsigned role, int rssi) {
        const uint32_t age = now - entered;
        if (step != dwell || age < settleMs || age >= dwellMs) return;
        if (role > 1 || rssi < -126 || rssi >= 0) { stop(invalid); return; }
        if (!bins[(age-settleMs)/halfMs].add(role,rssi)) stop(excessive);
    }
    void nextMove(Step next, uint32_t now) {
        if (moves == maxMoves) { step = done; reason = budget; return; }
        ++moves;
        enter(next,now);
    }
    void atStand(uint32_t now) {
        if (step == restore && now-entered < restoreMs && now-began < totalMs)
            enter(dwell,now);
    }
    void tick(uint32_t now) {
        if (step == idle || step == failed || step == done) return;
        if (now-began >= totalMs) { stop(deadline); return; }
        const uint32_t age = now-entered;
        if (moving() && age >= moveMs) { enter(restore,now); return; }
        if (step == restore && age >= restoreMs) { stop(deadline); return; }
        if (step != dwell || age < dwellMs) return;
        // A delayed loop cannot act on an old, completely unconsumed dwell.
        if (age >= dwellMs + 100) { stop(deadline); return; }
        bool gain = true, loss = true;
        for (int i=0; i<2; ++i) {
            if (bins[i].n < 2 || bins[i].second < 2) { stop(missing); return; }
            latest[i] = bins[i].median2();
            delta2[i] = baseline ? latest[i] - prior[i] : 0;
            // Use conservative sample quartiles (exact min/max for two reports).
            // A change in the median inside the other dwell's middle half is insufficient.
            const int low = bins[i].radio[(bins[i].n - 1) / 4];
            const int high = bins[i].radio[(3 * bins[i].n) / 4];
            gain &= delta2[i] >= 4 && low - previousHigh[i] >= 2;
            loss &= delta2[i] <= -4 && previousLow[i] - high >= 2;
            previousLow[i] = low;
            previousHigh[i] = high;
        }
        if (!baseline || gain) {
            prior[0] = latest[0]; prior[1] = latest[1];
            baseline = true;
            nextMove(forward,now);
        } else if (loss) {
            // Side is an exploration schedule, never inferred from the RSSI sign.
            baseline = false;
            nextMove((tumbles++ % 2) ? turnRight : turnLeft,now);
        } else {
            step = done;
            reason = ambiguous;
        }
    }
};
} // namespace active_search
