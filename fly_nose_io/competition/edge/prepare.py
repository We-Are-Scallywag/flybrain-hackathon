"""PlatformIO prebuild. Generated tables live in the build directory."""

import os
import sys
from pathlib import Path

Import("env")  # noqa: F821
root = Path(env.subst("$PROJECT_DIR"))  # noqa: F821
sys.path.insert(0, str(root))
from model_export import FIXTURE_PAIR, generate

out = Path(env.subst("$BUILD_DIR")) / "fly_nose"  # noqa: F821
pair = (
    FIXTURE_PAIR
    if env.subst("$PIOENV") == "xiao_fixture"  # noqa: F821
    else (
        os.getenv("FLYNOSE_TARGET_UUID"),
        os.getenv("FLYNOSE_DECOY_UUID"),
    )
)
generate(out, pair)
env.Append(CPPPATH=[str(out)])  # noqa: F821
