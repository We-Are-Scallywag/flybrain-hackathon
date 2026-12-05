// Included once after the pinned OpenCat headers, on the stock Arduino task.
#include <esp_timer.h>
enum class NoseMode { off, sniff, head, waiting, pulse, done };
static NoseMode flyMode = NoseMode::off;
static int flyHome = 0;
static int64_t flyArmMs, flyStartMs, flyLastFrame;
static bool flyUsbRest, flyUsbStand;
static bool shadowSeen, lastShadow, sniffCancelled;
static int gaitFrames;

static bool sniffOnly() { return flyMode == NoseMode::sniff; }

static bool flyUsbCommand(bool usb, char previousToken) {
  bool wasRest = flyUsbRest, wasStand = flyUsbStand;
  flyUsbRest = usb && token == T_REST && cmdLen == 0;
  flyUsbStand = usb && token == T_SKILL && cmdLen == 2 && !memcmp(newCmd, "up", 2);
  if (!usb || token != '?' || cmdLen < 4) return false;
  if (cmdLen == 5 && !memcmp(newCmd, "level", 5)) {
    const bool safe = flyBench && flyMode == NoseMode::off && !newBoard && tQueue->cleared()
                      && (lowBatteryQ || (wasRest && !previousToken && lastToken == T_REST));
    if (safe) levelcheck::begin();
    else Serial.println("FN level denied; use bench then full rest");
    return true;
  }
  if (cmdLen == 5 && !memcmp(newCmd, "bench", 5)) {
    const bool safe = flyMode == NoseMode::off && !newBoard && tQueue->cleared();
    if (safe) flyBench = true;
    Serial.printf("FN bench %s optional_inputs=%s\n", safe ? "accepted" : "denied",
                  flyBench ? "off" : "stock");
    return true;
  }
  const bool sniff = cmdLen == 5 && !memcmp(newCmd, "sniff", 5);
  const bool head = cmdLen == 4 && !memcmp(newCmd, "nose", 4);
  const bool trail = cmdLen == 5 && !memcmp(newCmd, "trail", 5);
  if (!sniff && !head && !trail) return false;
  const bool powerOK = !lowBatteryQ && !imuException;
  const bool initiallyStill = !previousToken && lastToken == T_REST && wasRest;
  const bool upright = previousToken == T_SKILL && lastToken == T_SKILL && wasStand
                       && !strcmp(lastCmd, "up") && skill && skill->period == 1;
  bool safe = flyMode == NoseMode::off && !newBoard && tQueue->cleared() &&
              ((sniff && (lowBatteryQ || initiallyStill)) || (head && powerOK && initiallyStill)
               || (trail && powerOK && upright));
  if (safe) safe = flynose::arm();
  if (safe) {
    flyHome = currentAng[0];
    flyArmMs = esp_timer_get_time() / 1000;
    flyMode = sniff ? NoseMode::sniff : head ? NoseMode::head : NoseMode::waiting;
  }
  Serial.printf("FN %s %s lowBattery=%d imu=%d prior=%d last=%d rest=%d up=%d queueClear=%d\n",
                sniff ? "sniff" : head ? "nose" : "trail", safe ? "accepted" : "denied",
                int(lowBatteryQ), int(imuException), int(previousToken), int(lastToken),
                int(initiallyStill), int(upright), int(tQueue->cleared()));
  if (!safe) Serial.printf("FN deny bench=%d wasStand=%d lastCmd=%s period=%d newBoard=%d mode=%d\n",
                           int(flyBench), int(wasStand), lastCmd,
                           skill ? skill->period : 0, int(newBoard), int(flyMode));
  return true;
}

static void sniffTick() {
  // No calls to OpenCat motion or reaction, including cancellation or radio expiry.
  if (Serial.available()) {
    while (Serial.available()) Serial.read();
    if (!sniffCancelled) {
      flynose::stop();
      sniffCancelled = true;
      Serial.println("FN sniff cancelled; reboot to leave sensor-only mode");
    }
  }
  const bool shadow = flynose::trailEligible();
  if (!shadowSeen || shadow != lastShadow) {
    shadowSeen = true;
    lastShadow = shadow;
    Serial.printf("FN shadow eligible=%d motor_writes=0\n", int(shadow));
  }
  delay(1);
}

static void queueFlyRest(const char *reason) {
  flynose::stop();
  flyMode = NoseMode::done;
  Serial.printf("FN trail ended=%s frames=%d elapsed_ms=%lld\n", reason, gaitFrames,
                gaitFrames ? esp_timer_get_time()/1000 - flyStartMs : 0);
  token = T_REST;
  lowerToken = T_REST;
  newCmdIdx = 2;
  cmdLen = 0;
  newCmd[0] = 0;
}

static void flyBeforeReaction() {
  const bool interrupt = newCmdIdx || !tQueue->cleared() || lowBatteryQ || imuException;
  if (flyMode == NoseMode::head) {
    if (interrupt) {
      flynose::stop();
      flyMode = NoseMode::done;
      shutServos(0);
      return;
    }
    const auto cue = flynose::poll();
    if (cue != flynose::Cue::unchanged) {
      calibratedPWM(0, flyHome + (cue == flynose::Cue::turn ? 10 : 0));
      Serial.printf("FN head joint=0 requested=%d\n", currentAng[0]);
    }
    return;
  }
  if (flyMode != NoseMode::waiting && flyMode != NoseMode::pulse) return;
  const int64_t now = esp_timer_get_time()/1000;
  if (interrupt || now - flyArmMs >= 60000) {
    if (interrupt) Serial.printf("FN override cmd=%d token=%d queued=%d lowBattery=%d imu=%d bench=%d\n",
                                 int(newCmdIdx), int(token), int(!tQueue->cleared()),
                                 int(lowBatteryQ), int(imuException), int(flyBench));
    queueFlyRest(interrupt ? "override" : "session_timeout");
    return;
  }
  if (flyMode == NoseMode::waiting) {
    if (!flynose::trailEligible()) return;
    flyMode = NoseMode::pulse;
    flyStartMs = now;
    flyLastFrame = -1;
    token = lowerToken = 0; // a leased keyframe is the sole gait motion source
    Serial.println("FN trail start max_ms=250");
  }
  // No persistent gait is installed. Read the same wkF keyframes stock OpenCat uses,
  // capped to one 250 ms prefix. A paused main task cannot generate later gait writes.
  const int64_t t = now - flyStartMs;
  if (t >= 250 || !flynose::trailEligible()) {
    queueFlyRest(t >= 250 ? "deadline" : "signal_lost");
    return;
  }
  const int frame = t / 10;
  if (frame == flyLastFrame) return;
  flyLastFrame = frame;
  for (int j = 0; j < 8; ++j) {
    if (esp_timer_get_time()/1000 - flyStartMs >= 250 || !flynose::trailEligible()) {
      queueFlyRest("lease_closed");
      return;
    }
    const int joint = 8 + j;
    const int goal = static_cast<int8_t>(pgm_read_byte(wkF + 4 + frame * 8 + j));
    // Avoid snapping from the user's standing pose to the first gait keyframe.
    calibratedPWM(joint, currentAng[joint] + constrain(goal - currentAng[joint], -4, 4));
  }
  ++gaitFrames;
}
