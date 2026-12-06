#include <initializer_list>
#include "trace.h"
#include "../../v2/diagnostic.h"
#include <cassert>
int main() {
    motionlink::ImuReading imu;
    imu.update(100,100,-3.35f,2.44f,12.591f*12.591f,0);
    assert(imu.flags == motionlink::acceleration);
    for (unsigned prior : {0u, 3u, 16u, 119u}) {
        standtrace::Trace t;
        standtrace::Sample s{}; int rel; uint8_t cause;
        for (unsigned i=0; i<prior+1+32; ++i) {
            assert(!t.take(s,rel,cause));
            t.record({i,0,0,static_cast<uint16_t>(i==prior?12591:9810),0},i==prior?1:0);
        }
        t.record({999,0,0,0,0},2);
        for (int i=-int(prior<16?prior:16); i<=32; ++i) {
            assert(t.take(s,rel,cause) && rel==i && cause==1 && s.ms==unsigned(int(prior)+i));
            assert(s.acceleration1000==(i==0?12591:9810));
        }
        assert(!t.take(s,rel,cause));
    }
}
