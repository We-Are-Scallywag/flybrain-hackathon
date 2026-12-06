"""Cross-check signed packet decoding, radio byte order and model channel equivalence."""
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import uuid

from client import frames

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "edge"))
from model_export import channels


def main():
    key, nonce = bytes(range(32)), bytes(range(5,21))
    default = ("707832c4-b2f2-4f2b-86c6-2a4950960bc3", "99967528-0625-472c-8271-6963cb45c351")
    for invalid in (default[0], str(uuid.UUID(int=0)), default[1].upper(),
                    default[1].replace("-", ""), "{"+default[1]+"}", "abc"):
        try:
            frames(default[0],invalid,key,nonce)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted malformed/duplicate/zero identifier")

    rng = random.Random(14271)
    pairs = [default] + [tuple(str(uuid.UUID(int=rng.getrandbits(128))) for _ in range(2))
                         for _ in range(512)]
    with tempfile.TemporaryDirectory() as tmp:
        command = Path(tmp) / "check"
        subprocess.run(["c++","-std=c++11","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined",
                        str(HERE/"check.cpp"),"-lcrypto","-o",command],check=True)
        stream = "\n".join(" ".join(p.hex() for p in frames(t,d,key,nonce)) for t,d in pairs)
        out = subprocess.run([command],input=stream,capture_output=True,text=True,check=True).stdout
        expect = [" ".join([uid, *map(str,channels(uid))]) for pair in pairs for uid in pair]
        if out.splitlines() != expect:
            raise AssertionError("embedded selector/channel mismatch")
    print(f"{len(pairs)} ordered pairs matched model_export.channels, scan roles, and authenticated frames")


if __name__ == "__main__":
    main()
