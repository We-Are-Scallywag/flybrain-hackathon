// Expose the existing C++ supervisor in the offline measured-pose coordinator.
#include "../../../direction_trials/probe_motion/supervisor.h"
#include "../v2/gate.h"
#include <new>

using namespace probe_motion;
static_assert(sample_lease_ms <= motionlink::pulseMs, "intent exceeds the v2 manual pulse ceiling");
extern "C" {
void *ds_open() { return new (std::nothrow) Supervisor; }
void ds_close(void *ctx) { delete static_cast<Supervisor *>(ctx); }
int ds_step(void *ctx, uint32_t seq, int operation, int direction, uint64_t now, uint64_t pose,
            uint64_t compass, uint64_t guard, double x, double y, double yaw, double second_yaw,
            uint64_t *until, int *state) {
    Feedback f;
    f.pose_valid = f.compass_valid = true;
    f.guard = Guard::clear; // caller has already rejected any missing/blocked live path and interlock
    f.pose_ms = pose;
    f.compass_ms = compass;
    f.guard_ms = guard;
    f.x_m = x;
    f.y_m = y;
    f.optical_yaw_rad = yaw;
    f.compass_yaw_rad = second_yaw;
    auto &s = *static_cast<Supervisor *>(ctx);
    Permit p;
    p.seq = seq;
    p.issued_ms = now;
    p.authorized = true;
    p.op = static_cast<Operation>(operation);
    p.direction = static_cast<Direction>(direction);
    const Intent i = seq ? s.start(now, p, f) : s.tick(now, f);
    *until = i.valid_until_ms;
    *state = static_cast<int>(i.state);
    return static_cast<int>(i.motion);
}
}
