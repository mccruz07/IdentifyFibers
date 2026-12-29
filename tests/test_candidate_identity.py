"""Check trace identities independently of the count and assigned pixels."""

from dataclasses import replace

import numpy as np
import pytest
from scipy.ndimage import map_coordinates
from scipy.special import ndtr

from audits.synthetic import challenge
from audits.test_rc5_directional import interrupted
from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.crossing import _sparse_profile, _route
from identifyfibers_engine.volume import Settings3D, analyze_volume

PLANAR = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")


@pytest.mark.parametrize("mode", ["otsu", "directional hysteresis", "ridge hysteresis"])
@pytest.mark.parametrize("polarity", ["bright", "dark"])
def test_contrast_uses_the_image_not_the_skeleton(mode, polarity):
    image = interrupted()
    if polarity == "dark":
        image = 1 - image
    z = analyze_fibers(
        image, settings=replace(PLANAR, threshold_method=mode, polarity=polarity)
    )
    signal = np.abs(image.astype(float) - np.median(image))
    expected = 100 * signal[z.label_image > 0].sum() / signal.sum()
    assert z.assigned_contrast_percent == pytest.approx(expected)
    if mode == "otsu":
        assert z.coverage_percent == 100
        assert z.assigned_contrast_percent < 100
    assert all(f.component_path_count == 1 for f in z.fibers)


def test_constant_input_has_no_defined_fraction():
    result = analyze_fibers(np.ones((80, 80)), settings=PLANAR)
    assert not result.fibers
    assert np.isnan(result.assigned_contrast_percent)


def test_untraced_parent_contributes_contrast():
    a = interrupted()
    parents = np.ones_like(a, np.int32)
    parents[65:] = 2
    a[65:] += 2
    z = analyze_fibers(
        a, labels=parents, settings=PLANAR, segmentation_mask=(parents == 1) & (a > 0)
    )
    expected = (
        100
        * a[parents == 1].sum()
        / (a[parents == 1].sum() + (a[parents == 2] - 2).sum())
    )
    assert z.assigned_contrast_percent == pytest.approx(expected)
    assert len(z.fibers) == 1 and z.fibers[0].parent_object == 1


@pytest.mark.parametrize("design", [5, 6])
def test_off_center_oblique_crossing_has_the_right_terminal_pairs(design):
    image, spacing, references = challenge.generate(design, "shallow_x")
    z = analyze_volume(image, spacing, Settings3D(**challenge.SETTINGS))
    assert [d["ComponentPathCount"] for d in z.fibers] == [2, 2]
    paths = [d["path"] for d in z.fibers]
    sets = [set(map(tuple, p)) for p in paths]
    assert len(sets[0] & sets[1]) <= 1
    assert all((z.labels[tuple(p.T)] > 0).all() for p in paths)
    assert sum(f["IntensityIntegrated"] for f in z.fibers) == pytest.approx(
        image[z.labels > 0].sum(dtype=float)
    )
    score = challenge.score(
        references,
        [p * spacing for p in paths],
        [d["PathLength_um"] for d in z.fibers],
        False,
    )
    assert score["paired"] == 2 and not score["mixed_paths"]


@pytest.mark.parametrize("dim", [2, 3])
@pytest.mark.parametrize("angle", [0, 20])
def test_two_bending_ridges_with_a_valley_keep_their_sides(dim, angle):
    y, x = np.mgrid[-55:56, -55:56]
    a = np.deg2rad(angle)
    u = x * np.cos(a) + y * np.sin(a)
    v = y * np.cos(a) - x * np.sin(a)
    r = np.hypot(3.5 / 2, 0.14 * u)
    image = sum(np.exp(-0.5 * ((v - sign * r) / 1.5) ** 2) for sign in (-1, 1)) * ndtr(
        (40 - np.abs(u)) / 1.5
    )
    if dim == 2:
        result = analyze_fibers(image.astype("f"), settings=PLANAR)
        paths = [f.coordinates for f in result.fibers]
    else:
        volume = np.exp(-0.5 * (np.arange(-6, 7)[:, None, None] / 1.35) ** 2) * image
        result = analyze_volume(
            volume.astype("f"),
            [2.0, 1.0, 1.0],
            Settings3D(1.0, 8.0, 15.0, ridge_hysteresis=True),
        )
        paths = [f["path"] for f in result.fibers]
    assert len(paths) == 2
    sides = []
    for path in paths:
        key = tuple(path[[0, -1], -2:].T)
        assert np.ptp(u[key]) > 60 and np.prod(v[key]) > 0
        sides.append(np.sign(v[key][0]))
    assert sorted(sides) == [-1, 1]


