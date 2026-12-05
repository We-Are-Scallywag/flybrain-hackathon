// Included once after the pinned OpenCat headers, on the stock Arduino task.
#include <esp_timer.h>
enum class NoseMode { off, sniff, head, waiting, pulse, done };
static NoseMode flyMode = NoseMode::off;
static int flyHome = 0;
static int64_t flyArmMs, flyStartMs, flyLastFrame;
static bool flyUsbRest, flyUsbStand;
static bool shadowSeen, lastShadow, sniffCancelled;
static int gaitFrames;
static bool continuousFollow, contactMode, contactSlow;
static int64_t contactLastMs;
static unsigned contactFrame;
static const char* walkName() { return contactMode ? "contact" : continuousFollow ? "follow" : "trail"; }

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
  const bool follow = cmdLen == 6 && !memcmp(newCmd, "follow", 6);
  const bool contact = cmdLen == 7 && !memcmp(newCmd, "contact", 7);
  if (!sniff && !head && !trail && !follow && !contact) return false;
  const bool powerOK = !lowBatteryQ && !imuException;
  const bool initiallyStill = !previousToken && lastToken == T_REST && wasRest;
  const bool upright = previousToken == T_SKILL && lastToken == T_SKILL && wasStand
                       && !strcmp(lastCmd, "up") && skill && skill->period == 1;
  bool safe = flyMode == NoseMode::off && !newBoard && tQueue->cleared() &&
              ((sniff && (lowBatteryQ || initiallyStill)) || (head && powerOK && initiallyStill)
               || (trail && powerOK && upright)
               || ((follow || contact) && flyBench && powerOK && upright && levelcheck::recentPass() && levelcheck::healthy()));
  if (safe) safe = flynose::arm();
  if (safe) {
    continuousFollow = follow || contact;
    contactMode = contact;
    contactSlow = false;
    flyHome = currentAng[0];
    flyArmMs = esp_timer_get_time() / 1000;
    flyMode = sniff ? NoseMode::sniff : head ? NoseMode::head : NoseMode::waiting;
  }
  Serial.printf("FN %s %s lowBattery=%d imu=%d prior=%d last=%d rest=%d up=%d queueClear=%d\n",
                sniff ? "sniff" : head ? "nose" : contact ? "contact" : follow ? "follow" : "trail", safe ? "accepted" : "denied",
                int(lowBatteryQ), int(imuException), int(previousToken), int(lastToken),
                int(initiallyStill), int(upright), int(tQueue->cleared()));
  if (!safe) Serial.printf("FN deny bench=%d wasStand=%d lastCmd=%s period=%d newBoard=%d mode=%d levelPass=%d healthyIMU=%d\n",
                           int(flyBench), int(wasStand), lastCmd,
                           skill ? skill->period : 0, int(newBoard), int(flyMode), int(levelcheck::recentPass()), int(levelcheck::healthy()));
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
  Serial.printf("FN %s ended=%s frames=%d elapsed_ms=%lld\n", walkName(), reason, gaitFrames,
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
  if (continuousFollow && !levelcheck::healthy()) {
    queueFlyRest("imu_stale_or_exception");
    return;
  }
  if (interrupt || now - flyArmMs >= 60000) {
    if (interrupt) Serial.printf("FN override cmd=%d token=%d queued=%d lowBattery=%d imu=%d bench=%d\n",
                                 int(newCmdIdx), int(token), int(!tQueue->cleared()),
                                 int(lowBatteryQ), int(imuException), int(flyBench));
    queueFlyRest(interrupt ? "override" : "session_timeout");
    return;
  }
  if (flyMode == NoseMode::waiting) {
    if (contactMode) {
      const auto state = flynose::contactState();
      if (state != flynose::Contact::advance && state != flynose::Contact::slow) {
        if (state == flynose::Contact::expired) queueFlyRest("expired");
        return;
      }
      contactSlow = state == flynose::Contact::slow;
      contactFrame = 0;
      contactLastMs = -1000;  // make the first frame immediately due
    } else if (continuousFollow) {
      const auto status = flynose::followState();
      if (status != flynose::Follow::advance) {
        if (status == flynose::Follow::expired) queueFlyRest("expired");
        return;
      }
    } else if (!flynose::trailEligible()) return;
    flyMode = NoseMode::pulse;
    flyStartMs = now;
    flyLastFrame = -1;
    token = lowerToken = 0; // a leased keyframe is the sole gait motion source
    Serial.println(contactMode ? "FN contact start max_ms=8000" :
                   continuousFollow ? "FN follow start max_ms=15000" : "FN trail start max_ms=250");
    if (contactMode) Serial.printf("FN contact speed=%s\n", contactSlow ? "slow" : "approach");
  }
  // No indefinite gait is loaded. Every keyframe write checks the sensor and
  // local clock, and can run only from this task. A stalled loop cannot step.
  const int64_t limit = contactMode ? 8000 : continuousFollow ? 15000 : 250;
  const int64_t t = now - flyStartMs;
  if (t >= limit) {
    queueFlyRest("deadline");
    return;
  }
  const auto reason = []() -> const char* {
    if (contactMode) {
      const auto state = flynose::contactState();
      if (state == flynose::Contact::slow && !contactSlow) {
        contactSlow = true; // finish the short approach at the slower rate
        Serial.println("FN contact speed=slow");
      }
      return state == flynose::Contact::slow || state == flynose::Contact::advance
             ? nullptr : flynose::contactName(state);
    }
    if (continuousFollow) {
      const auto status = flynose::followState();
      return status == flynose::Follow::advance ? nullptr : flynose::followName(status);
    }
    return flynose::trailEligible() ? nullptr : "signal_lost";
  };
  if (const char* guard = reason()) { queueFlyRest(guard); return; }
  int frameIndex;
  if (contactMode) {
    // Slowing stretches the time to the NEXT sequential stock keyframe. Missed
    // ticks never cause catch-up steps or a jump to a new gait phase.
    if (now - contactLastMs < (contactSlow ? 35 : 15)) return;
    contactLastMs = now;
    frameIndex = contactFrame;
    contactFrame = (contactFrame + 1) % pgm_read_byte(wkF);
  } else {
    const int step = t / 10;
    if (step == flyLastFrame) return;
    flyLastFrame = step;
    frameIndex = step % pgm_read_byte(wkF);
  }
  for (int j = 0; j < 8; ++j) {
    if (esp_timer_get_time()/1000 - flyStartMs >= limit) { queueFlyRest("deadline"); return; }
    if (const char* guard = reason()) { queueFlyRest(guard); return; }
    if (continuousFollow && !levelcheck::healthy()) { queueFlyRest("imu_stale_or_exception"); return; }
    const int joint = 8 + j;
    const int goal = static_cast<int8_t>(pgm_read_byte(wkF + 4 + frameIndex * 8 + j));
    const int maxStep = contactMode && contactSlow ? 2 : 4;
    calibratedPWM(joint, currentAng[joint] + constrain(goal - currentAng[joint], -maxStep, maxStep));
  }
  if (continuousFollow && gaitFrames % 25 == 0)
    Serial.printf("FN gait ms=%lld index=%d frames=%d\n", now, frameIndex, gaitFrames+1);
  ++gaitFrames;
}
