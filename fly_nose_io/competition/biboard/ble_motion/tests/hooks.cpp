// Trace the same loop and per-leg checks compiled into the commissioning image.
#include "../motion_link.h"
#include "../../module/gate.h"
#include <algorithm>
#include <cassert>
#include <cstring>
#include <cstdio>

static uint32_t clockMs;
static uint32_t millis(){ return clockMs; }
static motionlink::Gate gate;
namespace motionlink {
Gate snapshot(){ gate.advance(clockMs); return gate; }
void ackRest(uint32_t e){ if (gate.epoch == e) gate.restConfirmed(clockMs); }
void ackStand(uint32_t e){ if (gate.epoch == e) gate.standConfirmed(clockMs); }
void ackTarget(uint32_t e){ if (gate.epoch == e) gate.targetConfirmed(clockMs); }
void abort(uint32_t e, Outcome why){ if (gate.epoch == e) gate.fail(why); }
}
enum class NoseMode { off };
static NoseMode flyMode=NoseMode::off;
namespace levelcheck { bool active(){return false;} }
static bool newBoard=false, icmQ=true, imuException=false, flyBench=false, motionStockRest=true;
static bool lowBatteryQ=false;
static char token=0, lastToken='d', T_REST='d';
static int newCmdIdx=0, rawAdc=3100, VOLTAGE=0;
struct Queue {bool cleared(){return true;}} q, *tQueue=&q;
struct Port {bool available(){return false;}} Serial;
static int analogRead(int){return rawAdc;}
static const int8_t wkF[12]={1}, bkF[12]={1}, vtL[12]={1}, up[20]={1};
static int currentAng[16]={};
static unsigned reads=0, killAfter=0, shutdowns=0;
static void shutServos(){ ++shutdowns; }
static int pgm_read_byte(const int8_t *p){ return *p; }
static int constrain(int x,int low,int high){return std::max(low,std::min(high,x));}
static void calibratedPWM(int j,int v){ currentAng[j]=v; if (++reads==killAfter) gate.invalidate(); }
static flynose::Gate classifier;
static bool armed=false;
namespace flynose {
bool arm(){armed=classifier.arm(clockMs);return armed;}
void stop(){classifier.stop();}
bool trailEligible(){return classifier.trailEligible(clockMs);}
}
#include "../hooks.h"

static void at(uint32_t t){clockMs=t; gate.observe(clockMs,true);}
static void reachReady(){
    gate.invalidate(); clockMs=0; wirelessMotionTick(); at(10); assert(gate.submit(3,clockMs));
    assert(wirelessMotionTick()); at(20); assert(gate.submit(4,clockMs));
    for(unsigned t=30;t<=4030;t+=50){at(t); assert(gate.submit(6,t)); wirelessMotionTick();}
    assert(gate.phase==motionlink::qualified);
    assert(gate.submit(5,clockMs)); wirelessMotionTick();
    assert(gate.phase==motionlink::ready);
}
int main(){
    reachReady(); unsigned initial=reads; at(4040); assert(gate.submit(7,clockMs));
    killAfter=reads+2; wirelessMotionTick(); assert(reads==initial+2 && !gate.working() && shutdowns);
    reachReady(); at(4040); initial=reads; rawAdc=2500;
    assert(gate.submit(7,clockMs)); wirelessMotionTick(); assert(reads==initial && gate.outcome==motionlink::power);
    rawAdc=3100;
    reachReady(); at(4040); initial=reads;
    assert(gate.submit(11,clockMs)); wirelessMotionTick(); assert(armed);
    // No windows and then a published decoy/loss window permit zero gait writes.
    assert(classifier.publish(4040,4040,false)); wirelessMotionTick(); assert(reads==initial);
    for (unsigned t=4090;t<=7240;t+=50) {
        at(t); gate.submit(6,t);
        if (t==5540 || t==7040) assert(classifier.publish(t,t,true,t-10));
        wirelessMotionTick();
        if(t<=7040) assert(reads==initial);
    }
    assert(reads>initial && gate.phase==motionlink::done);
    puts("PASS real hooks: disconnect after joint 2, low rail, absent/decoy/single target window, two fresh decisions");
}
