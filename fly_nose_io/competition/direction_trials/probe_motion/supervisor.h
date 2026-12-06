#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

// Output only. All coordinates refer to one externally established trial-center frame.
namespace probe_motion {

using Ms = std::uint64_t;
constexpr double pi = 3.14159265358979323846;
constexpr double radius_m = 0.35, tolerance_m = 0.035, tolerance_rad = pi / 18;
constexpr Ms sample_lease_ms = 100, operation_limit_ms = 5000;

enum class Direction { forward, left, back, right };
enum class Operation { face, probe_out, probe_return };
enum class Guard { unknown, clear, blocked };
enum class Motion { rest, forward, reverse, turn_left, turn_right };
enum class State { idle, active, reached, halted };

struct Permit {
    std::uint32_t seq = 0;  // nonzero, increasing within this supervisor's lifetime
    Ms issued_ms = 0;
    bool authorized = false;
    Operation op = Operation::face;
    Direction direction = Direction::forward;
};

struct Feedback {
    // All producer timestamps must already be in the same monotonic receiver clock domain.
    Ms pose_ms = 0, compass_ms = 0, guard_ms = 0;
    bool pose_valid = false, compass_valid = false;
    Guard guard = Guard::unknown;
    double x_m = 0, y_m = 0, optical_yaw_rad = 0, compass_yaw_rad = 0;
};

struct Intent {
    Intent(Motion move, Ms deadline, State status)
        : motion(move), valid_until_ms(deadline), state(status) {}
    Motion motion = Motion::rest;
    Ms valid_until_ms = 0;  // exclusive absolute receiver-clock deadline
    State state = State::idle;
};

class Supervisor {
public:
    Intent start(Ms now, Permit request, const Feedback& f) {
        const bool fresh = request.seq > last_seq_;
        if (fresh) last_seq_ = request.seq;  // consume denied and conflicting requests too
        if (!advance_clock(now) || state_ == State::active || !request.authorized || !fresh ||
            request.issued_ms > now || now - request.issued_ms >= sample_lease_ms ||
            request.op < Operation::face || request.op > Operation::probe_return ||
            request.direction < Direction::forward || request.direction > Direction::right ||
            now > std::numeric_limits<Ms>::max() - operation_limit_ms || !usable(now, f))
            return finish(State::halted);

        op_ = request.op;
        yaw_goal_ = static_cast<int>(request.direction) * pi / 2;
        dx_ = std::cos(yaw_goal_);
        dy_ = std::sin(yaw_goal_);
        last_yaw_ = f.optical_yaw_rad;
        yaw_travel_ = 0;
        start_x_ = f.x_m;
        start_y_ = f.y_m;
        if (op_ != Operation::face) {
            const double start = op_ == Operation::probe_out ? 0 : radius_m;
            if (std::hypot(start_x_ - start * dx_, start_y_ - start * dy_) > tolerance_m)
                return finish(State::halted);
        }
        prev_pose_ = f.pose_ms;
        prev_compass_ = f.compass_ms;
        prev_guard_ = f.guard_ms;
        deadline_ = now + operation_limit_ms;
        state_ = State::active;
        return tick(now, f);
    }

    Intent cancel() { return finish(State::halted); }

    Intent tick(Ms now, const Feedback& f) {
        if (!advance_clock(now)) return finish(State::halted);
        if (state_ != State::active) return {Motion::rest, 0, state_};
        if (now >= deadline_ || !usable(now, f) || f.pose_ms < prev_pose_ ||
            f.compass_ms < prev_compass_ || f.guard_ms < prev_guard_)
            return finish(State::halted);
        // A gap across all prior lease coverage requires a new authorization.
        if (now >= std::min({prev_pose_, prev_compass_, prev_guard_}) + sample_lease_ms)
            return finish(State::halted);
        prev_pose_ = f.pose_ms;
        prev_compass_ = f.compass_ms;
        prev_guard_ = f.guard_ms;

        const double compass_error = wrap(yaw_goal_ - f.compass_yaw_rad);
        const double optical_error = wrap(yaw_goal_ - f.optical_yaw_rad);
        const bool aligned = std::abs(compass_error) <= tolerance_rad &&
                             std::abs(optical_error) <= tolerance_rad;
        Motion move;
        if (op_ == Operation::face) {
            yaw_travel_ += std::abs(wrap(f.optical_yaw_rad - last_yaw_));
            last_yaw_ = f.optical_yaw_rad;
            if (yaw_travel_ > pi + 2 * tolerance_rad) return finish(State::halted);
            if (std::hypot(f.x_m - start_x_, f.y_m - start_y_) > tolerance_m)
                return finish(State::halted);
            if (aligned) return finish(State::reached);
            move = compass_error >= 0 ? Motion::turn_left : Motion::turn_right;
        } else {
            const double along = dx_ * f.x_m + dy_ * f.y_m;
            const double across = dy_ * f.x_m - dx_ * f.y_m;
            if (!aligned || std::abs(across) > tolerance_m || along < -tolerance_m ||
                along > radius_m + tolerance_m)
                return finish(State::halted);
            const double goal = op_ == Operation::probe_out ? radius_m : 0;
            if (std::hypot(f.x_m - goal * dx_, f.y_m - goal * dy_) <= tolerance_m)
                return finish(State::reached);
            // Never keep driving past the goal to correct lateral error.
            if ((op_ == Operation::probe_out && along >= goal) ||
                (op_ == Operation::probe_return && along <= goal)) return finish(State::halted);
            move = op_ == Operation::probe_out ? Motion::forward : Motion::reverse;
        }
        const Ms sensor_deadline = std::min({f.pose_ms, f.compass_ms, f.guard_ms}) + sample_lease_ms;
        return {move, std::min(sensor_deadline, deadline_), State::active};
    }

private:
    static double wrap(double angle) { return std::remainder(angle, 2 * pi); }

    static bool usable(Ms now, const Feedback& f) {
        const Ms oldest = std::min({f.pose_ms, f.compass_ms, f.guard_ms});
        return f.pose_valid && f.compass_valid && f.guard == Guard::clear &&
               std::max({f.pose_ms, f.compass_ms, f.guard_ms}) <= now &&
               now - oldest < sample_lease_ms &&
               oldest <= std::numeric_limits<Ms>::max() - sample_lease_ms &&
               std::isfinite(f.x_m) && std::isfinite(f.y_m) &&
               std::isfinite(f.optical_yaw_rad) && std::isfinite(f.compass_yaw_rad) &&
               std::abs(f.optical_yaw_rad) <= pi && std::abs(f.compass_yaw_rad) <= pi &&
               std::abs(wrap(f.optical_yaw_rad - f.compass_yaw_rad)) <= tolerance_rad;
    }

    bool advance_clock(Ms now) {
        if (now < last_now_) return false;
        last_now_ = now;
        return true;
    }

    Intent finish(State next) {
        state_ = next;
        return {Motion::rest, 0, next};
    }

    State state_ = State::idle;
    Operation op_ = Operation::face;
    std::uint32_t last_seq_ = 0;
    Ms last_now_ = 0, deadline_ = 0, prev_pose_ = 0, prev_compass_ = 0, prev_guard_ = 0;
    double last_yaw_ = 0, yaw_travel_ = 0;
    double start_x_ = 0, start_y_ = 0, yaw_goal_ = 0, dx_ = 1, dy_ = 0;
};
}  // namespace probe_motion
