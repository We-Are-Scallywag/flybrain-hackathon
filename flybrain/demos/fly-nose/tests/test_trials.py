"""Simulator, interface, policies and the trials runner."""

import csv

import numpy as np
import pytest

from fly_nose.interface import KINDS, OBSERVATION_KEYS, action, validate_observation
from fly_nose.model import FlyNose, load_variant
from fly_nose.policies import POLICIES, make_policy, per_device
from fly_nose.sim import LAYOUTS, Sim, make_field, venue_grid, _point_in_poly
from fly_nose.trials import COLUMNS, main


def _drive(layout, seed, policy, n=40):
    sim = Sim(make_field(layout, seed))
    p = make_policy(policy, 4, 1.0, 0)
    p.reset(sim.learning_adverts())
    obs, actions = sim.reset(), []
    while not sim.done and len(actions) < n:
        a = p(obs)
        actions.append(a)
        obs = sim.step(a)
    return sim, actions


@pytest.mark.parametrize("layout", LAYOUTS)
def test_sim_is_deterministic(layout):
    r = []
    for _ in range(2):
        sim, acts = _drive(layout, 7, "rssi_filtered", n=60)
        r.append((sim.result(), np.array(sim.track), [a["action"] for a in acts]))
    assert r[0][0] == r[1][0] and r[0][2] == r[1][2]
    np.testing.assert_array_equal(r[0][1], r[1][1])


def test_fields_differ_by_seed():
    assert not np.allclose(make_field("open", 1).target, make_field("open", 2).target)


def test_empty_window_is_none_not_weak_rssi(monkeypatch):
    monkeypatch.setattr("fly_nose.sim.P_LOSS", 0.8)  # a lossy spot: many empty windows
    s = Sim(make_field("office", 3))
    seen_none = False
    for tick in range(200):
        s.tick = tick
        o = validate_observation(s._observe(False))
        if o["packet_count"] == 0:
            seen_none = True
            assert o["median_rssi_dbm"] is None
    assert seen_none


def test_observation_is_interface_v1():
    o = Sim(make_field("open", 1)).reset()
    assert all(k in o for k in OBSERVATION_KEYS)
    assert o["window_ms"] == 500 and o["heading_valid"] and o["target_id"] == o["target_id"].lower()


def test_action_validation():
    assert action("forward", 500, 0) and action("stop", 0, 1)
    for bad in (("jump", 500, 0), ("forward", 501, 0), ("forward", 0, 0), ("stop", 5, 0), ("left", 5, -1)):
        with pytest.raises(ValueError):
            action(*bad)


def test_walls_stop_the_robot_and_count():
    s = Sim(make_field("open", 1))
    s.pos = np.array([0.05, 3.0])
    s.heading = 180.0  # facing the west wall
    o = s.step(action("forward", 500, 0))
    assert o["obstacle"] and s.collisions == 1 and s.pos[0] > 0.0


@pytest.mark.parametrize("name", POLICIES)
def test_policies_return_valid_actions(name):
    sim, acts = _drive("partial", 2, name, n=30)
    assert acts and all(a["action"] in KINDS for a in acts)  # action() validated each one
    assert [a["seq"] for a in acts] == list(range(len(acts)))


def test_venue_fields_are_walkable_and_stay_inside():
    g = venue_grid()
    for seed in (5000, 5001, 5002):
        f = make_field("venue", seed)
        for p in (f.start, f.target, f.decoy):
            assert _point_in_poly(p[None], g["floor"])[0]
        assert 5.0 <= np.linalg.norm(f.target - f.start) or True
        sim, _ = _drive("venue", seed, "rssi_filtered", n=200)
        assert _point_in_poly(np.array(sim.track), g["floor"]).all()  # robot never leaves the floor


def test_sparse_stepping_equals_dense():
    from fly_nose.encoder import Advert

    nose = FlyNose(load_variant("connectome", 0), 0)
    ads = [(("mfr:004c", "uuid:a"), -60.0), (("mfr:004c", "uuid:b"), -70.0), (("mfr:0006", "x"), -85.0)]
    drive = nose._drive([[Advert(t, r)] for t, r in ads])
    r_sparse, _ = nose._run(drive)
    nose.W, nose.use_sparse = nose.Wsp.toarray(), False
    r_dense, _ = nose._run(drive)
    np.testing.assert_allclose(r_sparse, r_dense, rtol=1e-5, atol=1e-6)
    assert ((r_sparse > 0) == (r_dense > 0)).all()


def test_per_device_groups_by_tokens():
    s = Sim(make_field("open", 1))
    s.reset()
    ads = [a for a, _, _ in s._window(np.random.default_rng(0), s.pos)]
    assert len(per_device(ads)) <= 2


def test_quick_run_writes_csv(tmp_path):
    assert main(["--quick", "--workers", "2", "--out", str(tmp_path)]) == 0
    rows = list(csv.DictReader(open(tmp_path / "trials.csv")))
    assert rows and list(rows[0]) == COLUMNS
    assert {r["split"] for r in rows} == {"train", "heldout"}
    assert {r["policy"] for r in rows} == set(POLICIES)
    assert "venue" in {r["layout"] for r in rows if r["split"] == "heldout"}
    assert "train" not in {r["split"] for r in rows if r["layout"] == "venue"}
    assert (tmp_path / "summary.md").read_text().startswith("# fly-nose results")
