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
enum class Follow { wait, advance, pauseNear, near, loss, decoy, stale, expired };
Follow followState();
const char *followName(Follow state);
enum class Contact { wait, advance, slow, loss, decoy, stale, expired };
Contact contactState();
const char *contactName(Contact state);
}
