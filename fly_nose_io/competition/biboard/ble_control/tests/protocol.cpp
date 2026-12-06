#include "../protocol.h"
#include "../power.h"
#include <cassert>
#include <initializer_list>
#include <climits>

using namespace remote;

int main() {
    uint8_t tag[16]{}, cmd[17]{1};
    assert(validate(cmd,17,tag,State::idle,false,0,true) == Result::ok);
    for (unsigned i=0;i<16;++i) {
        cmd[i+1] ^= 1;
        assert(validate(cmd,17,tag,State::idle,false,0,true)==Result::unauthorized);
        cmd[i+1] ^= 1;
    }
    for (unsigned i=0;i<256;++i) {
        cmd[0]=i;
        if (i != 1 && i != 2) assert(validate(cmd,17,tag,State::idle,false,0,true)==Result::invalid);
    }
    cmd[0]=1;
    for (size_t i=0;i<=100;++i)
        if (i!=17) assert(validate(cmd,i,tag,State::idle,false,0,true)==Result::invalid);
    assert(validate(cmd,17,tag,State::idle,true,0,true)==Result::invalid);
    assert(validate(cmd,17,tag,State::idle,false,1,true)==Result::invalid);
    assert(validate(cmd,17,tag,State::idle,false,0,false)==Result::invalid);
    for(auto state:{State::running,State::requested,State::complete,State::disconnected,State::stopped,State::fault})
        assert(validate(cmd,17,tag,state,false,0,true)==Result::busy);
    cmd[0]=2;
    assert(validate(cmd,17,tag,State::running,false,0,true)==Result::ok);
    assert(validate(cmd,17,tag,State::requested,false,0,true)==Result::ok);
    assert(validate(cmd,17,tag,State::idle,false,0,true)==Result::busy);
    Status status{};
    assert(!status.accept() && !status.disconnect());  // unsolicited link alone cannot start anything
    status.state=State::requested; assert(status.disconnect() && !status.accept());
    status.state=State::requested; assert(status.accept()); assert(status.disconnect() && !status.accept());
    status.counts[0]=256; status.medianHalfDbm[0]=-135; status.endMs=1500;
    uint8_t raw[20]{};
    status.encode(raw,false);
    for(int i=2;i<20;++i) assert(!raw[i]);
    status.encode(raw,true);
    assert(raw[4]==0xdc && raw[5]==5 && raw[8]==0 && raw[9]==1);
    assert(raw[16]==0x79 && raw[17]==0xff && raw[18]==0 && raw[19]==0x80);
    Power pw{};
    pw.encode(raw,0);
    assert(raw[1]==0 && raw[2]==0xff && raw[3]==0xff);
    pw.sample(191,100); pw.flag(true,100); pw.encode(raw,200);
    assert(raw[1]==7 && (raw[2]+256*raw[3])==2271 && raw[4]==100 && raw[8]==100);
    pw.sample(3090,3001); pw.encode(raw,3100);  // change rail without inventing a stock flag
    assert((raw[1]&1) && !(raw[1]&4) && (raw[2]+256*raw[3])==7900);
    pw.encode(raw,5501);
    assert(!(raw[1]&1) && raw[2]==0xff && raw[3]==0xff);
    pw.sample(0,5502); pw.encode(raw,5502); assert(!(raw[1]&1));
    pw.sample(4095,5503); pw.encode(raw,5503); assert(!(raw[1]&1));
    pw.sample(191,UINT32_MAX-40); pw.encode(raw,19); assert(raw[4]==60);
}
