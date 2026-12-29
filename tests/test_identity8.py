"""Exact geometry checks for sparse tangent support and shared corridors."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import geometry as g
from identifyfibers_engine import path_identity as identity


def _lookup(mask):
    lookup = np.zeros(mask.shape, np.int32)
    lookup[mask] = np.arange(1, mask.sum()+1)
    return lookup


@pytest.mark.parametrize('density', [.012, .25, .9])
def test_nearest_lattice_sites_preserve_edt_ties(density):
    rng = np.random.default_rng(734)
    lookup = _lookup(rng.random((207, 327)) < density)
    rows, cols = np.nonzero(rng.random(lookup.shape) < .025)
    got = g._nearest_sites(lookup, rows, cols)
    nearest = ndi.distance_transform_edt(lookup == 0, return_indices=True,
                                         return_distances=False)
    np.testing.assert_array_equal(got, lookup[tuple(nearest)][rows, cols])


def test_remote_equidistant_sites_prefer_leftmost_then_uppermost():
    rows, cols = np.array([37]), np.array([51])
    lookup = np.zeros((81, 109), np.int32)
    lookup[17,51], lookup[37,71], lookup[57,51], lookup[37,31] = 1, 2, 3, 4
    assert g._nearest_sites(lookup, rows, cols)[0] == 4
    lookup[37,31] = 0
    assert g._nearest_sites(lookup, rows, cols)[0] == 1


@pytest.mark.parametrize('shape', [(1, 301), (83, 7), (115, 130), (291, 389)])
def test_sparse_directions_equal_full_tensor_at_every_requested_pixel(shape):
    rng = np.random.default_rng(42)
    fibers = [SimpleNamespace(coordinates=rng.integers((0, 0),shape,(91, 2)))
              for _ in range(14)]
    target = rng.random(shape) < .07
    ref = g.centerline_direction_tensor(fibers, shape)
    out = g.centerline_direction_tensor(fibers, shape, target=target)
    for x,y in zip(ref,out):
        assert x[target].tobytes() == y[target].tobytes()


@pytest.mark.parametrize('offset', [0, 2])
@pytest.mark.parametrize('length', [7, 8, 9, 12, 16, 18])
def test_shared_arc_accepts_exact_minimum_and_handles_skipped_pixels(offset,length):
    # Five samples need not be adjacent lattice steps. The distance rule is
    # applied to arclength, independent of the sample count.
    x = np.arange(0, length+1)
    p = np.column_stack((np.full_like(x, 6),x))
    if length > 7:
        p = p[::2] if not length % 2 else p
    q = p+[offset,0]
    mask = np.ones((18,21),bool)
    radii = np.full(mask.shape, 3. if offset else 1.)
    runs = list(identity._shared_runs(p,q,radii,mask,np.ones(mask.shape)))
    assert bool(runs) == (length >= (18 if offset else 8))
