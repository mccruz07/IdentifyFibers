"""3D identity, longitudinal minima, native intensity and mask regressions."""
import numpy as np
import pytest

from identifyfibers_engine.volume import Settings3D, analyze_volume
from identifyfibers_engine.volume_parallel import _converging, _tracks, _touches_other


def test_projected_x_is_not_a_pair():
    idx = np.r_[0:6, 14:20]
    q = np.zeros((12, 2, 2))
    q[:, 1, 1] = np.abs(idx-10)
    assert _converging(idx, q)
    q[:, 1, 0] = 3.
    assert not _converging(idx, q)


def test_flat_plateau_and_single_ridge_do_not_supply_two_peaks():
    a = np.zeros((52, 12, 16), float)
    a[:, 5:8, 4:13] = 1.
    cfg = Settings3D(.1, .8, 1.5, ridge_hysteresis=True)
    assert _tracks(a, a > 0, np.full(3, .1), .1, cfg) is None
    a[:, 6, 8] = 2.
    assert _tracks(a, a > 0, np.full(3, .1), .1, cfg) is None


def test_peripheral_attachment_has_a_veto_in_the_parent_frame():
    groups = np.zeros((12, 14, 15), int)
    core = np.zeros((6, 9, 10), bool)
    p = np.array([[1, 4, x] for x in range(10)])
    groups[4, 6, 10] = 3
    assert _touches_other(p, core, groups, 1, [3, 2, 1])
    groups[4, 6, 10] = 1
    assert not _touches_other(p, core, groups, 1, [3, 2, 1])


@pytest.mark.parametrize('index,axis,dose', [(0,'Z',.05), (4,'XY',.15), (1,'Z',0.), (5,'XY',1.)])
def test_native_pair_and_real_break(index,axis,dose):
    from audits.synthetic import long_pair as study
    scene = study.geometry(index, axis, 1.25)
    pitch = scene['pitch']
    for d, other, raw, refs, mid in study.base.matched(scene):
        if not other or d != dose:
            continue
        out = analyze_volume(raw,pitch,Settings3D(**study.base.CFG))
        paths = [f['path'] for f in out.fibers]
        assert len(paths) == len(refs)
        assert sum(map(len,paths)) == out.centers.sum()
        assert (out.labels[out.centers] > 0).all()
        assert np.allclose(sum(f['IntensityIntegrated'] for f in out.fibers),
                           raw[out.labels>0].sum(dtype=float))
        for p in paths:
            assert np.max(abs(np.diff(p,axis=0))) <= 1
        metric = study.base.score(refs, [p*pitch for p in paths],
                                  [f['PathLength_um'] for f in out.fibers],
                                  mid,study.WIDTH,d==0.,True)
        assert metric['paired'] == len(refs)
        assert not metric['gap_link'] and not metric['stub_link']
        if d:
            assert metric['through_middle']
        return
    pytest.fail("Missing exposure")


def test_opaque_plane_breaks_both_paths():
    from audits.synthetic import long_pair as study
    scene = study.geometry(0, 'XY', 1.25)
    raw = next(a for f, b, a, _, _ in study.base.matched(scene) if b and f == 1.)
    mask = np.ones(raw.shape, bool)
    mid = raw.shape[-1]//2
    mask[..., mid] = False
    raw[..., mid] = np.nan
    out = analyze_volume(raw, scene['pitch'], Settings3D(**study.base.CFG), mask=mask)
    assert not out.labels[~mask].any()
    assert out.fibers
    for f in out.fibers:
        p = f['path'][:, -1]
        assert p.max() < mid or p.min() > mid


@pytest.mark.parametrize('dose',[0., .05])
def test_distant_neighbor_does_not_seed_a_spurious_connection(dose):
    from audits.synthetic import neighbor_holdout as h
    d = h.design(7)
    a, r, mid = next((a,r,m) for f,b,a,r,m in h.base.matched(d) if b and f == dose)
    out = analyze_volume(a,d['pitch'],Settings3D(**h.base.CFG))
    score = h.base.score(r,[p['path']*d['pitch'] for p in out.fibers],
                         [p['PathLength_um'] for p in out.fibers],mid,
                         d['apparent_fwhm'],dose==0.,True)
    assert score['paired'] == len(r)
    assert score['gap_link'] == score['stub_link'] == 0
