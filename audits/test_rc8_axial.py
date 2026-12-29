"""3D contact requires actual projection overlap, not intersecting secants."""
import numpy as np
import pytest
from identifyfibers_engine.depth_contact import crossed_cores
from identifyfibers_engine.volume import analyze_volume, Settings3D
from audits.synthetic import challenge as c


def test_curved_secants_intersect_without_a_projected_contact():
    a = np.zeros((5, 40, 120))
    a[1, 16, 24:89] = 1
    x = np.arange(8, 105)
    y = np.rint(np.interp(x, [8, 90, 104], [10, 12, 22])).astype(int)
    a[3, y, x] = 1
    a[1, 13:16, 52] = .3
    a[2, 12, 52] = .3
    cfg = Settings3D(1, 8, 15, ridge_hysteresis=True)
    assert crossed_cores(a > 0, a, .1, np.array([2., 1., 1.]), cfg) is None


def test_sampling_envelope_uses_physical_cells():
    from identifyfibers_engine.depth_contact import _within_envelope
    h = np.array([2., .75, 1.])
    shaft = np.array([[2, 4, x] for x in range(12)])
    near = np.array([[3, 4, 4], [2, 7, 7]])
    assert _within_envelope(shaft, near, h, 3.)
    assert not _within_envelope(shaft, np.vstack([near, [4, 4, 5]]), h, 3.)


@pytest.mark.parametrize("i", [0, 2, 5, 7])
def test_different_depth_trajectories_keep_two_owners(i):
    a, pitch, refs = c.generate(i, "separate_depth")
    result = analyze_volume(a, pitch, Settings3D(**c.SETTINGS))
    paths = [f['path'] * pitch for f in result.fibers]
    lengths = [f['PathLength_um'] for f in result.fibers]
    assert c.score(refs, paths, lengths, False)['paired'] == len(paths) == 2
    assert np.all(result.labels[result.centers])
    assigned = result.labels > 0
    assert np.isclose(sum(f['IntensityIntegrated'] for f in result.fibers),
                      a[assigned].sum(dtype=float))
    assert np.isclose(sum(f['Volume_um3'] for f in result.fibers),
                      assigned.sum()*pitch.prod())


@pytest.mark.parametrize('i, fraction', [(0, 15), (1, 5), (4, 5)])
def test_lateral_fiber_and_interrupted_control(i, fraction):
    from audits.synthetic import lateral_dev
    for dose in (fraction, 0):
        a, pitch, refs = lateral_dev.generate(i, .75, dose)
        result = analyze_volume(a, pitch, Settings3D(**c.SETTINGS))
        paths = [f['path']*pitch for f in result.fibers]
        m = c.score(refs, paths, [f['PathLength_um'] for f in result.fibers], not dose)
        assert m["paired"] == len(refs) == len(paths)
        assert m["mixed_paths"] == m["gap_link"] == m["neighbor_link"] == 0
        assert np.all(result.labels[result.centers])
        assert np.isclose(sum(f['Volume_um3'] for f in result.fibers),
                          np.count_nonzero(result.labels)*pitch.prod())
        assert np.isclose(sum(f['IntensityIntegrated'] for f in result.fibers),
                          a[result.labels>0].sum(dtype=float))
