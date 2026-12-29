import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine.volume import analyze_volume, Settings3D

CFG = Settings3D(min_length=6, width_max=3)


def run(m):
    return analyze_volume(m.astype(float), (1, 1, 1), CFG, binary=m)


@pytest.mark.parametrize("gap", [0, 6])
def test_cross_in_xy_or_in_xyz(gap):
    m = np.zeros((25, 51, 51), bool)
    m[10, 25, 4:47] = 1
    m[10 + gap, 4:47, 25] = 1
    r = run(m)
    assert len(r.fibers) == 2
    assert np.array_equal(r.labels > 0, m)
    assert all(f["PathLength_um"] == pytest.approx(42) for f in r.fibers)
    assert sorted(f["Azimuth_deg"] for f in r.fibers) == pytest.approx([0, 90])
    assert all(np.ptp(f["path"][:, 0]) == 0 for f in r.fibers)


def test_parallel_fibers_with_one_empty_plane_and_nonuniform_signal():
    m = np.zeros((16, 28, 60), bool)
    m[5:8, 10:13, 4:54] = True
    m[9:12, 10:13, 4:54] = True
    im = m.astype(float)
    im[9:] *= 0.35
    r = analyze_volume(im, (1, 1, 1), CFG, binary=m)
    assert len(r.fibers) == 2 and np.array_equal(r.labels > 0, m)
    assert all(np.ptp(f["path"][:, 0]) == 0 for f in r.fibers)
    assert sum(f["IntensityIntegrated"] for f in r.fibers) == pytest.approx(im.sum())


def test_even_thickness_tube_has_centered_trace():
    m = np.zeros((16, 24, 62), bool)
    m[6:10, 8:12, 4:58] = True
    r = run(m)
    assert len(r.fibers) == 1
    path = r.fibers[0]["path"]
    middle = path[(path[:, 2] > 12) & (path[:, 2] < 49)]
    assert np.max(np.abs(middle[:, :2] - [7.5, 9.5])) <= 0.51
    assert r.fibers[0]["Straightness"] > 0.95


def test_T_has_one_intact_trunk_and_one_arm():
    m = np.zeros((19, 49, 55), bool)
    m[8, 24, 4:51] = 1
    m[8, 7:25, 28] = 1
    r = run(m)
    assert len(r.fibers) == 2
    assert sorted(f["PathLength_um"] for f in r.fibers) == pytest.approx([17, 46])
    assert np.array_equal(r.labels > 0, m)


def test_fiber_loop_has_no_duplicate_length():
    from skimage.draw import circle_perimeter

    m = np.zeros((13, 60, 60), bool)
    y, x = circle_perimeter(30, 30, 15)
    m[6, y, x] = True
    r = run(m)
    assert len(r.fibers) == 1
    f = r.fibers[0]
    assert np.array_equal(f["path"][0], f["path"][-1])
    assert len(np.unique(f["path"], axis=0)) == len(f["path"]) - 1
    assert 86 < f["PathLength_um"] < 108


def test_crossing_in_sagittal_plane_preserves_axial_fiber():
    m = np.zeros((35, 41, 45), bool)
    m[5:30, 18, 21] = True
    m[16, 18, 4:40] = True
    r = analyze_volume(m.astype(float), (1.5, 0.5, 0.5), CFG, binary=m)
    assert len(r.fibers) == 2
    assert sorted(f["Inclination_deg"] for f in r.fibers) == pytest.approx([0, 90])
    assert sorted(f["PathLength_um"] for f in r.fibers) == pytest.approx([17.5, 36])


def test_smooth_planar_arc_length_and_chord_are_distinct():
    from skimage.draw import circle_perimeter

    m = np.zeros((12, 91, 91), bool)
    y, x = circle_perimeter(45, 45, 29)
    m[6, y[y <= 45], x[y <= 45]] = True
    r = run(m)
    assert len(r.fibers) == 1
    f = r.fibers[0]
    assert f["PathLength_um"] == pytest.approx(np.pi * 29, rel=0.08)
    assert f["EndToEnd_um"] == pytest.approx(58, abs=2)
    assert 0.60 < f["Straightness"] < 0.72
