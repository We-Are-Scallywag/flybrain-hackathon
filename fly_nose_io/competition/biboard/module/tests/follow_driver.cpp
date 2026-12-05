#include "gate.h"
#include "follow.h"
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

struct Event {
    char kind{};
    int ms{}, role{}, rssi{}, end{};
    fly::Decision d{};
};

int main() {
    using namespace flynose;
    std::vector<Event> events;
    for (std::string line; std::getline(std::cin,line);) {
        std::istringstream input(line);
        Event e; input >> e.kind >> e.ms;
        if (e.kind == 'P') input >> e.role >> e.rssi;
        else if (e.kind == 'W') {
            int sel;
            input >> e.end >> sel >> e.d.counts[0] >> e.d.counts[1] >> e.d.levels[0] >> e.d.levels[1]
                  >> e.d.scores[0] >> e.d.scores[1];
            e.d.selected=static_cast<fly::Selection>(sel);
        } else return 2;
        if (!input || (!events.empty() && events.back().ms > e.ms)) return 3;
        events.push_back(e);
    }
    if (events.empty()) return 4;
    std::map<int,fly::Window> windows;
    Gate gate; FreshPair raw; FollowGate f;
    gate.arm(0); Follow previous=Follow::wait; size_t i=0;
    const char *names[] = {"wait","advance","pause_near","near","loss","decoy","stale","expired"};
    for (int now=0; now<=events.back().ms+2000; ++now) {
        while (i<events.size() && events[i].ms==now) {
            const auto &e=events[i++];
            if (e.kind=='P') {
                raw.push(e.role,now,e.rssi);
                auto &w=windows[(now/intervalMs+1)*intervalMs];
                w.end=(now/intervalMs+1)*intervalMs;
                if (w.size>=fly::capacity) return 5;
                w.raw[w.size++]={static_cast<uint32_t>(now),static_cast<uint8_t>(e.role),static_cast<int8_t>(e.rssi)};
            }
            else {
                gate.publish(now,e.end,e.d.selected==fly::Selection::target,pairedReportMs(windows[e.end],e.d,0));
                f.observe(e.end,e.d);
            }
        }
        Follow cur=f.poll(now,gate.running(now),gate.trailEligible(now)&&raw.eligible(now),raw.followRadio(now));
        if (cur!=previous) std::cout<<now<<" "<<names[static_cast<unsigned>(cur)]<<"\n";
        previous=cur;
    }
}
