#include "module/fly_nose.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
long long us = 0;
long long esp_timer_get_time() { return us; }
bool flyBench = false;
namespace levelcheck {
bool passed = false, live = false;
void begin() {}
bool recentPass() { return passed; }
bool healthy() { return live; }
}
bool elig = false;
bool armed = false;
bool stopped = false;
namespace flynose {
Contact contact = Contact::wait;
Contact contactState() { return contact; }
const char *contactName(Contact) { return "contact_guard"; }
Follow status = Follow::wait;
Follow followState() { return status; }
const char *followName(Follow) { return "sensor_guard"; }
bool arm() {
  armed = true;
  return true;
}
bool trailEligible() { return elig && !stopped; }
void stop() { stopped = true; }
Cue poll() { return Cue::unchanged; }
} // namespace flynose
constexpr int T_REST = 'd', T_SKILL = 'k';
int cmdLen, lastToken, token, lowerToken, newCmdIdx, imuException = 0;
bool lowBatteryQ = false, newBoard = false;
char lastCmd[12] = "up", newCmd[12];
int currentAng[16] = {0};
const int8_t wkF[4 + 116 * 8] = {116, 0, 0, 1};
struct Queue {
  bool cleared() { return true; }
} queue;
Queue *tQueue = &queue;
struct Skill {
  int period = 1;
} item;
Skill *skill = &item;
int writes = 0;
bool serialIn = false;
void delay(int) {}
struct IO {
  template <class... A> void printf(const char *, A...) {}
  void println(const char *) {}
  bool available() { return serialIn; }
  void read() { serialIn = false; }
} Serial;
int pgm_read_byte(const int8_t *p) { return *p; }
int constrain(int x, int l, int h) { return std::clamp(x, l, h); }
void shutServos(int) { ++writes; }
void calibratedPWM(int j, int q) {
  assert(j >= 8 && j < 16);
  currentAng[j] = q;
  ++writes;
}
#include "robot_hooks.h"
void cmd(char tok, const char *s) {
  token = tok;
  cmdLen = strlen(s);
  strcpy(newCmd, s);
}
int main() {
  cmd('?', "bench");
  assert(flyUsbCommand(true, 0) && flyBench && !armed && writes == 0);
  lowBatteryQ = true;
  cmd('?', "sniff");
  assert(flyUsbCommand(true, 0));
  assert(armed && sniffOnly());
  elig = true;
  sniffTick();
  assert(writes == 0);
  serialIn = true;
  sniffTick();
  assert(writes == 0 && stopped);
  flyMode = NoseMode::off;
  armed = false;
  stopped = false;
  cmd(T_SKILL, "up");
  flyUsbCommand(true, 0);
  lastToken = T_SKILL;
  cmd('?', "trail");
  assert(flyUsbCommand(true, T_SKILL));
  assert(!armed);
  lowBatteryQ = false;
  cmd(T_SKILL, "up");
  flyUsbCommand(true, 0);
  cmd('?', "trail");
  assert(flyUsbCommand(true, T_SKILL));
  assert(armed);
  elig = false;
  flyBeforeReaction();
  assert(writes == 0);
  elig = true;
  flyBeforeReaction();
  assert(writes == 8);
  us = 249000;
  flyBeforeReaction();
  assert(writes == 16);
  us = 250000;
  flyBeforeReaction();
  assert(writes == 16 && flyMode == NoseMode::done && token == T_REST &&
         stopped);

  // The separate follow command needs fresh stationary qualification and stand.
  auto stageFollow = [] {
    flyMode = NoseMode::off;
    stopped = false;
    armed = false;
    gaitFrames = 0;
    newCmdIdx = 0;
    us = 0;
    cmd(T_SKILL, "up");
    flyUsbCommand(true, 0);
    cmd('?', "follow");
    assert(flyUsbCommand(true, T_SKILL));
  };
  stageFollow();
  assert(!armed);
  levelcheck::passed = levelcheck::live = true;
  stageFollow();
  assert(armed);
  int initialWrites = writes;
  flynose::status = flynose::Follow::wait;
  flyBeforeReaction();
  assert(writes == initialWrites);
  flynose::status = flynose::Follow::advance;
  // At 10ms steps 116-frame stock wkF crosses cycle boundaries repeatedly.
  for (int i = 0; i < 1500; ++i) {
    us = i * 10000;
    flyBeforeReaction();
  }
  assert(gaitFrames == 1500 && writes == initialWrites + 1500 * 8);
  us = 15000000;
  flyBeforeReaction();
  assert(stopped && token == T_REST && gaitFrames == 1500);

  for (auto guard : {flynose::Follow::pauseNear, flynose::Follow::near,
                     flynose::Follow::loss, flynose::Follow::decoy, flynose::Follow::stale}) {
    stageFollow();
    flynose::status = flynose::Follow::advance;
    flyBeforeReaction();
    const int before = writes;
    flynose::status = guard;
    us = 10000;
    flyBeforeReaction();
    assert(stopped && token == T_REST && writes == before);
  }
  stageFollow();
  flynose::status = flynose::Follow::advance;
  flyBeforeReaction();
  levelcheck::live = false;
  us = 10000;
  flyBeforeReaction();
  assert(stopped && token == T_REST && gaitFrames == 1);

  auto stageContact = [] {
    flyMode = NoseMode::off;
    stopped = false;
    armed = false;
    gaitFrames = 0;
    newCmdIdx = 0;
    us = 0;
    cmd(T_SKILL, "up");
    flyUsbCommand(true, 0);
    cmd('?', "contact");
    assert(flyUsbCommand(true, T_SKILL));
  };
  levelcheck::live = false;
  stageContact();
  assert(!armed);
  levelcheck::live = true;
  stageContact();
  assert(armed);
  flynose::contact = flynose::Contact::advance;
  flyBeforeReaction();
  assert(contactFrame == 1 && gaitFrames == 1);
  us = 15000;
  flyBeforeReaction();
  assert(contactFrame == 2 && gaitFrames == 2);
  us = 30000;
  flynose::contact = flynose::Contact::slow;
  flyBeforeReaction();
  assert(contactSlow && contactFrame == 2 && gaitFrames == 2);
  us = 50000;
  flyBeforeReaction();
  assert(contactFrame == 3 && gaitFrames == 3);
  flynose::contact = flynose::Contact::advance; // slow remains latched
  for (int ms = 51; ms <= 8000; ++ms) {
    us = ms * 1000;
    const auto phase = contactFrame;
    flyBeforeReaction();
    assert(contactFrame == phase || contactFrame == (phase + 1) % 116);
  }
  assert(stopped && token == T_REST && gaitFrames == 230);
  for (auto guard : {flynose::Contact::loss, flynose::Contact::decoy,
                     flynose::Contact::stale}) {
    stageContact();
    flynose::contact = flynose::Contact::slow;
    flyBeforeReaction();
    assert(gaitFrames == 1);
    flynose::contact = guard;
    us = 35000;
    flyBeforeReaction();
    assert(stopped && token == T_REST && gaitFrames == 1);
  }
  stageContact();
  flynose::contact = flynose::Contact::advance;
  flyBeforeReaction();
  newCmdIdx = 2; token = T_REST;
  flyBeforeReaction();
  assert(stopped && token == T_REST && gaitFrames == 1);
}
