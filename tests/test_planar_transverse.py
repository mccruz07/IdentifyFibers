"""Tests for 2D transverse support, independent of external annotations."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.special import ndtr

from identifyfibers_engine import FiberSettings, analyze_fibers, planar_transverse

MODE = "Ridge + transverse support"
CFG = FiberSettings(tracing_method="fire2d", threshold_method=MODE.lower())


def pair(separation=4., sigma=1., interrupted=False):
    y, x = np.indices((81, 137), dtype=float)
    y -= 40
    x -= 68
    ends = ndtr((54 - np.abs(x)) / sigma)
    upper = np.exp(-.5*((y + separation / 2) / sigma)**2)
    if interrupted:
        upper[np.abs(x) <= 8] = 0
    lower = np.exp(-.5*((y - separation / 2) / sigma)**2)
    return (ends * (lower + .8 * upper)).astype('f')


@pytest.mark.parametrize("sep,sigma", [(3., 1.), (4., 1.), (4., 1.5)])
@pytest.mark.parametrize("interrupted", [False, True])
@pytest.mark.parametrize("transpose", [False, True])
def test_neighbor_keeps_its_own_endpoints_when_another_stops(sep, sigma, interrupted, transpose):
    x = pair(sep, sigma, interrupted)
    if transpose:
        x = x.T
    original = x.copy()
    result = analyze_fibers(x, settings=CFG)
    assert np.array_equal(original, x)
    labels = result.label_image.T if transpose else result.label_image
    lower, upper = labels[42], labels[38]
    assert len(result.fibers) == (3 if interrupted else 2)
    assert lower[25] == lower[110] != 0
    assert upper[25] and upper[110] and lower[25] not in (upper[25], upper[110])
    assert (upper[25] != upper[110]) == interrupted
    for f in result.fibers:
        q = f.coordinates
        assert np.all(result.binary_mask[tuple(q.T)])
        assert np.all(np.abs(np.diff(q, axis=0)).max(axis=1) == 1)
        assert f.intensity_integrated == pytest.approx(x[result.label_image == f.number].sum(dtype=float))


@pytest.mark.parametrize("dark", [False, True])
def test_normalization_and_polarity_preserve_order(dark):
    signal = pair(separation=5)
    x = 7 - 3 * signal if dark else 7 + 3 * signal
    result = analyze_fibers(x, settings=replace(CFG, polarity="dark" if dark else "bright"))
    assert len(result.fibers) == 2
    owner = result.label_image
    assert owner[42, 28] == owner[42, 95] != 0
    assert owner[37, 28] == owner[37, 95] != 0
    assert owner[42, 28] != owner[37, 28]


def test_single_band_is_not_duplicated():
    y, x = np.indices((65, 141))
    raw = np.exp(-.5 * ((y-32) / 2.)**2) * ndtr((52-abs(x-70))/2.)
    r = analyze_fibers(raw, settings=CFG)
    assert len(r.fibers) == 1
    assert r.fibers[0].shared_centerline_fraction == 0
    assert r.label_image[32, 25] == r.label_image[32, 115] == 1


def test_nonfinite_and_masks_split_real_support():
    raw = pair(separation=5)
    raw[:, 52:56] = np.nan
    mask = np.ones_like(raw, bool)
    mask[:, 83:86] = False
    r = analyze_fibers(raw, mask=mask, settings=CFG)
    assert len(r.fibers) >= 2
    assert not r.binary_mask[~mask | ~np.isfinite(raw)].any()
    for f in r.fibers:
        left, right = np.min(f.coordinates[:, 1]), np.max(f.coordinates[:, 1])
        assert right < 52 or left >= 56
        assert right < 83 or left >= 86


def test_neighbors_outside_parent_cannot_change_a_trace():
    x = pair(separation=5)
    labels = np.zeros(x.shape, np.int32)
    labels[19:65, 10:125] = 44
    labels[:15] = 9
    a = analyze_fibers(x, labels=labels, settings=CFG)
    x[labels != 44] = 200 * np.random.default_rng(12).random((labels != 44).sum())
    b = analyze_fibers(x, labels=labels, settings=CFG)
    assert len(a.fibers) == 2
    original = [f.coordinates for f in a.fibers if f.parent_object == 44]
    changed = [f.coordinates for f in b.fibers if f.parent_object == 44]
    assert len(original) == len(changed)
    for p, q in zip(original, changed):
        assert (labels[tuple(q.T)] == 44).all()
        np.testing.assert_array_equal(p, q)


def test_ridge_and_supplied_masks_skip_transverse_check(monkeypatch):
    raw = pair()
    def forbidden(*args):
        raise AssertionError("The opt-in check ran on a different path.")
    monkeypatch.setattr(planar_transverse, "refine", forbidden)
    for method in ["ridge hysteresis", "ridge + contact check"]:
        analyze_fibers(raw, settings=replace(CFG, threshold_method=method))
    supplied = raw > .45
    plain = analyze_fibers(raw, segmentation_mask=supplied,
                           settings=replace(CFG, threshold_method="ridge hysteresis"))
    opt = analyze_fibers(raw, segmentation_mask=supplied, settings=CFG)
    np.testing.assert_array_equal(plain.label_image, opt.label_image)
    np.testing.assert_array_equal(plain.binary_mask, opt.binary_mask)


def test_disconnected_signal_cannot_supply_its_own_seed():
    raw = pair(separation=12)
    mask = np.ones_like(raw, bool)
    smooth = ndi.gaussian_filter(raw, 1.)
    first = np.zeros_like(mask)
    first[46, 68] = True
    evidence = dict(signal=raw, smooth=smooth, radius=1., noise=0., bg=0., low=.1)
    out = planar_transverse.refine(first, raw, mask, CFG, evidence)
    assert out[46, 68] and not out[:40].any()
    np.testing.assert_array_equal(evidence["foreground"], out)
    assert not np.shares_memory(out, evidence["foreground"])


@pytest.mark.parametrize("shape", [(1, 35), (35, 1), (64, 64)])
def test_empty_field_produces_no_paths(shape):
    r = analyze_fibers(np.zeros(shape), settings=CFG)
    assert not r.binary_mask.any()
    assert not r.fibers


def test_threshold_correction_applies():
    r = analyze_fibers(pair(), settings=replace(CFG, threshold_lower=1.))
    assert not r.fibers


def test_cellprofiler_setting_does_not_change_legacy_default_or_schema():
    from test_settings_schema import module_settings
    m = module_settings()
    assert m.threshold_method.value == "Ridge hysteresis"
    old = m.settings()
    m.threshold_method.value = MODE
    m.show_advanced.value = True
    assert m.settings() == old
    for choice in (m.threshold_correction, m.threshold_lower, m.threshold_upper):
        assert choice in m.visible_settings()
    assert MODE in m.threshold_method.doc
    from test_module_outputs import test_run_registers_diagnostic_image_and_matching_measurement_schema
    test_run_registers_diagnostic_image_and_matching_measurement_schema(MODE)


def test_principal_tensor_direction_matches_symmetric_eigensolver():
    rng = np.random.default_rng(18)
    gx, gy = rng.standard_normal((2, 22, 19))
    sigma = np.sqrt(2.)
    moments = np.array([[gx*gx, gx*gy], [gx*gy, gy*gy]])
    reference = ndi.gaussian_filter(moments, (0., 0., sigma, sigma))
    _, vectors = np.linalg.eigh(reference.transpose(2, 3, 0, 1))
    x, y = vectors[..., 0, 1], vectors[..., 1, 1]
    index = np.arange(gx.size)
    c, s = planar_transverse._normal(gx, gy, sigma, index)
    np.testing.assert_allclose(c, (x*x - y*y).ravel(), atol=5e-14)
    np.testing.assert_allclose(s, (2*x*y).ravel(), atol=5e-14)


def test_gaussian_gain_matches_discrete_impulse_response():
    impulse = np.zeros((49, 49))
    impulse[24, 24] = 1.
    for radius in (.5, np.sqrt(2.), 4.):
        expected = np.linalg.norm(ndi.gaussian_filter(impulse, radius))
        assert planar_transverse._gain(radius) == pytest.approx(expected)


def test_noise_estimate_ignores_outside_values():
    data = np.arange(120, dtype=float).reshape(12, 10)
    region = np.zeros_like(data, bool)
    region[2:7, 3:9] = True
    original = planar_transverse._noise(data, region)
    data[~region] = np.nan
    assert np.isfinite(original) and original > 0
    assert planar_transverse._noise(data, region) == original


def test_cellprofiler_exports_consistent_metrics(tmp_path):
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.object import ObjectSet
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.workspace import Workspace
    from identifyfibers import IdentifyFibers
    m = IdentifyFibers()
    assert MODE in m.threshold_method.choices
    m.input_image.value = "Collagen"
    m.threshold_method.value = MODE
    m.use_fft.value = False
    m.show_window = False
    data = pair(separation=4., sigma=1.5, interrupted=True)
    sets = ImageSetList()
    images = sets.get_image_set(0)
    images.add("Collagen", Image(data))
    objects = ObjectSet()
    pipeline = Pipeline()
    pipeline.add_module(m)
    store = Measurements(filename=str(tmp_path / "transverse.h5"))
    try:
        m.run(Workspace(pipeline, m, images, objects, store, sets))
        name = m.output_objects.value
        out = objects.get_objects(name).segmented
        assert out.max() == store.get_current_image_measurement("Count_" + name) == 3
        for key in ("ContactRefined", "SharedCenterlineFraction", "RidgePairWarning"):
            assert len(store.get_current_measurement(name, "Fiber_" + key)) == 3
        measured = store.get_current_measurement(name, "Fiber_IntensityIntegrated")
        assert measured.sum() == pytest.approx(data[out > 0].sum())
    finally:
        store.close()
