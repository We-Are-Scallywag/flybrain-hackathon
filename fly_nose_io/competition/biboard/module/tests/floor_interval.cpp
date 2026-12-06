#include "gate.h"
#include "follow.h"
#include "contact.h"
#include <cassert>

int main() {
    using namespace flynose;
    static_assert(fly::windowMs==1500, "floor test requires 1.5 s reducer");
    fly::Queue q; fly::Window w; Gate g; FollowGate follow;
    assert(g.arm(0));
    assert(q.push(1450,0,-64));
    assert(q.close(1499,w)==fly::Close::waiting);
    assert(q.close(1500,w)==fly::Close::ready && w.size==1);
    fly::Decision d; d.selected=fly::Selection::target;
    d.counts[0]=d.counts[1]=10; d.levels[0]=-64; d.levels[1]=-72;
    d.scores[0]=.9; d.scores[1]=.01;
    // Rehearse actual paired compute of 991 and 967 ms plus host elapsed overhead.
    assert(g.publish(2491,1500,true,1440)); follow.observe(1500,d);
    assert(!g.trailEligible(2491));
    assert(g.publish(4023,3000,true,2930)); follow.observe(3000,d);
    assert(g.trailEligible(4023));
    assert(follow.poll(4023,g.running(4023),g.trailEligible(4023),Radio::valid)==Follow::advance);
    // Waiting for a new neural result cannot excuse stale live radio.
    assert(follow.poll(4024,true,true,Radio::loss)==Follow::loss);
    assert(!g.publish(6000,4500,true,4400)); // exact maximum compute/lag
    assert(!g.running(6000));
    ContactGate contact;
    contact.observe(1500,d,1460); assert(contact.poll(2350,true,Radio::valid)==Contact::wait);
    contact.observe(3000,d,2960); assert(contact.poll(3850,true,Radio::decoy)==Contact::wait);
    assert(contact.poll(3880,true,Radio::valid)==Contact::advance);
    auto decoy=contact, drop=contact, stale=contact, cap=contact, invalid=contact;
    assert(contact.poll(4000,true,Radio::near)==Contact::slow);
    assert(contact.poll(4010,true,Radio::valid)==Contact::slow);
    assert(contact.poll(4011,false,Radio::valid)==Contact::expired);
    assert(decoy.poll(3881,true,Radio::decoy)==Contact::decoy);
    assert(decoy.poll(3882,true,Radio::near)==Contact::decoy);
    assert(drop.poll(3881,true,Radio::loss)==Contact::loss);
    assert(stale.poll(6000,true,Radio::valid)==Contact::stale);
    d.selected=fly::Selection::none;
    invalid.observe(4500,d,-1); assert(invalid.poll(5300,true,Radio::near)==Contact::loss);
    d.selected=fly::Selection::target;
    for (unsigned end=4500;end<=10500;end+=1500) cap.observe(end,d,end-50);
    assert(cap.poll(11879,true,Radio::valid)==Contact::advance);
    assert(cap.poll(11880,true,Radio::valid)==Contact::expired);
    d.levels[0]=-53;
    ContactGate alreadyNear;
    alreadyNear.observe(1500,d,1450); alreadyNear.observe(3000,d,2950);
    assert(alreadyNear.poll(3800,true,Radio::near)==Contact::slow);
    FreshPair pair;
    pair.push(0,100,-50);pair.push(0,150,-49);pair.push(1,110,-41);pair.push(1,155,-41);
    assert(pair.contactRadio(200,false)==Radio::decoy);
    pair.push(1,170,-70);pair.push(1,180,-70);pair.push(1,185,-69);
    assert(pair.contactRadio(200,true)==Radio::near);
    assert(pair.contactRadio(850,false)==Radio::loss);

}