@pytest.mark.parametrize("shape", [(14, 12), (3, 20, 22), (1, 11, 45)])
def test_sparse_sampling_matches_dense_without_integer_wrap(shape):
    rng = np.random.default_rng(12)
    mask = rng.random(shape) > 0.5
    vox = np.argwhere(mask)
    raw = rng.integers(-32768, 32767, len(vox), dtype=np.int16)
    dense = np.zeros(shape)
    dense[mask] = raw.astype(float) - raw.min()
    q = rng.uniform(-1, np.array(shape), size=(1500, 3, len(shape)))
    q[::3] = np.clip(np.rint(q[::3]), 0, np.array(shape) - 1)
    expected = map_coordinates(dense, np.moveaxis(q, -1, 0), order=1)
    np.testing.assert_allclose(
        _sparse_profile(shape, vox, raw, q), expected, atol=1e-10
    )


def test_no_wrap_at_row_edge_or_trivial_trace():
    cloud = np.array([[0, 15], [1, 0], [1, 1]])
    for ends in ([0, 1], [1, 1]):
        assert _route(cloud, np.ones(3), ends, (2, 16), np.ones(2)) is None


def test_cellprofiler_preserves_explicit_methods():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless

    set_headless()
    from identifyfibers import IdentifyFibers

    m = IdentifyFibers()
    assert m.threshold_method.value == "Ridge hysteresis"
    assert m.vol_seg.value == "Sato + ridge hysteresis"
    m.threshold_method.value = "Otsu"
    m.vol_seg.value = "Sato + Otsu"
    old = [v.value_text for v in m.settings()]
    migrated = old[:47] + ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    for n, rev in ((36, 16), (40, 17), (47, 18)):
        assert m.upgrade_settings(old[:n], rev, "IdentifyFibers") == (migrated, 19)
    assert m.upgrade_settings(old, 19, "IdentifyFibers") == (old, 19)
    assert (m.output_objects.value, "Fiber_ComponentPathCount") in {
        r[:2] for r in m.get_measurement_columns(None)
    }
    assert "Fiber_RidgePairWarning" in {r[1] for r in m.get_measurement_columns(None)}
    m.workflow.value = m.VOLUME
    fields = {r[1] for r in m.get_measurement_columns(None)}
    assert {"Fiber3D_ComponentPathCount", "Fiber3D_HalfHeightLength_um"} <= fields


@pytest.mark.parametrize(
    "condition", ["uncut", "image", "valid", "parents", "excluded_corner"]
)
@pytest.mark.parametrize("dim", [2, 3])
def test_cut_field_compares_to_the_analysis_domain(condition, dim):
    # A rectangular mask is an external segmentation, not an acquisition limit.
    shape = (48, 64) if dim == 2 else (11, 48, 64)
    seg = np.zeros(shape, bool)
    at = (24,) if dim == 2 else (5, 24)
    start = 0 if condition == "image" else 8
    seg[at + (slice(start, 55),)] = True
    image = seg.astype("f")
    valid = np.ones(shape, bool)
    parent = np.ones(shape, int)
    if condition == "valid":
        valid[..., :12] = False
    if condition == "parents":
        parent[..., :12] = 0
    if condition == "excluded_corner":
        valid[at[:-1] + (23, 7)] = False
    parents = parent if condition == "parents" else None
    if dim == 2:
        z = analyze_fibers(
            image, labels=parents, mask=valid, settings=PLANAR, segmentation_mask=seg
        )
        assert len(z.fibers) == 1
        value = z.fibers[0].touches_analysis_edge
    else:
        r = analyze_volume(
            image, [2.0, 1.0, 1.0], mask=valid, parents=parents, binary=seg
        )
        assert len(r.fibers) == 1
        value = r.fibers[0]["TouchesAnalysisEdge"]
        assert r.fibers[0]["TouchesImageEdge"] == int(condition == "image")
    assert value == int(condition in {"image", "valid", "parents"})


@pytest.mark.parametrize("contrast,warning", [(1., False), (0.2, False), (0.1, True)])
def test_secondary_ridge_alert_preserves_measurements(contrast, warning):
    """The warning describes available support. It never adds a second path."""
    y, x = np.indices((104, 128))
    rng = np.random.default_rng(42)
    a = (5. + (np.exp(-.5*((y-50)/1.2)**2)
         + contrast*np.exp(-.5*((y-55)/1.2)**2))*100.*(abs(x-64)<45))
    a = rng.poisson(a).astype(np.float32)
    z = analyze_fibers(a, settings=PLANAR)
    assert len(z.fibers) == (1 if warning else 2)
    assert bool(sum(f.ridge_pair_warning for f in z.fibers)) == warning
    assert all(not f.ridge_pair_warning for f in analyze_fibers(
        a,settings=replace(PLANAR,threshold_method="otsu")).fibers)
    assert sum(f.intensity_integrated for f in z.fibers) == pytest.approx(
        a[z.label_image>0].sum(dtype=float))
