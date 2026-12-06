# Outside-agent hill-climb runs (archive)

Four outside agents (g1, g2, c1, c2) each got the same brief (`brief-common.txt`)
plus their own angle (`<name>/brief-angle.txt`) on 2026-12-05 and worked in their
own worktree at commit `a88319d`, DEV seeds only. They were told not to commit.

This folder is a copy of what they left behind. **Nothing here is applied to the
model or imported by any code.** The `.py` files are stored copies, and the
`model.py.patch` files are `git diff` output against `a88319d`, not applied.

| Agent | Files |
|---|---|
| g1 | `report.md`, `orn_noise_bench.py` (was `flybrain/demos/fly-nose/src/fly_nose/`) |
| g2 | `report.md`, `model.py.patch` |
| c1 | `report.md`, `hill-climb-log.md` (was `docs/research/`), `regime_dev.py` (was `flybrain/demos/fly-nose/src/fly_nose/`), `regime-dev-grid.md` and `regime-dev-trials.csv.gz` (were `flybrain/demos/fly-nose/results/`) |
| c2 | `report.md`, `model.py.patch`, `hill-climb-log.md` (was `docs/research/`), `block-610*.jsonl`, `block_readout.py`, `run-block-readout.sh` (were `docs/research/hill-climb/`) |

`report.md` is each agent's final answer, unedited. Their claims were not
re-checked here. The g2 replication that was checked is in `../` and the
`hill-climb-g2rep` work.
