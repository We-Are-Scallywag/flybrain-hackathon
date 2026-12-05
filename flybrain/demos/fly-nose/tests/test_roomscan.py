import numpy as np
import pytest

from fly_nose import roomscan

pytestmark = pytest.mark.skipif(not roomscan.SCAN.exists(), reason="room scan not checked out")


def test_venue_scan_loads():
    layout = roomscan.load()
    assert layout.walls.shape[1:] == (2, 2) and len(layout.walls) >= 33
    assert len(layout.passages) == 12  # 10 doors + 2 openings
    assert layout.obstacles.shape[1:] == (4, 2)
    assert {label for label, _ in layout.sections} >= {"kitchen", "diningRoom"}


def test_door_gaps_are_cut():
    layout = roomscan.load()
    wall_len = np.linalg.norm(layout.walls[:, 1] - layout.walls[:, 0], axis=1).sum()
    door_len = np.linalg.norm(layout.passages[:, 1] - layout.passages[:, 0], axis=1).sum()
    assert door_len > 5 and wall_len > 50
    mids = layout.passages.mean(axis=1)
    for m in mids:
        on_wall = [
            abs((b - a)[0] * (m - a)[1] - (b - a)[1] * (m - a)[0]) / np.linalg.norm(b - a) < 0.05
            and min(np.linalg.norm(m - a), np.linalg.norm(m - b)) > 0.05
            and np.dot(m - a, b - m) > 0
            for a, b in layout.walls
        ]
        assert not any(on_wall), "a door midpoint still lies on a wall"
