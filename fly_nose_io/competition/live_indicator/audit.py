"""Audit a saved indicator trial offline; this entry point does not open a radio."""
import argparse
import json
from pathlib import Path
from .run import audit, factory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial',type=Path)
    root=parser.parse_args().trial
    result=audit(root,factory)
    if result!=json.loads((root/'audit.json').read_text()):
        raise ValueError('saved audit does not reproduce')
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
