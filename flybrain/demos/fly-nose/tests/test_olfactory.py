import numpy as np
import pytest
from fly_nose import controller as C
from fly_nose.build import ROLES, pack_file
from fly_nose.encoder import Advert, glomerulus_drive, token_glomeruli
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import evaluate
from flybrain_data.pack import CircuitPack


def test_pack_loads_with_roles_and_glomeruli():
    pack = CircuitPack.from_npz(pack_file())
    role = np.array(pack.metadata["role"])
    glom = np.array(pack.metadata["glomerulus"])
    assert len(role) == len(glom) == pack.n_neurons
    assert set(role) == set(ROLES)
    assert (pack.side == "right").all()
    assert len({g for g in glom[role == "ORN"] if g}) >= 50
    assert pack.metadata["pairs_before_threshold"] > pack.metadata["pairs_after_threshold"] > 0


def test_encoder_is_deterministic_and_sums_adverts():
    assert token_glomeruli("mfr:004c", 54) == token_glomeruli("mfr:004c", 54)
    assert len(set(token_glomeruli("uuid:x", 54))) == 3
    a = Advert(("mfr:004c", "name:a"), -75.0)
    one = glomerulus_drive([a], 54)
    assert (one == glomerulus_drive([a], 54)).all()
    assert np.allclose(glomerulus_drive([a, a], 54), 2 * one)
    assert glomerulus_drive([Advert(("x",), -120.0)], 54).sum() == 0


def test_model_learns_and_prefers_the_target():
    nose = FlyNose(load_variant("connectome"), 0)
    target = [Advert(("mfr:004c", "uuid:t", "name:t"), -60.0)]
    decoy = [Advert(("mfr:004c", "uuid:d", "name:d"), -60.0)]
    nose.learn(target)
    t, d = nose.sniff(target), nose.sniff(decoy)
    assert t.approach == pytest.approx(1.0) and d.approach < t.approach
    assert 0 < t.kc_active.mean() < 0.3 and t.intensity > 0


@pytest.mark.parametrize("state", C.STATES)
@pytest.mark.parametrize("now,prev", [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)])
def test_controller_stops_on_timeout(state, now, prev):
    for ticks in (C.TIMEOUT, C.TIMEOUT + 5):
        for cast in range(C.CAST_MAX):
            assert C.next(state, cast, now, prev, ticks) == (C.STOP, 0, C.HALT)


def test_controller_surge_and_cast():
    assert C.next(C.SURGE, 0, 0.5, 0.5, 0) == (C.SURGE, 0, C.FORWARD)
    assert C.next(C.SURGE, 0, 0.1, 0.5, 0) == (C.CAST_LEFT, 0, C.TURN_LEFT)
    assert C.next(C.CAST_LEFT, 0, 0.1, 0.1, 0) == (C.CAST_LEFT, 1, C.TURN_LEFT)
    assert C.next(C.CAST_LEFT, C.CAST_MAX - 1, 0.1, 0.1, 0) == (C.CAST_RIGHT, 0, C.TURN_RIGHT)
    assert C.next(C.CAST_RIGHT, C.CAST_MAX - 1, 0.1, 0.1, 0) == (C.CAST_LEFT, 0, C.TURN_LEFT)
    assert C.next(C.CAST_RIGHT, 2, 0.9, 0.1, 0) == (C.SURGE, 0, C.FORWARD)
    assert C.next(C.STOP, 0, 0.5, 0.5, 0) == (C.SURGE, 0, C.FORWARD)


@pytest.mark.parametrize("state", C.STATES)
def test_controller_matches_tla_invariants(state):
    for cast in range(C.CAST_MAX):
        for now, prev in [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]:
            for ticks in range(C.TIMEOUT + 2):
                new, new_cast, cmd = C.next(state, cast, now, prev, ticks)
                assert cmd == C.COMMAND[new]
                assert 0 <= new_cast < C.CAST_MAX


def test_selftest_runs_on_the_real_pack():
    r = evaluate("connectome", 0)
    assert 0.02 < r["sparse"] < 0.25
    assert r["tdr"] > 1.0
