"""Run the staged search receiver on a simulated clock with the pinned model and Petoi skills."""
import argparse
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
NATIVE = HERE.parents[1] / "v2" / "tests"


def section(source, start, end):
    if source.count(start) != 1:
        raise ValueError(f"expected one staged {start!r}")
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


def run(stage):
    src = Path(stage) / "src"
    slew = (src / "entry_slew.h").exists()
    model = (src / "module/fly_nose.cpp").read_text()
    queries = section(model, "bool searchContinuing()", "bool trailEligible()")
    publish = section(model, "const auto contactPair = ", '        if (!accepted) {')
    native = (NATIVE / "receiver.cpp").read_text().split("static void reachQualified()")[0]
    native = native.replace('#include "../motion_link.cpp"', '#include "motion_link.cpp"')
    native = native.replace('#include "../hooks.h"', '#include "hooks.h"')
    native = native.replace('#include "../../../module/', '#include "module/')
    native = native.replace('static flynose::Gate classifier;', '''
#include "module/walk_evidence.h"
#include "module/follow.h"
#include "module/contact.h"
#include "session.h"
static void delayMicroseconds(unsigned us) { clockMs += us / 1000; }
static flynose::Gate classifier;''')
    native = native.replace('namespace flynose {', '''namespace flynose {
static Gate &gate = classifier;
static FreshPair &recent = pairs;
static WalkEvidence walkEvidence;
static FollowGate followGate;
static ContactGate contactGate;
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
static int64_t nowMs() { return clockMs; }
static bool fault;
static void failLocked(const char *) { assert(false && "unexpected late model result"); }
''' + queries + '''
static void publishDecision(const fly::Window &window, const fly::Decision &d, int64_t epoch) {
''' + publish + '''
    assert(accepted);
}
''')
    native = native.replace(section(native, "static const int8_t wkF[", "static int currentAng"), '''
#define PROGMEM
namespace petoi {
#include "stock/InstinctBittleESP.h"
}
#undef PROGMEM
using petoi::wkF;
using petoi::bkF;
using petoi::vtL;
using petoi::up;
static_assert(sizeof(wkF) == 4 + 116 * 8, "expected real pinned gait table");
''')
    with tempfile.TemporaryDirectory() as scratch:
        cpp = Path(scratch) / "walk_receiver.cpp"
        exe = Path(scratch) / "walk_receiver"
        cpp.write_text(native + (HERE / "test_walk_receiver.inc").read_text())
        subprocess.run([
            "c++", "-std=c++11", "-O2", "-fno-fast-math", "-ffp-contract=off",
            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
            "-fno-sanitize-recover=all", "-DFLYNOSE_DOG_WINDOW_MS=1500",
            f"-DFLY_TEST_SLEW={int(slew)}",
            "-I", NATIVE, "-I", src / "competition/edge/src", "-I", src,
            cpp, "-o", exe,
        ], check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    run(parser.parse_args().stage)
