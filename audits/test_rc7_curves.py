"""A fading bend, parallel controls and interruptions at calibrated Z spacing."""
import numpy as np
import pytest
from identifyfibers_engine.volume import analyze_volume, Settings3D
from identifyfibers_engine.volume_ridges import supported_path
from audits.synthetic import stress

CFG = Settings3D(1., 8., 15., ridge_hysteresis=True)


def measure(a, pitch, **kw):
    out = analyze_volume(a, pitch, CFG, **kw)
    assert np.all(out.labels[out.centers] > 0)
    assert all((out.labels[tuple(f["path"].T)] > 0).all() for f in out.fibers)
    assert np.isclose(sum(f["Volume_um3"] for f in out.fibers),
                      np.count_nonzero(out.labels) * np.prod(pitch))
    assert np.isclose(sum(f["IntensityIntegrated"] for f in out.fibers),
                      a[out.labels > 0].sum(dtype=float))
    return out


@pytest.mark.parametrize("design", range(4))
@pytest.mark.parametrize("case", ["curve_15", "curve_30", "curve_45", "faint_neighbor",
                                  "parallel", "no_neighbor", "gap", "gap_stub"])
def test_signal_and_alternatives(case, design):
    a, pitch, refs, ghost = stress.generate(3, design, case)
    result = measure(a, pitch)
    paths = [f["path"]*pitch for f in result.fibers]
    score = stress.evaluate(refs, paths, ghost, case.startswith("gap"))
    assert score["paired"] == len(refs) == len(paths)
    assert not (score["mixed_paths"] or score["ghost"] or score["gap_link"] or score["stub_link"])


def test_parent_edges_and_masked_planes():
    a, pitch, _, _ = stress.generate(3, 0, "curve_15")
    x = np.indices(a.shape)[2]
    parents = np.where(x < 42, 1007, 3002)
    parts = measure(a, pitch, parents=parents)
    assert {f['parent'] for f in parts.fibers} == {1007, 3002}
    for f in parts.fibers:
        assert np.all(parents[tuple(f['path'].T)] == f['parent'])
    mask = x != 42
    a[~mask] = np.nan
    parts = measure(a, pitch, mask=mask)
    assert not parts.labels[~mask].any()
    assert len(parts.fibers) >= 2
    for f in parts.fibers:
        coords = f["path"][:, 2]
        assert (coords < 42).all() or (coords > 42).all()


def test_raw_scale_and_equivalent_voxel_units():
    a, pitch, _, _ = stress.generate(3, 0, "curve_15")
    ref = measure(a, pitch)
    scaled = analyze_volume(8*a, pitch/2, Settings3D(.5, 4., 7.5, ridge_hysteresis=True))
    np.testing.assert_array_equal(ref.labels, scaled.labels)
    np.testing.assert_array_equal(ref.centers, scaled.centers)
    assert np.isclose(2*scaled.fibers[0]['PathLength_um'], ref.fibers[0]['PathLength_um'])
    assert np.isclose(8*scaled.fibers[0]['Volume_um3'], ref.fibers[0]['Volume_um3'])


def test_valley_and_crossbar_must_not_become_one_isolated_tube():
    m = np.zeros((5, 11, 71), bool)
    m[2, 3, 2:69] = True
    m[2, 7, 2:69] = True
    signal = np.ones(m.shape)
    assert supported_path(signal, signal > 0, m, np.ones(3), CFG) is None
    m[2, 3:8, 35] = True
    assert supported_path(signal, m, m, np.ones(3), CFG, distance=m.astype(float)) is None


def test_independent_sparse_noise():
    a = np.random.default_rng(1402).poisson(.1, (15, 61, 81))
    assert not measure(a, np.array([2., 1., 1.])).fibers
