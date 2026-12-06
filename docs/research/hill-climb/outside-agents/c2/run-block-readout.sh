#!/bin/sh
# Run from the worktree root, passing one DEV network seed per invocation.
set -eu
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
exec nice -n 10 gtimeout -k 1 85 \
    /Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon/flybrain/.venv/bin/python \
    -S -B -u docs/research/hill-climb/block_readout.py "$@"
