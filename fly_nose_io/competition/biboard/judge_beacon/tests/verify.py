"""Check the transmitted bytes independently against the dog's measured enrollment."""
import json
from pathlib import Path
import subprocess
import tempfile
import uuid

here=Path(__file__).resolve().parent
evidence=here.parents[1]/"evidence/usb-replacement-sniff/floor-contact02-events.jsonl"
receipts=[r["rx"] for line in evidence.read_text().splitlines()
          if (r:=json.loads(line)).get("rx","").startswith("FN ready target=")]
assert len(receipts)==1
ids=[item.split("=")[1] for item in receipts[0].split()[2:]]
expected=["0201061107"+uuid.UUID(uid).bytes[::-1].hex() for uid in ids]
with tempfile.TemporaryDirectory() as t:
    binary=Path(t)/"packet"
    subprocess.run(["c++","-std=c++11","-Wall","-Werror",str(here/"packet.cpp"),"-o",str(binary)],check=True)
    measured=subprocess.check_output([binary],text=True).splitlines()
assert measured==expected, (measured, expected)
for role,uid,data in zip(("target","decoy"),ids,measured):
    print(role,uid,data)
