"""Exact large-junction routing on the noisy-volume performance path."""

from itertools import combinations

import numpy as np
import pytest

from identifyfibers_engine import volume_trace as vt


def _exhaustive_pairs(vectors, angle_limit):
    # Direct reference from 1.0. Every eligible turn enters one global sort.
    options = []
    for a, b in combinations(sorted(vectors), 2):
        if a[0] == b[0]:
            continue
        angle = np.degrees(np.arccos(np.clip(-vectors[a] @ vectors[b], -1, 1)))
        if angle <= angle_limit + 1e-8:
            options.append((angle, a, b))
    used = set()
    for _, a, b in sorted(options):
        if a not in used and b not in used:
            used.update((a, b))
            yield a, b


@pytest.mark.parametrize("limit", [0., 22.5, 35., 90.])
def test_pairing_preserves_ties_boundaries_and_same_branch_exclusion(limit):
    rng = np.random.default_rng(209)
    directions = rng.integers(-3, 4, size=(42, 3)) * [.23, .1, .1]
    directions = directions[np.linalg.norm(directions, axis=1) > 0]
    # Degrees on both sides of the existing tolerance and near-equal turns.
    angles = np.radians(limit + np.array([-2e-8, -1e-12, 0, 1e-12, 2e-8]))
    boundary = np.column_stack((-np.cos(angles), np.sin(angles), angles * 0))
    directions = np.vstack(([1, 0, 0], boundary, directions, -directions[:18]))
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    vectors = {divmod(i, 2): directions[i] for i in reversed(range(len(directions)))}
    assert sorted(vt._match_arms(vectors, limit)) == sorted(_exhaustive_pairs(vectors, limit))


def test_many_tied_arms_match_in_lexicographic_order():
    # More than 250,000 admissible pairs, all with zero turn.
    unit = np.array([1., 0., 0.])
    vectors = {(i, 0): unit if i < 512 else -unit for i in range(1024)}
    assert sorted(vt._match_arms(vectors, 35)) == [
        ((i, 0), (i + 512, 0)) for i in range(512)
    ]


@pytest.mark.parametrize("pitch", [(1., 1., 1.), (.19, .1, .13)])
@pytest.mark.parametrize("queries", [1, 100])
def test_sparse_paths_retain_heap_routes_with_and_without_landmarks(pitch, queries):
    # Remove scattered voxels to interleave angular steps with ties on a grid.
    rng = np.random.default_rng(812)
    mask = rng.random((7, 16, 16)) > .2
    graph = vt._graph(np.argwhere(mask))
    zone = max(vt._components(graph, graph), key=len)
    spacing = np.asarray(pitch)
    solver = vt._Junction(zone, graph, spacing, queries)
    assert (solver.landmarks is not None) == (queries > 1)
    for i, j in rng.integers(0, len(zone), size=(8, 2)):
        a, b = solver.nodes[i], solver.nodes[j]
        assert solver.connect(a, b) == vt._connector(a, b, zone, graph, spacing)
    assert solver.connect(a, a) == [a]


def test_complete_traces_on_dense_junction_match_reference(monkeypatch):
    # A sheet with arms on two sides creates one large zone.
    mask = np.zeros((3, 18, 24), dtype=bool)
    mask[1, 1:17, 5:19] = True
    mask[1, 3:16:2, :] = True
    graph = vt._graph(np.argwhere(mask))
    spacing = np.asarray([.25, .13, .1])
    args = (graph, spacing, 35., .6, mask)
    actual = list(vt._ordered_paths(*args))
    assert any(np.ptp(path[:, 2]) == mask.shape[2] - 1 for path in actual)

    class Original:
        adjusted = None

        def __init__(self, zone, graph, spacing, queries, evidence=None):
            self.args = zone, graph, spacing

        def connect(self, a, b):
            return vt._connector(a, b, *self.args)

    monkeypatch.setattr(vt, "_Junction", Original)
    monkeypatch.setattr(vt, "_match_arms", _exhaustive_pairs)
    expected = list(vt._ordered_paths(*args))
    assert len(expected) == len(actual)
    for ref, new in zip(expected, actual):
        np.testing.assert_array_equal(ref, new)


def test_weak_median_proof_retains_all_passing_paths_including_threshold_ties():
    rng = np.random.default_rng(812)
    mask = rng.random((9, 24, 23)) < .6
    graph = vt._graph(np.argwhere(mask))
    args = (graph, np.asarray([.28, .1, .1]), 35., .8, mask)
    expected = list(vt._ordered_paths(*args))
    rejects = passes = 0
    close = np.float32(.25)
    values = [np.nextafter(close, np.float32(0.)), close,
              np.nextafter(close, np.float32(1.))]
    for score in (np.zeros(mask.shape, np.float32),
                  np.full(mask.shape, close, np.float32),
                  rng.choice(values, size=mask.shape)):
        observed = list(vt._ordered_paths(*args, evidence=(score, float(close))))
        assert len(observed) == len(expected)
        for path, got in zip(expected, observed):
            median = np.median(score[tuple(path.T)])
            if got is None:
                assert median < close
                rejects += 1
            else:
                np.testing.assert_array_equal(got, path)
                passes += int(median >= close)
    assert rejects and passes


def test_rejection_does_not_activate_erosion_fallback(monkeypatch):
    mask = np.zeros((3, 4, 50), bool)
    mask[1, 2, :] = True
    monkeypatch.setattr(vt, "_ordered_paths", lambda *args: iter([None]))
    paths, fallback = vt.traces(mask, mask.astype(float), np.ones(3), 35., .75)
    assert not paths and not fallback
