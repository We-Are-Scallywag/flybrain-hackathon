# Fly Nose submission handoff

**Team** We Are Scallywag · **Members** Brian Burkett and Brett Bonner · **Project** Fly Nose

**Devices** Petoi Bittle X robot dog and Seeed Studio XIAO ESP32-S3. **Code and instructions for judges** [AGENTS.md](../AGENTS.md). The judge can use their own XIAO as the target with a second XIAO or a Linux laptop as the decoy.

**What the fly wiring does**  
The Bittle uses a 4,337-neuron slice of FlyWire's olfactory circuit to learn the Bluetooth signature of an enrolled beacon as a synthetic scent. The fly wiring groups receptor neurons of the same type, so different surviving receptor cells can still convey the same odor identity. We compared the original circuit with degree-rewired and random wiring.

**Baseline and numbers**  
On 8,400 paired simulated 12-way odor queries built from measured receptor responses, the untrained fly circuit scored 94.19% and a small neural network trained from scratch on 256 episodes scored 86.40%. The difference was 7.79 percentage points (paired 95% interval 4.02–12.17). Degree-rewired wiring scored 8.63%, random wiring 8.79% and averaging by known receptor type 98.58%. [Independent benchmark audit](../fly_nose_io/competition/learned_nose/independent/AUDIT.md)

**What happened on the physical robot**  
The Petoi Bittle X followed the enrolled iPhone 17 Pro Max's Bluetooth scent down a prealigned lane, passed up the 16 Pro decoy and touched the 17 with its nose. During the final approach its own ESP32 heard both phones in all seven windows, learned once and selected the 17 in every subsequent decision. It issued 167 forward gait frames over 6.223 seconds. Brett saw the nose touch and lifted the dog at first contact. [Serial evidence and replay](../fly_nose_io/competition/biboard/evidence/usb-replacement-sniff/floor-contact02-summary.json) · [Witness record](../fly_nose_io/competition/biboard/evidence/usb-replacement-sniff/floor-contact02-operator.json)

**Submission logistics**  
Brian is the sole submitter. Use the team's retro film on Brian's YouTube channel, unlisted, per his Board decision. The organizers' sharing answer is “Ask us first.” The [2:22.5 evidence film](../docs/research/fly-nose-odor-dog-film/fly-nose-physical-contact-final.mp4) is available as a backup. The starter-kit PR field is optional and can be left blank. Link the judging branch's AGENTS.md from the Code field. Brett requests that Brian make the repository public so judges can open it. [Official submission form](https://docs.google.com/forms/d/e/1FAIpQLScthdiByerBH4vGhpZvsFuWlICsIuOzUNQYHP1QGn4wndHvCg/viewform)

