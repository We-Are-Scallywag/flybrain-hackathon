// c++ -std=c++11 -I <OpenCat checkout>/src test_entry_slew.cpp -o test_entry
#include "entry_slew.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <tuple>

#define PROGMEM
namespace petoi {
#include "InstinctBittleESP.h"
}
#undef PROGMEM

int main() {
    static_assert(sizeof(petoi::wkF) == 4 + 116 * 8, "requires pinned stock forward table");
    const auto target = [](unsigned frame, unsigned j) { return int(petoi::wkF[4 + frame * 8 + j]); };
    int positions[8];
    std::copy(petoi::up + 12, petoi::up + 20, positions);
    const auto pose = [&](unsigned j) { return positions[j]; };
    const auto distance = [&](unsigned f) {
        int peak = 0, sum = 0;
        for (unsigned j = 0; j < 8; ++j) {
            const int movement = std::abs(target(f, j) - pose(j));
            peak = std::max(peak, movement);
            sum += movement;
        }
        return std::make_tuple(peak, sum, f);
    };
    active_search::EntrySlew entry;
    using Result = active_search::EntryResult;
    assert(!entry.begin(0, pose, target));
    assert(entry.begin(116, pose, target) && entry.frame == 14);
    for (unsigned f = 0; f < 116; ++f) assert(distance(entry.frame) <= distance(f));
    assert(distance(entry.frame) == std::make_tuple(33, 158, 14U));
    assert(distance(0) == std::make_tuple(37, 206, 0U));
    // Establish the previous profile's demand for the first two frames.
    int legacyPose[8];
    std::copy(positions, positions + 8, legacyPose);
    for (unsigned f = 0; f < 2; ++f) {
        int peak = 0, sum = 0;
        for (unsigned j = 0; j < 8; ++j) {
            const int delta = std::max(-4, std::min(4, target(f, j) - legacyPose[j]));
            peak = std::max(peak, std::abs(delta));
            sum += std::abs(delta);
            legacyPose[j] += delta;
        }
        assert(peak == 4 && sum == 32);
    }
    unsigned writes = 0, permits = 0, travel = 0, previousAt = 0, reachedAt = 0;
    unsigned nextJoint = 0;
    const uint32_t epoch = std::numeric_limits<uint32_t>::max() - 10;
    for (unsigned elapsed = 0; elapsed < 1500; ++elapsed) {
        const uint32_t now = epoch + elapsed;
        const auto permit = [&]() { ++permits; return true; };
        const unsigned before = writes;
        const auto write = [&](unsigned j, int angle) {
            assert(permits == writes + 1);
            assert(!writes || elapsed - previousAt >= 4);
            while (positions[nextJoint] == target(entry.frame, nextJoint)) nextJoint = (nextJoint + 1) % 8;
            assert(j == nextJoint);
            nextJoint = (j + 1) % 8;
            const int delta = std::abs(angle - pose(j));
            assert(delta > 0 && delta <= 2);
            assert(std::abs(angle - target(entry.frame, j)) < std::abs(pose(j) - target(entry.frame, j)));
            travel += delta;
            positions[j] = angle;
            ++writes;
            previousAt = elapsed;
            return now;
        };
        const Result result = entry.tick(now, pose, permit, write);
        assert(writes - before == (result == Result::wrote ? 1U : 0U));
        if (result == Result::reached) { reachedAt = elapsed; break; }
    }
    assert(writes == 82 && permits == 82 && travel == 158 && previousAt == 324 && reachedAt == 328);
    assert(distance(15) == std::make_tuple(2, 9, 15U));
    // A full dynamic cycle starts on the next frame after the settled entry.
    // Reserve 10 ms from handover to avoid bunching a full frame with a slew.
    const unsigned lastDynamicFrameAt = reachedAt + 10 + 115 * 10;
    assert(lastDynamicFrameAt == 1488 && lastDynamicFrameAt < 1500);
    const auto allTied = [](unsigned, unsigned j) { return int(j); };
    assert(entry.begin(3, pose, allTied) && entry.frame == 0);
    // Delayed interlocks or writes may consume time. Spacing uses completion
    // time, and a denied write latches until another explicitly started entry.
    unsigned count = 0;
    const auto writer = [&](unsigned j, int angle) {
        positions[j] = angle;
        ++count;
        return 103U;
    };
    assert(entry.tick(100, pose, [] { return true; }, writer) == Result::wrote);
    assert(entry.tick(106, pose, [] { return true; }, writer) == Result::waiting);
    assert(entry.tick(107, pose, [] { return false; }, writer) == Result::denied);
    assert(entry.tick(500, pose, [] { return true; }, writer) == Result::denied && count == 1);
    std::puts("PASS: frame 14; 82 guarded writes at <=2 degrees; entry ends at 328 simulated ms; 116th subsequent stock frame due at 1488 ms");
}
