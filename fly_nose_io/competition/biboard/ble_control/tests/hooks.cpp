#include <cassert>
#include <initializer_list>
#include <cstdint>
#include "../protocol.h"
enum class NoseMode {off, sniff, waiting};
NoseMode flyMode = NoseMode::off;
bool flyBench=false, sniffCancelled=false, newBoard=false, lowBatteryQ=false, safeRest=false;
int newCmdIdx=0, token=0, imuException=0, lastToken=0;
constexpr int T_REST='d', VOLTAGE=37;
bool usbInput=false, queueEmpty=true, liveLevel=false;
struct { bool available(){return usbInput;} } Serial;
struct Queue {bool cleared(){return queueEmpty;} } queue, *tQueue=&queue;
uint32_t millis(){return 100;}
int analogRead(int pin){assert(pin==37); return 191;}
namespace levelcheck { bool active(){return liveLevel;} }
namespace flynose {
int starts=0,stops=0; bool disconnectDuringStart=false;
bool arm();
void stop(){++stops;}
}
namespace remote {
Status state;
bool requested(){return state.state==State::requested;}
bool acceptRequest(){return state.accept();}
bool ownsActiveRequest(){return state.state==State::running;}
void cancelFromUsb(){state.state=State::stopped;}
void denyRequest(){state.state=State::fault;}
void finished(const char*){state.state=State::fault;}
void batterySample(int, uint32_t){}
}
bool flynose::arm(){++starts; if(disconnectDuringStart) remote::state.disconnect(); return true;}
#include "../wireless_hooks.h"
int main(){
    using remote::State;
    wirelessTick(); assert(!flynose::starts);
    auto request=[](){remote::state.state=State::requested;wirelessTick();};
    request(); assert(!flynose::starts && remote::state.state==State::fault);
    lastToken=T_REST;
    for (auto p:{&newBoard,&queueEmpty,&liveLevel,&usbInput}) {
        *p = !*p; request(); assert(!flynose::starts); *p = !*p;
    }
    imuException=1; request(); assert(!flynose::starts); imuException=0;
    flyMode=NoseMode::waiting; request(); assert(!flynose::starts && !flynose::stops); flyMode=NoseMode::off;
    request(); assert(flynose::starts==1 && flyBench && flyMode==NoseMode::sniff);
    remote::state.disconnect(); wirelessTick(); assert(flynose::stops==1 && sniffCancelled);
    wirelessTick(); assert(flynose::stops==1);
    // Simulate a disconnect in the time between admission and worker creation.
    flyMode=NoseMode::off; flynose::disconnectDuringStart=true; request(); assert(flynose::stops==2);
    flyMode=NoseMode::off; flynose::disconnectDuringStart=false; request();
    usbInput=true; wirelessTick(); assert(flynose::stops==3 && remote::state.state==State::stopped);
}
