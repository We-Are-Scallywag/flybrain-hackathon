// Explicit synthetic input vectors only. No serial transport, clock, or robot model.
#ifdef NDEBUG
#error This verification program requires assertions
#endif
#include "supervisor.h"
#include <cassert>
#include <cstdio>

using namespace probe_motion;

static Feedback sample(Ms at, double x, double y, double yaw) {
    Feedback f;
    f.pose_ms = f.compass_ms = f.guard_ms = at;
    f.pose_valid = f.compass_valid = true;
    f.guard = Guard::clear;
    f.x_m = x; f.y_m = y;
    f.optical_yaw_rad = f.compass_yaw_rad = std::remainder(yaw, 2*pi);
    return f;
}
static Permit permit(Operation op, Direction d, Ms issued=0, std::uint32_t seq=1) {
    Permit p;
    p.seq = seq; p.issued_ms = issued; p.authorized = true; p.op = op; p.direction = d;
    return p;
}
static void stopped(Intent r, State s) {
    assert(r.state == s && r.motion == Motion::rest && r.valid_until_ms == 0);
}
static void active(Intent r, Motion m, Ms until) {
    assert(r.state == State::active && r.motion == m && r.valid_until_ms == until);
}

int main() {
    const Direction dirs[] = {Direction::forward, Direction::left, Direction::back, Direction::right};
    const Operation ops[] = {Operation::face, Operation::probe_out, Operation::probe_return};
    unsigned guard_cases = 0;
    for (Direction d : dirs) {
        const double goal = std::remainder(static_cast<int>(d)*pi/2, 2*pi);
        for (Operation op : ops) {
            const bool returning = op == Operation::probe_return;
            const double begin = returning ? radius_m : 0;
            const double end = returning ? 0 : radius_m;
            const double dx = std::cos(goal), dy = std::sin(goal);
            Feedback from = sample(0, begin*dx, begin*dy, op == Operation::face ? goal - pi/2 : goal);
            const Motion expected = op == Operation::face ? Motion::turn_left :
                                    returning ? Motion::reverse : Motion::forward;
            const Permit req = permit(op,d);
            Supervisor s;
            stopped(s.tick(0, from), State::idle);
            active(s.start(0, req, from), expected, sample_lease_ms);
            active(s.tick(99, from), expected, sample_lease_ms);  // repeated sample cannot renew
            Feedback arrived = sample(99, op == Operation::face ? from.x_m : end*dx,
                                      op == Operation::face ? from.y_m : end*dy, goal);
            stopped(s.tick(99, arrived), State::reached);
            stopped(s.tick(100, from), State::reached);  // no automatic resume
            stopped(s.start(100, req, arrived), State::halted);

            // Product over independent validity, safety, timestamp and signal changes.
            // These inputs exercise every operation while already moving.
            for (int pv=0; pv<2; ++pv) for (int cv=0; cv<2; ++cv)
                for (Guard g : {Guard::unknown, Guard::blocked, Guard::clear})
                    for (int pattern=0; pattern<8; ++pattern) {
                        Supervisor runner;
                        Feedback seed = from;
                        seed.pose_ms = seed.compass_ms = seed.guard_ms = 150;
                        active(runner.start(150, permit(op, d, 150), seed), expected, 250);
                        Feedback f = seed;
                        f.pose_valid = pv; f.compass_valid = cv; f.guard = g;
                        f.pose_ms = pattern & 1 ? 0 : 151;
                        f.compass_ms = pattern & 2 ? 0 : 151;
                        f.guard_ms = pattern & 4 ? 0 : 151;
                        Intent r = runner.tick(151, f);
                        if (pv && cv && g == Guard::clear && !pattern) {
                            active(r, expected, 251);
                        } else {
                            stopped(r, State::halted);
                            stopped(runner.tick(152, seed), State::halted);
                        }
                        ++guard_cases;
                    }
        }
    }
    Feedback origin = sample(0,0,0,0);
    const Permit out = permit(Operation::probe_out,Direction::forward);
    // Duration bound even under constantly renewed clearances and no measured progress.
    for (Operation op : ops) {
        Supervisor s;
        Feedback no_progress = sample(0, op == Operation::probe_return ? radius_m : 0,
                                      0, op == Operation::face ? pi/2 : 0);
        s.start(0,permit(op,Direction::forward),no_progress);
        for (Ms t=1; t<operation_limit_ms; ++t) {
            no_progress.pose_ms = no_progress.compass_ms = no_progress.guard_ms = t;
            const auto r = s.tick(t,no_progress);
            assert(r.state == State::active && r.valid_until_ms <= operation_limit_ms);
            assert(r.valid_until_ms > t && r.valid_until_ms - t <= sample_lease_ms);
        }
        stopped(s.tick(operation_limit_ms,no_progress),State::halted);
    }
    for (int n=0; n<13; ++n) {
        Supervisor s;
        s.start(0,out,origin);
        Feedback f = sample(1,0,0,0);
        switch(n) {
            case 0: f.x_m = std::numeric_limits<double>::quiet_NaN(); break;
            case 1: f.optical_yaw_rad = pi/3; break;
            case 2: f.compass_yaw_rad = std::numeric_limits<double>::infinity(); break;
            case 3: f.pose_ms = 2; break;
            case 4: f.guard_ms = 2; break;
            case 5: f.compass_ms = 2; break;
            case 6: f.y_m = 0.05; break;
            case 7: f.x_m = -0.05; break;
            case 8: f.x_m = 0.45; break;
            case 9: f.optical_yaw_rad = f.compass_yaw_rad = pi/4; break;
            case 10: stopped(s.cancel(), State::halted); break;
            case 11: stopped(s.start(1,permit(Operation::face, Direction::right,1,2),f),State::halted); break;
            case 12:
                active(s.tick(1,f),Motion::forward,101);
                stopped(s.tick(0,origin),State::halted);
                break;
        }
        stopped(s.tick(1,f),State::halted);
    }
    Supervisor s;
    Permit denied = out;
    denied.authorized = false;
    stopped(s.start(0,denied,origin),State::halted);
    stopped(s.start(0,out,origin),State::halted);
    stopped(s.start(0,permit(Operation::probe_out,Direction::left,1,2),origin),State::halted);
    stopped(s.start(100,permit(Operation::probe_out,Direction::forward,0,3),sample(100,0,0,0)),State::halted);
    stopped(s.start(100,permit(Operation::probe_return,Direction::forward,100,4),sample(100,0,0,0)),State::halted);
    active(s.start(100,permit(Operation::face,Direction::right,100,5),sample(100,0,0,0)),
           Motion::turn_right, 200);
    stopped(s.tick(101,sample(101,0.05,0,0)),State::halted); // turn pivot drift
    active(s.start(110,permit(Operation::probe_out,Direction::forward,110,6),sample(110,0,0,0)),
           Motion::forward,210);
    stopped(s.tick(210,sample(210,0,0,0)),State::halted); // missed lease cannot resume
    stopped(s.start(211,permit(Operation::probe_out,Direction::forward,211,7),Feedback{}),State::halted);
    Supervisor wind;
    active(wind.start(0,permit(Operation::face,Direction::back),origin),Motion::turn_left,100);
    active(wind.tick(1,sample(1,0,0,pi/2)),Motion::turn_left,101);
    active(wind.tick(2,sample(2,0,0,0)),Motion::turn_left,102);
    stopped(wind.tick(3,sample(3,0,0,pi/2)),State::halted); // excessive cumulative rotation
    Supervisor w;
    Feedback border = sample(0,0,0,pi-0.02);
    border.compass_yaw_rad = -pi+0.02;
    stopped(w.start(0,permit(Operation::face,Direction::back),border),State::reached);
    std::printf("%u enumerated guard cases passed; deadline, pose and permit boundaries passed\n",guard_cases);
}
