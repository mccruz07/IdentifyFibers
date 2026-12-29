"""Real detector, synthetic geometry. No image-specific tuning in the tests."""
from dataclasses import replace

import numpy as np
import pytest

from identifyfibers_engine import analyze_fibers, FiberSettings
from identifyfibers_engine import tracks12 as tr


CFG = FiberSettings(threshold_method="oriented tracks", tracing_method="fire2d")


def rods(angle=90., offset=0., amplitude=1.):
    y, x = np.mgrid[-64:65, -64:65]
    a = np.deg2rad(angle)
    z = x*np.sin(a) - y*np.cos(a) - offset
    signal = np.exp(-.5*y*y) + amplitude*np.exp(-.5*z*z)
    return (signal*np.clip(55-np.hypot(x, y), 0, 1)).astype(np.float32)


def invariant(r):
    assert np.array_equal(np.unique(r.label_image), np.arange(1+len(r.fibers)))
    assert not np.any((r.label_image > 0) & ~r.binary_mask)
    for j, f in enumerate(r.fibers, 1):
        assert f.number == j
        assert r.binary_mask[tuple(f.coordinates.T)].all()
        assert np.max(abs(np.diff(f.coordinates, axis=0))) == 1
        assert f.centerline_length >= CFG.minimum_length


@pytest.mark.parametrize("angle,amp", [(20,1.),(30,1.),(45,1.),(90,1.),(90,.2),(45,.4)])
def test_orientation_at_crossing(angle, amp):
    im = rods(angle, amplitude=amp)
    orig = im.copy()
    r = analyze_fibers(im, settings=CFG)
    invariant(r)
    assert np.array_equal(im, orig)
    assert len(r.fibers) == 2
    for f in r.fibers:
        a, b = f.coordinates[[0, -1]] - 64
        assert np.linalg.norm(a-b) >= 100
        assert a @ b < 0
    assert any(np.ptp(f.coordinates[:, 0]) <= 2 for f in r.fibers)
    if angle == 90:
        assert all((f.coordinates == [64, 64]).all(1).any() for f in r.fibers)
        assert r.label_image[64, 64] in (1, 2)


@pytest.mark.parametrize("distance", [4, 5, 6, 8, 12])
def test_parallel_and_ownership(distance):
    r = analyze_fibers(rods(0, distance), settings=CFG)
    invariant(r)
    assert len(r.fibers) == 2
    assert sorted(np.median(f.coordinates[:, 0]) for f in r.fibers) == [64-distance, 64]
    assert r.label_image[64, 64] != r.label_image[64-distance, 64]


@pytest.mark.parametrize("gap", [1,2,3,4,5,6,7,8,9,10,11,12,13,14])
def test_blanks_are_not_filled(gap):
    x = rods(amplitude=0)
    x[:, 64:64+gap] = 0
    r = analyze_fibers(x, settings=CFG)
    assert len(r.fibers) == 2
    assert not r.label_image[:, 64:64+gap].any()
    invariant(r)


@pytest.mark.parametrize("issue", ["roi","nan","parents"])
def test_roi_holes_and_touching_parents(issue):
    im = rods(amplitude=0)
    ok = np.ones_like(im, dtype=bool)
    parent = None
    if issue == "roi":
        ok[:, 64] = False
        im[:, 64] = 1e6
    elif issue == "nan":
        im[:, 64] = np.nan
    else:
        parent = np.ones_like(im, dtype=int)
        parent[:, 64:] = 42
    r = analyze_fibers(im, parent, ok, CFG)
    assert len(r.fibers) == 2
    invariant(r)
    if parent is None:
        assert not r.label_image[:, 64].any()
    else:
        assert {f.parent_object for f in r.fibers} == {1,42}
        for f in r.fibers:
            assert (parent[tuple(f.coordinates.T)] == f.parent_object).all()


def test_empty_and_area_and_scale():
    for shape in [(1,1), (1,31), (6,8), (100, 100)]:
        r = analyze_fibers(np.ones(shape), settings=CFG)
        assert not r.fibers and not r.label_image.any()
    im = rods(amplitude=0)
    assert not analyze_fibers(im, settings=replace(CFG, minimum_area=im.size)).fibers
    x = analyze_fibers(im, settings=CFG)
    y = analyze_fibers(im, settings=replace(CFG, pixel_size=.2, minimum_length=3.))
    assert len(x.fibers) == len(y.fibers) == 1
    assert np.array_equal(x.label_image, y.label_image)
    assert y.fibers[0].centerline_length == pytest.approx(x.fibers[0].centerline_length*.2)
    with pytest.raises(ValueError, match="128"):
        analyze_fibers(im, settings=replace(CFG, minimum_length=2000))
    with pytest.raises(ValueError, match="grayscale"):
        analyze_fibers(im, settings=CFG, segmentation_mask=im>0)


def test_global_matching_and_abstention():
    # A greedy choice (0,1) would block a better pair of connections.
    match, skipped = tr._pair_graph(4, [(0,1,.9), (0,2,.8), (1,3,.8)])
    assert match.tolist() == [2,3,0,1] and skipped == 0
    tie = [(0,1,1.),(1,2,1.),(2,3,1.),(3,0,1.),(4,5,1.)]
    for edges in (tie, tie[::-1]):
        assert tr._pair_graph(6,edges)[0].tolist() == [-1,-1,-1,-1,5,4]
    match, count = tr._pair_graph(18,[(i,i+1,1.) for i in range(17)])
    assert count == 1 and (match == -1).all()


def test_directional_tile_halos():
    x = rods(45)
    mask = np.ones(x.shape, bool)
    mask[7:28, 21:42] = False
    im = np.where(mask, x, 0.)
    a, ma, *_ = tr._detect(im, mask, CFG)
    b, mb, *_ = tr._detect(im, mask, CFG, tile=37)
    np.testing.assert_allclose(a, b, atol=2e-5)
    assert not ma[~mask].any() and not mb[~mask].any()


def test_controls_in_real_adapter():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from identifyfibers import IdentifyFibers
    m = IdentifyFibers()
    m.set_module_num(1)
    assert m.threshold_method.value == "Ridge hysteresis"
    m.threshold_method.value = "Oriented tracks"
    m.show_advanced.value = True
    m.bridge_gaps.value = True
    m.refine_junctions.value = True
    assert not m._planar_options()
    visible = [s.key() for s in m.visible_settings()]
    for k in (m.num_scales,m.closing_radius,m.bridge_gaps,m.refine_junctions,m.protect_valleys):
        assert k.key() not in visible
    assert m.audit_stability.key() in visible
    assert m.threshold_correction.key() in visible
    cols = [k[1] for k in m.get_measurement_columns(None)]
    assert "Fiber_SharedCenterPixels" in cols
    assert "FiberEvidence_CrowdedGroups" in cols
    m.workflow.value = m.VOLUME
    assert "Fiber_SharedCenterPixels" not in [k[1] for k in m.get_measurement_columns(None)]


def test_comparison_on_annotated_field(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root/'tools'))
    import compare_traces as compare
    x = root/'examples/IRM/input/IRM_000_inverted.tif'
    out = tmp_path/'case'
    args = ["compare_traces.py", str(x), str(out), "--width","1","8","--length","15","--tracks"]
    monkeypatch.setattr(sys, "argv", args)
    compare.main()
    assert (out/'Inspect.html').is_file()
    table = (out/'Regions.csv').read_text()
    assert "Oriented tracks," in table and "Coherence hysteresis," in table
    monkeypatch.setattr(sys, "argv", args+["--contact"])
    with pytest.raises(SystemExit):
        compare.main()
