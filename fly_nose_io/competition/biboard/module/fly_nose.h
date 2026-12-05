#pragma once

namespace flynose {
enum class Cue { unchanged, turn, center };
// Call once on an explicit operator command. True means the worker was launched.
// The stock robot loop is the sole consumer and the sole owner of head joint 0.
bool arm();
void stop();
Cue poll();
// Read-only eligibility. The caller owns a separately armed single gait lease.
bool trailEligible();
}
