"""Property tests for independent component ordering and exact score cache."""

import numpy as np
from identifyfibers_engine import fire2d as f


def test_processing_order_does_not_change_seed_ties_or_traces(monkeypatch):
    mask = np.zeros((116, 145), dtype=bool)
    for i in range(7):
        y = i * 16 + 8
        mask[y - 1 : y + 2, 5:139] = True
        mask[y - 3 : y + 4, i * 7 + 22 : i * 7 + 32] = True
        mask[y - 5 : y + 5, 106 - i * 6 : 108 - i * 6] = True
    observed, dist, seeds = f.trace_network(mask)
    # Suppress only the scheduling permutation inside FIRE.
    argsort = np.argsort

    def identity(x, *args, **kw):
        if kw.get("kind") == "stable" and len(x) == len(seeds):
            return np.arange(len(x))
        return argsort(x, *args, **kw)

    monkeypatch.setattr(f.np, "argsort", identity)
    expected, dist0, seeds0 = f.trace_network(mask)
    np.testing.assert_array_equal(seeds, seeds0)
    np.testing.assert_array_equal(dist, dist0)
    assert len(expected) == len(observed) > 0
    for p, q in zip(observed, expected):
        np.testing.assert_array_equal(p, q)


def test_only_peak_indices_reused_and_ray_support_checked():
    d = np.zeros((15, 51))
    d[7, 11] = d[7, 33] = 2.0
    d[7, 44] = np.nextafter(2.0, 0.0)
    mask = np.ones(d.shape, bool)
    mask[7, 32] = False
    rows = []

    def cache(key):
        rows.append(key)
        return tuple(f._ring_peaks(np.frombuffer(key, dtype=float)))

    for x, expected in [(8, [(7, 11)]), (30, []), (41, [(7, 44)])]:
        assert f._ring_candidates((7, x), 3, d, mask, peak_cache=cache) == expected
    assert rows[0] == rows[1] and rows[1] != rows[2]
