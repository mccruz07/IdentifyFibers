"""RC8 numerical and geometric controls for sparse and crowded stacks."""
import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume_geometry as vg
from identifyfibers_engine import volume_trace as vt
from identifyfibers_engine import volume


@pytest.mark.parametrize('mode', ['constant', 'reflect'])
@pytest.mark.parametrize('sigma', [(0.3, .5, 1.4), (2., 5.2, .5), (.01, 40., 0.)])
def test_sparse_intervals_cover_kernel_halos_and_true_faces(mode, sigma, monkeypatch):
    monkeypatch.setattr(vg, '_STRIP_SAMPLES', 12345)
    a = np.zeros((8, 341, 23), np.float32)
    a[1, [0, 123, 127, 128, 250, 256, 339, 340], 5] = np.arange(1, 9)
    a[-1, 264, 9] = 1e-22
    a[0, 46, 0] = -0.
    a[4, 112, -1] = np.nextafter(np.float32(0), np.float32(1))
    a = a[::-1, ::-1, :]
    ref = ndi.gaussian_filter(a, sigma, mode=mode)
    for out in (None, a):
        got = vg.gaussian_volume(a, sigma, mode, output=out)
        np.testing.assert_array_equal(got.view(np.uint32), ref.view(np.uint32))


@pytest.mark.parametrize('length', [3, 4, 5, 6, 10, 31, 105])
def test_smoothed_length_preserves_odd_reflection(length):
    rng = np.random.default_rng(2609)
    points = rng.integers(-1, 2, (length, 3)).cumsum(axis=0)
    spacing = np.array([1., .17, .35])
    xyz = points*spacing
    steps = np.linalg.norm(np.diff(xyz, axis=0), axis=1)
    arc = np.r_[0., steps.cumsum()]
    grid = np.linspace(0, arc[-1], len(points))
    samples = np.column_stack([np.interp(grid, arc, v) for v in xyz.T])
    sigma = min(steps.max()/grid[1], (length-1)/4)
    pad = int(np.ceil(4*sigma))+1
    extended = np.pad(samples, ((pad,pad),(0,0)), mode='reflect', reflect_type='odd')
    ref = ndi.gaussian_filter1d(extended, sigma, axis=0)[pad:-pad]
    ref[[0, -1]] = xyz[[0, -1]]
    actual, measured, voxel = vg._curve_metrics(points, spacing)
    np.testing.assert_array_equal(ref.view(np.uint64), actual.view(np.uint64))
    assert measured == np.linalg.norm(np.diff(ref, axis=0), axis=1).sum()
    assert voxel == arc[-1]


@pytest.mark.parametrize('shape', [(1, 1, 9), (2, 2, 19), (4, 5, 12)])
def test_lazy_distance_matches_padded_reference_at_crop_faces(shape):
    mask = np.ones(shape, bool)
    pitch = np.array([1., .3, .4])
    ref = ndi.distance_transform_edt(np.pad(mask, 1), sampling=pitch)[1:-1, 1:-1, 1:-1]
    np.testing.assert_array_equal(vg.component_distance(mask,pitch), ref)
    eager = vt.traces(mask, ref, pitch, 35, 2.)
    lazy = vt.traces(mask, None, pitch, 35, 2.)
    assert eager[1] == lazy[1] and len(eager[0]) == len(lazy[0])
    for a,b in zip(eager[0],lazy[0]):
        np.testing.assert_array_equal(a,b)


@pytest.mark.parametrize('scale', [1., 1e-20])
def test_positive_diagonal_rejection_matches_full_lapack(scale):
    rng = np.random.default_rng(581)
    field = rng.normal(size=(7, 21, 28)).astype(np.float32) * scale
    pitch = np.array([1., .75, .3])
    h = np.empty(field.shape+(3,3),np.float32)
    for i in range(3):
        h[...,i,i] = ndi.correlate1d(field, [1,-2,1], i) * (1/pitch[i])**2
        for j in range(i):
            first = ndi.correlate1d(field, [-.5,0,.5], i)
            h[...,i,j] = h[...,j,i] = ndi.correlate1d(first, [-.5,0,.5], j)/(pitch[i]*pitch[j])
    eig = np.linalg.eigvalsh(h)
    ref = np.sqrt(np.maximum(-eig[...,0],0) * np.maximum(-eig[...,1],0))
    got = np.zeros_like(field)
    volume._sato_block(field,np.s_[:],1.,pitch,np.ones(field.shape,bool),got)
    np.testing.assert_array_equal(got.view(np.uint32),ref.view(np.uint32))
