"""Compile the search policy and replay V2's native receiver and PWM fixture against staged code."""
from pathlib import Path
import argparse
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent

def check(stage):
    src=stage/"src"
    fixed=HERE.parent/"v2"/"tests"
    with tempfile.TemporaryDirectory() as scratch:
        tmp=Path(scratch)
        flags=["c++","-std=c++11","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all"]
        subprocess.run(flags+[HERE/"verify.cpp","-o",tmp/"plan"],check=True)
        subprocess.run([tmp/"plan"],check=True)
        fixture=(fixed/"receiver.cpp").read_text()
        for old,new in [
            ('#include "../motion_link.cpp"', '#include "motion_link.cpp"'),
            ('#include "../hooks.h"', '#include "hooks.h"'),
            ('#include "../../../module/', '#include "module/'),
            ('bool trailEligible() {','bool searchEligible() { return classifier.searchEligible(clockMs) && pairs.eligible(clockMs); }\nbool trailEligible() {'),
            ('static void calibratedPWM(int j, int v) {',
             'static int lastWriteJoint = -1;\nstatic void calibratedPWM(int j, int v) {\n    lastWriteJoint = j;'),
            ('int main() {','void v2_cases() {'),
            ('return 0;', 'return;'),
        ]:
            fixture=fixture.replace(old,new)
        (tmp/"receiver.cpp").write_text(fixture+"\n"+(HERE/"receiver.inc").read_text())
        subprocess.run(flags+["-DFLYNOSE_DOG_WINDOW_MS=1500","-I",fixed,"-I",src/"competition/edge/src",
                               "-I",src,tmp/"receiver.cpp","-o",tmp/"receiver"],check=True)
        subprocess.run([tmp/"receiver"],check=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",type=Path)
    check(p.parse_args().stage)
