"""3D graph, crossing geometry and signal-preservation checks."""
from itertools import product

import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line_nd

from identifyfibers_engine import volume, volume_trace


def test_forward_graph_matches_all_neighbors_with_corner_suppression():
    rng = np.random.default_rng(34)
    for density in (0., .05, .5, 1.):
        pts = np.argwhere(rng.random((5, 6, 7)) < density)
        ref = {tuple(p): set() for p in pts}
        for p, row in ref.items():
            for offset in volume_trace.OFFSETS:
                q = tuple(np.add(p, offset))
                if q not in ref:
                    continue
                box = product(*[(a, b) if a != b else (a,) for a, b in zip(p, q)])
                if not any(r not in (p, q) and r in ref for r in box):
                    row.add(q)
        assert volume_trace._graph(pts) == ref


@pytest.mark.parametrize('slope', [.25, .5, .75])
@pytest.mark.parametrize('spacing,depth', [((1., 1., 1.), 0), ((2., 1., 1.), 4)])
def test_acute_x_thinned_to_two_ys_preserves_both_opposite_endpoint_pairs(
    slope, spacing, depth
):
    m = np.zeros((23, 89, 89), bool)
    for sign in (-1, 1):
        dz, dy = sign * depth, round(sign * 36 * slope)
        m[line_nd((11-dz, 44-dy, 8), (11+dz, 44+dy, 80), endpoint=True)] = True
    m = ndi.distance_transform_edt(~m, sampling=spacing) <= 2
    cfg = volume.Settings3D(width_min=.5, width_max=4, min_length=7.)
    r = volume.analyze_volume(m.astype(float), spacing, cfg, binary=m)
    np.testing.assert_array_equal(r.labels > 0, m)
    assert len(r.fibers) == 2
    assert sum(f['IntensityIntegrated'] for f in r.fibers) == m.sum()
    signs = []
    for f in r.fibers:
        p = f['path']
        assert m[tuple(p.T)].all()
        assert np.all(np.max(np.abs(np.diff(p, axis=0)), axis=1) == 1)
        a, b = sorted([p[0], p[-1]], key=lambda q: q[2])
        assert a[2] < 18 and b[2] > 70
        assert (a[1]-44)*(b[1]-44) < 0
        if depth:
            assert (a[0]-11)*(b[0]-11) < 0
            assert (a[0]-11)*(a[1]-44) > 0
        signs.append(np.sign(a[1]-44))
    assert sorted(signs) == [-1, 1]


@pytest.mark.parametrize('bridge', [False, True])
def test_parallel_tracks_remain_parallel_even_with_a_transverse_rung(bridge):
    mask = np.zeros((15, 58, 91), bool)
    mask[7, [24, 34], 3:-3] = True
    if bridge:
        mask[7, 24:35, 46] = True
    mask = ndi.distance_transform_edt(~mask) <= 2
    cfg = volume.Settings3D(1., 4., 3)
    r = volume.analyze_volume(mask.astype(float), (1, 1, 1), cfg, binary=mask)
    paths = [f['path'] for f in r.fibers]
    assert len(paths) == (3 if bridge else 2)
    assert sorted(p[0, 1] for p in paths if p[0, 1] == p[-1, 1]) == [24, 34]
    np.testing.assert_array_equal(mask, r.labels > 0)


def test_empty_gap_never_accepts_a_chord():
    mask = np.ones((3, 13, 13), bool)
    mask[:, :, 6] = False
    assert volume_trace._supported_chord((1, 1, 0), (1, 5, 12), mask, np.ones(3)) is None


@pytest.mark.parametrize("spacing", [(1., 1., 1.), (.8, .25, .25)])
@pytest.mark.parametrize("factor", [1., 1e-19])
def test_scale_pruning_preserves_single_ulp_improvements(spacing, factor):
    rng = np.random.default_rng(37)
    image = rng.random((10, 17, 19)).astype(np.float32) * factor
    spacing = np.array(spacing)
    valid = np.ones(image.shape, bool)
    single = np.zeros_like(image)
    args = image, np.s_[:, :, :], 1., spacing, valid
    volume._sato_block(*args, single)
    assert single.any()
    # A previous scale just below the next representable value must lose.
    current = np.nextafter(single, np.float32(0.))
    current[:, 1::2] = single.max()
    expected = np.maximum(single, current)
    volume._sato_block(*args, current)
    np.testing.assert_array_equal(current, expected)
