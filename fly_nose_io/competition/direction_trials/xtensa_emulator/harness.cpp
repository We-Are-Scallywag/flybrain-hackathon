// Only this UART and native-stdio adapter is specific to the experiment.
// The controller body on both architectures is compiled from the production headers.
#include <cstdint>
#include <cstring>
#include "plan.h"
#include "choose.h"

#ifdef ARDUINO
#include <Arduino.h>
#else
#include <cstdio>
#endif

static active_search::Plan plan;
static int16_t sites[4][four_site::windows];
static constexpr unsigned maxBatch = 8;
static const char banner[] = "FLYNOSE-LX6-1\n";

static int inputByte() {
#ifdef ARDUINO
    while (!Serial.available()) delay(1);
    return Serial.read();
#else
    return std::getchar();
#endif
}

static void output(const uint8_t* bytes, unsigned count) {
#ifdef ARDUINO
    Serial.write(bytes,count);
    Serial.flush();
#else
    std::fwrite(bytes,1,count,stdout);
    std::fflush(stdout);
#endif
}

// Under QEMU, the basic-block log includes these symbols' Xtensa addresses.
// Separate from the UART, so --native and ROM-booted firmware take identical paths.
extern "C" __attribute__((noinline)) int selectFourSite() { return four_site::choose(sites); }
extern "C" __attribute__((noinline)) void tickPlan(uint32_t when) { plan.tick(when); }

static void apply(const uint8_t* input,uint8_t* reply) {
    uint8_t opcode = input[0], role = input[1];
    int16_t level = int16_t(uint16_t(input[2]) | uint16_t(input[3])<<8);
    uint32_t when = uint32_t(input[4]) | uint32_t(input[5])<<8 |
                    uint32_t(input[6])<<16 | uint32_t(input[7])<<24;
    int choice = -2;
    switch (opcode) {
    case 'S': plan.start(when); break;
    case 'P': plan.packet(when,role,level); break;
    case 'T': tickPlan(when); break;
    case 'A': plan.atStand(when); break;
    case 'Z':
        for (auto &site: sites) for (auto &window: site) window=four_site::missing;
        break;
    case 'F':
        if (role<4 && when<four_site::windows) sites[role][when]=level;
        else choice=-3;
        break;
    case 'C': choice=selectFourSite(); break;
    case 'H': break; // Return a caller-chosen 32-bit UART challenge in the delta fields.
    default: choice=-3; break;
    }
    reply[0]=plan.step; reply[1]=plan.reason; reply[2]=plan.moves; reply[3]=plan.tumbles;
    uint16_t a = opcode=='H' ? uint16_t(when) : uint16_t(plan.delta2[0]);
    uint16_t b = opcode=='H' ? uint16_t(when>>16) : uint16_t(plan.delta2[1]);
    reply[4]=uint8_t(a); reply[5]=uint8_t(a>>8);
    reply[6]=uint8_t(b); reply[7]=uint8_t(b>>8);
    reply[8]=uint8_t(choice);
}

static bool batch() {
    int n=inputByte();
    if (n<=0 || unsigned(n)>maxBatch) return false;
    uint8_t input[8], replies[maxBatch*9];
    for (int i=0;i<n;++i) {
        for (auto &byte: input) {
            int c=inputByte();
            if (c<0) return false;
            byte=uint8_t(c);
        }
        apply(input,replies+9*i);
    }
    output(replies,unsigned(n)*9);
    return true;
}

#ifdef ARDUINO
void setup() {
    Serial.begin(115200);
    output(reinterpret_cast<const uint8_t*>(banner),sizeof(banner)-1);
}
void loop() { batch(); }
#else
int main() {
    output(reinterpret_cast<const uint8_t*>(banner),sizeof(banner)-1);
    while(batch()) {}
}
#endif
