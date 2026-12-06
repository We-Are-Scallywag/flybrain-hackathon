#pragma once
#include <cstdint>

namespace active_search {
enum class EntryResult { waiting, wrote, reached, denied };

// Joint indices here address the eight columns of the stock gait table.
// The caller owns the forward lease and passes the live guard and joint writer.
struct EntrySlew {
    static constexpr unsigned joints = 8;
    static constexpr uint32_t spacingMs = 4;
    unsigned frame = 0;
    int goals[joints]{};
    unsigned next = 0;
    uint32_t previousWrite = 0;
    bool active = false;

    // Choose the frame that minimizes the largest joint excursion. Among
    // ties prefer the least summed joint travel, then the lowest table index.
    template <typename Pose, typename Table>
    bool begin(unsigned frames, Pose pose, Table angle) {
        active = frames != 0;
        next = 0;
        written = false;
        denied = false;
        if (!active) return false;
        int start[joints];
        for (unsigned j = 0; j < joints; ++j) start[j] = pose(j);
        unsigned bestPeak = 0, bestTravel = 0;
        for (unsigned f = 0; f < frames; ++f) {
            int candidate[joints];
            unsigned peak = 0, travel = 0;
            for (unsigned j = 0; j < joints; ++j) {
                candidate[j] = angle(f, j);
                const int delta = candidate[j] - start[j];
                const unsigned magnitude = unsigned(delta < 0 ? -delta : delta);
                if (magnitude > peak) peak = magnitude;
                travel += magnitude;
            }
            if (f && (peak > bestPeak || (peak == bestPeak && travel >= bestTravel))) continue;
            bestPeak = peak;
            bestTravel = travel;
            frame = f;
            for (unsigned j = 0; j < joints; ++j) goals[j] = candidate[j];
        }
        return true;
    }

    template <typename Pose, typename Permit, typename Write>
    EntryResult tick(uint32_t now, Pose pose, Permit permit, Write write) {
        if (denied) return EntryResult::denied;
        if (!active) return EntryResult::reached;
        if (written && now - previousWrite < spacingMs) return EntryResult::waiting;
        for (unsigned k = 0; k < joints; ++k) {
            const unsigned j = (next + k) % joints;
            const int current = pose(j);
            const int delta = goals[j] - current;
            if (!delta) continue;
            const int requested = current + (delta > 2 ? 2 : delta < -2 ? -2 : delta);
            if (!permit()) {
                denied = true;
                return EntryResult::denied;
            }
            // The writer returns the clock after the PWM call. A slow ADC
            // guard can never shorten the spacing between two physical writes.
            previousWrite = write(j, requested);
            written = true;
            next = (j + 1) % joints;
            return EntryResult::wrote;
        }
        active = false;
        return EntryResult::reached;
    }

  private:
    bool written = false;
    bool denied = false;
};
}
