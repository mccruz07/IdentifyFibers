"""Geometry regressions: test fiber identity and extent, not just foreground."""
import numpy as np
import pytest
from identifyfibers_engine.fire2d import trace_network


def accepted(mask):
    paths, _, _ = trace_network(mask)
    result = [p for p in paths if np.linalg.norm(np.diff(p, axis=0), axis=1).sum() >= 15]
    for p in result:
        assert mask[p[:, 0], p[:, 1]].all()
        assert np.all(np.max(np.abs(np.diff(p, axis=0)), axis=1) == 1)
    return result


@pytest.mark.parametrize('width', [1, 2, 3, 5, 9, 17])
@pytest.mark.parametrize('degrees', [0, 15, 30, 45, 60, 75, 90])
def test_one_strip_is_one_fiber_at_different_widths_and_angles(width, degrees):
    y, x = np.indices((111, 111)); y = y - 55; x = x - 55
    theta = np.deg2rad(degrees)
    normal = y * np.cos(theta) - x * np.sin(theta)
    axial = x * np.cos(theta) + y * np.sin(theta)
    mask = (abs(normal) <= width / 2) & (abs(axial) <= 45)
    paths = accepted(mask)
    assert len(paths) == 1
    p = paths[0]
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    assert 70 < length < 110
    projection = (p[:, 1]-55)*np.cos(theta) + (p[:, 0]-55)*np.sin(theta)
    assert np.ptp(projection) >= 75


@pytest.mark.parametrize('kind', ['arc', 's_curve', 'taper', 'loop'])
def test_curved_and_tapered_fibers_are_not_recounted(kind):
    y, x = np.indices((161, 161))
    if kind == 'arc':
        mask = (abs(np.hypot(y-80, x-80)-52) < 3) & (x > 40)
    elif kind == 'loop':
        mask = abs(np.hypot(y-80, x-80)-52) < 3
    elif kind == 's_curve':
        mask = (abs(y-(80+23*np.sin((x-80)/28))) < 3) & (x > 10) & (x < 150)
    else:
        mask = (abs(y-80) < 2+7*np.sin(np.pi*np.clip((x-10)/140, 0, 1))) & (x > 10) & (x < 150)
    paths = accepted(mask)
    assert len(paths) == 1
    p = paths[0]
    if kind in ('arc', 'loop'):
        assert np.ptp(p[:, 0]) >= 100
        assert np.ptp(p[:, 1]) >= (100 if kind == 'loop' else 90)
    else:
        assert np.ptp(p[:, 1]) >= 130
    # A closed loop is traced once, not once in each direction and concatenated.
    if kind == 'loop':
        assert 320 < np.linalg.norm(np.diff(p, axis=0), axis=1).sum() < 380


@pytest.mark.parametrize('slope', [None, .65])
def test_crossing_reconstructs_the_two_correct_continuations(slope):
    y, x = np.indices((161, 161))
    horizontal = (abs(y-80) < 3) & (x > 10) & (x < 150)
    other = ((abs(x-80) < 3) & (y > 10) & (y < 150) if slope is None else
             (abs(y-(slope*x+28)) < 3) & (x > 10) & (x < 150))
    paths = accepted(horizontal | other)
    assert len(paths) == 2
    horizontal_paths = [p for p in paths if np.ptp(p[:, 0]) < 6 and np.ptp(p[:, 1]) > 130]
    assert len(horizontal_paths) == 1
    crossing = next(p for p in paths if p is not horizontal_paths[0])
    assert np.ptp(crossing[:, 0]) > (130 if slope is None else 80)
    if slope is not None:
        assert np.mean(abs(crossing[:, 0]-(slope*crossing[:, 1]+28)) < 3) > .95


def test_close_parallel_fibers_and_real_gaps_stay_separate():
    y, x = np.indices((161, 161))
    parallel = ((abs(y-70) < 3) | (abs(y-78) < 3)) & (x > 10) & (x < 150)
    paths = accepted(parallel)
    assert len(paths) == 2
    assert all(np.ptp(p[:, 0]) < 3 and np.ptp(p[:, 1]) > 130 for p in paths)
    gap = (abs(y-80) < 3) & (x > 10) & (x < 150) & ((x < 78) | (x > 82))
    paths = accepted(gap)
    assert len(paths) == 2
    assert all(not (p[:, 1].min() < 78 and p[:, 1].max() > 82) for p in paths)


def test_branch_has_one_trunk_and_one_side_branch():
    y, x = np.indices((161, 161))
    m = ((abs(y-80) < 3) & (x > 10) & (x < 150)) | ((abs(x-80) < 3) & (y > 10) & (y < 80))
    paths = accepted(m)
    assert len(paths) == 2
    assert any(np.ptp(p[:, 1]) > 130 and np.ptp(p[:, 0]) < 6 for p in paths)
    assert any(np.ptp(p[:, 0]) > 60 and np.ptp(p[:, 1]) < 6 for p in paths)


def test_fire_tracing_does_not_call_skeletonization(monkeypatch):
    from identifyfibers_engine import core
    def forbidden(*args, **kwargs):
        raise AssertionError('The FIRE-inspired path must not skeletonize the mask')
    monkeypatch.setattr(core.morphology, 'skeletonize', forbidden)
    mask = np.zeros((64, 64), bool); mask[29:35, 5:59] = True
    # Coverage diagnostics now skeletonize AFTER tracing. The tracing engine
    # itself must still be independent of skeletonization.
    from identifyfibers_engine.fire2d import trace_network
    paths, _, _ = trace_network(mask, 35, 5)
    assert len(paths) == 1
