import numpy as np
import pytest
from identifyfibers_engine.volume import analyze_volume, Settings3D

CFG = Settings3D(min_length=3)


def test_parent_crop_offsets_disjoint_label_ownership_and_integration():
    m = np.zeros((14, 18, 35), bool)
    m[5:8, 8:11, 2:33] = True
    yy = np.indices(m.shape)[2]
    parents = np.where(yy < 16, 31, 7000).astype(int)
    im = (0.2 + yy / 100) * m
    r = analyze_volume(im, (1.6, 0.5, 0.4), CFG, parents=parents, binary=m)
    assert [f["parent"] for f in r.fibers] == [31, 7000]
    assert np.array_equal(r.labels > 0, m)
    for i, f in enumerate(r.fibers, 1):
        selected = r.labels == i
        assert np.all(parents[selected] == f["parent"])
        assert np.all(parents[tuple(f["path"].T)] == f["parent"])
        assert f["Volume_um3"] == pytest.approx(selected.sum() * 0.32)
        assert f["IntensityIntegrated"] == pytest.approx(im[selected].sum())
        assert np.allclose(f["centroid"], np.argwhere(selected).mean(axis=0))


def test_width_fits_visible_band_and_image_edge_flag():
    m = np.zeros((13, 18, 35), bool)
    m[0:5, 5:10, 0:33] = 1
    r = analyze_volume(m.astype(float), (1, 1, 1), CFG, binary=m)
    assert len(r.fibers) == 1 and r.fibers[0]["TouchesImageEdge"] == 1
    assert 4 <= r.fibers[0]["ApparentWidth_um"] <= 6
    assert r.fibers[0]["Volume_um3"] == m.sum()


def test_unseeded_component_not_counted_and_detected_crossing_is_exclusive():
    m = np.zeros((20, 41, 45), bool)
    m[8, 20, 3:41] = 1
    m[8, 3:38, 20] = 1
    m[15, 39, 39:41] = 1
    r = analyze_volume(m.astype(float), (1, 1, 1), CFG, binary=m)
    assert len(r.fibers) == 2 and np.count_nonzero(r.labels) == m.sum() - 2
    assert sum(f["Volume_um3"] for f in r.fibers) == m.sum() - 2
    assert set(np.unique(r.labels)) == {0, 1, 2}


def test_even_cube_is_not_a_fiber():
    m = np.zeros((20, 20, 20), bool)
    m[6:14, 6:14, 6:14] = 1
    assert not analyze_volume(m.astype(float), (1, 1, 1), CFG, binary=m).fibers


def test_empty_and_clipped_domains():
    im = np.ones((12, 16, 30))
    for kw in ({"parents": np.zeros_like(im, int)}, {"mask": np.zeros_like(im, bool)}):
        r = analyze_volume(im, (1, 1, 1), CFG, binary=np.ones_like(im, bool), **kw)
        assert not r.fibers and not r.labels.any()


def test_bright_flat_block_does_not_trigger_a_diameter_fallback():
    m = np.ones((6, 12, 12), bool)
    assert not analyze_volume(m.astype(float), (1, 1, 1), CFG, binary=m).fibers
