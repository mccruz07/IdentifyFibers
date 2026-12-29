"""Continuity is an optional 3D acquisition model. Test geometry and photometry separately."""
from dataclasses import replace

import numpy as np
import pytest

from identifyfibers_engine import volume as v
from identifyfibers_engine import volume_parallel as vp
from identifyfibers_engine.volume_geometry import _curve_metrics
from identifyfibers_engine.volume_ridges import turn_span

CFG = v.Settings3D(ridge_hysteresis=True, continuity=True)
SP = np.array([.8, .25, .25])


def test_opt_in_is_grayscale_only():
    a = np.zeros((3, 9, 11), np.float32)
    assert not v.Settings3D().continuity
    for cfg, mask in [(CFG, a > 0), (replace(CFG, ridge_hysteresis=False), None)]:
        with pytest.raises(ValueError, match="Continuity"):
            v.analyze_volume(a, SP, cfg, binary=mask)
    result = v.analyze_volume(a, SP, CFG)
    assert not result.fibers and not result.centers.any()
    np.testing.assert_array_equal(result.enhanced, a)


def test_tangent_measurement_respects_coarsest_pitch():
    assert turn_span(CFG, SP) == 1.
    assert turn_span(CFG, SP * 2) == 1.6
    assert turn_span(replace(CFG, width_min=1., width_max=4.), SP * 2) == 2.


def pair():
    _, y, x = np.indices((28, 9, 15), dtype=float)
    return np.exp(-.5*(y-4)**2) * (np.exp(-.5*(x-4)**2) + .6*np.exp(-.5*(x-10)**2))


@pytest.mark.parametrize("factor", [1., 2.**-8, 2.**8])
def test_double_peak_support_in_opposite_planes(factor):
    image = pair()*factor
    valid = np.ones(image.shape, bool)
    pitch = SP[[2, 0, 1]]
    assert vp._confirm_pair(image, valid, image > 0, pitch, pitch[0], CFG)
    # Without support at the midpoint the two sides cannot be compared.
    valid[:,:,7] = False
    assert not vp._confirm_pair(image, valid, image > 0, pitch, pitch[0], CFG)
    # Two peaks on every other plane alone are insufficient.
    image[1::2] = 0.
    assert not vp._confirm_pair(image, None, image > 0, pitch, pitch[0], CFG)


def test_single_profile_and_flat_band_are_not_two_strands():
    _, y, x = np.indices((28, 9, 15), dtype=float)
    for a in [np.exp(-((y-4)**2+(x-7)**2)/8),np.ones_like(x)]:
        assert not vp._confirm_pair(a, None, a > 0, SP[[2,0,1]], .25, CFG)


@pytest.mark.parametrize("closed", [False, True])
def test_raw_bound_does_not_discard_equal_length_paths(closed):
    rng = np.random.default_rng(4311)
    for n in [3, 4, 7, 16, 39, 82]:
        walk = np.cumsum(rng.integers(-1, 2, (n, 3)), axis=0)
        if closed:
            walk = np.vstack([walk, walk[-2::-1]])
        ref, length, raw = _curve_metrics(walk, SP)
        assert length <= raw + 1.e-10
        a, b, c = _curve_metrics(walk, SP, minimum=length)
        np.testing.assert_array_equal(a, ref)
        assert (b, c) == (length, raw)
        assert _curve_metrics(walk, SP, minimum=raw+1.)[0] is None


@pytest.mark.parametrize("masked", [False, True])
def test_response_reused_only_for_the_whole_field(masked,monkeypatch):
    a = pair().transpose(1,2,0).astype(np.float32)
    valid = np.ones_like(a, bool)
    if masked:
        valid[:, :3, :] = False
        a[~valid] = np.inf
    captures = []
    tubeness = v.tubeness
    def capture(*args):
        result = tubeness(*args)
        captures.append(result)
        return result
    monkeypatch.setattr(v, "tubeness", capture)
    result = v.analyze_volume(a, SP, CFG, mask=valid)
    assert result.enhanced is captures[0]
    assert np.isfinite(result.enhanced).all() and not result.enhanced[~valid].any()
    assert not result.labels[~valid].any()
    for i, f in enumerate(result.fibers, 1):
        total = a[result.labels == i].sum(dtype=float)
        assert total == pytest.approx(f["IntensityIntegrated"])


def woven_path():
    """Cross a serpentine line with itself. Rotate to avoid voxel shortcuts."""
    n, step = 4, 4
    width, height = n * step, (n - 1) * step
    turns = [(0, 0)]
    for i in range(n):
        turns.extend([(width if i % 2 else 0, i * step),
                      (0 if i % 2 else width, i * step)])
    turns.append((0, height + step))
    for i in range(n):
        x = step // 2 + step * i
        turns.extend([(x, -step if i % 2 else height + step),
                      (x, height + step if i % 2 else -step)])
    points = []
    for a, b in zip(turns, turns[1:]):
        delta = np.subtract(b, a)
        points.extend(np.arange(max(abs(delta)))[:, None] * np.sign(delta) + a)
    x, y = np.asarray(points + turns[-1:]).T
    xy = np.column_stack((x + y, x - y))
    xy -= xy.min(axis=0)
    a = np.zeros((1, *(xy.max(axis=0) + 1)), np.float32)
    a[0, xy[:, 0], xy[:, 1]] = 1.
    return np.pad(a, 2)


@pytest.mark.parametrize("z_pitch", [.25, 3.])
def test_length_cutoff_preserves_self_crossing_path(z_pitch):
    image = woven_path()
    cfg = v.Settings3D(ridge_hysteresis=True, width_min=.25, width_max=.25, min_length=220.)
    a, b = [v.analyze_volume(image,[z_pitch, 1., 1.], replace(cfg, min_length=t))
            for t in (220., 230.)]
    assert len(a.fibers) == len(b.fibers) == 1
    f = a.fibers[0]
    assert f["PathLength_um"] > 230.
    assert len(np.unique(f["path"], axis=0)) < len(f["path"])
    np.testing.assert_array_equal(a.labels, b.labels)
    np.testing.assert_array_equal(f["path"], b.fibers[0]["path"])
