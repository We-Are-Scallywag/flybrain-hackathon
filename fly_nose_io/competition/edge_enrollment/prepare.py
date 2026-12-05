"""Build the existing scanner unchanged except for the USB enrollment boot hook."""

import sys
from pathlib import Path

Import("env")  # noqa: F821
here = Path(env.subst("$PROJECT_DIR"))  # noqa: F821
edge = here.parent / "edge"
out = Path(env.subst("$BUILD_DIR")) / "fly_nose"  # noqa: F821
sys.path.insert(0, str(edge))
from model_export import FIXTURE_PAIR, generate

# The common exporter handles the pinned model, its SHA and its reference vectors.
# Its accompanying compile-time session.h is isolated in a directory not in CPPPATH.
tables = out / "reference"
generate(tables, FIXTURE_PAIR)
model = (tables / "model.h").read_bytes()
main = (edge / "src/main.cpp").read_text()
include = '#include "session.h"'
boot = "    Serial.begin(115200);"
anchors = (
    include,
    "void setup()",
    boot,
    "if (!responder.selfTest())",
    "if (!btStart()",
)
if any(main.count(anchor) != 1 for anchor in anchors) or sorted(
    anchors, key=main.index
) != list(anchors):
    raise ValueError("upstream scanner boot contract changed; review the USB variant")
variant = main.replace(include, '#include "usb_session.h"').replace(
    boot, boot + "\n    enrollment::waitForUsb();"
)
for name, data in (("model.h", model), ("scanner_variant.inc", variant.encode())):
    path = out / name
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
env.Append(CPPPATH=[str(out), str(edge / "src"), str(here / "src")])  # noqa: F821
