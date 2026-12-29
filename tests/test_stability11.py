"""Threshold sensitivity must preserve labels, measurements and object order."""

from dataclasses import replace
import pickle
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import core, stability11, testcache11


def _result(ids, lengths=None):
    labels = np.asarray(ids, np.int32).reshape(1, -1)
    if lengths is None:
        lengths = range(1, labels.max() + 1)
    fibers = [SimpleNamespace(number=i, centerline_length=x, length=100.)
              for i, x in enumerate(lengths, 1)]
    return core.FiberAnalysisResult(label_image=labels, fibers=fibers)


def test_two_repeats_use_original_inputs_and_match_swapped_ids(monkeypatch):
    primary = _result([1, 1, 1, 1, 2, 2, 2, 0, 0], [10, 30])
    lower = _result([2, 2, 2, 2, 1, 1, 0, 1, 0], [22, 11])
    higher = _result([1, 1, 1, 0, 2, 2, 2, 0, 0], [14, 24])
    signal = np.ones(primary.label_image.shape)
    parents = np.array([[1, 1, 1, 1, 9, 9, 9, 9, 0]])
    domain = parents > 0
    cfg = core.FiberSettings(tracing_method="fire2d", threshold_method="ridge + contact check",
                             threshold_correction=.8, threshold_lower=.1, threshold_upper=.75,
                             bridge_gaps=True, protect_valleys=True, pixel_size=.5)
    calls = []

    def analyze(image, labels, mask, settings):
        assert image is signal and labels is parents and mask is domain
        assert settings == replace(cfg, threshold_correction=settings.threshold_correction)
        calls.append(settings.threshold_correction)
        return lower if settings.threshold_correction < cfg.threshold_correction else higher

    monkeypatch.setattr(core, "analyze_fibers", analyze)
    snapshot = pickle.dumps(primary)
    scores, ranges = stability11.audit(primary, signal, parents, domain, cfg, 25)
    assert calls == pytest.approx([.6, 1.])
    np.testing.assert_allclose(scores, [6 / 7, 2 / 3])
    # Use centerlines, include the unperturbed extrema, and convert to pixels.
    np.testing.assert_array_equal(ranges, [8., 16.])
    assert pickle.dumps(primary) == snapshot


@pytest.mark.parametrize("a,b,scores,partners", [
    # A split and its converse. The dominant piece keeps the match.
    ("111111", "112222", [.8], [2]),
    ("112222", "111111", [0, .8], [np.nan, 1]),
    # Equal Dice even with unequal intersection counts, in both directions.
    ("111000", "122222", [0], [np.nan]),
    ("122222", "111000", [0, 0], [np.nan, np.nan]),
    ("111111", "111222", [0], [np.nan]),
    ("111111", "123333", [.8], [3]),  # a tie below the maximum is harmless
    # A second-best partner cannot rescue a nonreciprocal match.
    ("1111122222", "1111211111", [0, 10/14], [np.nan, 1]),
    # Positive overlap suffices. Unshared foreground counts in the denominator.
    ("1111111111000000000", "0000000001111111111", [.1], [1]),
    ("1100", "0011", [0], [np.nan]),
    ("1100", "0000", [0], [np.nan]),
    ("0000", "0011", [], []),
])
def test_reciprocity_and_ties(a, b, scores, partners):
    p, q = _result(list(a)), _result(list(b))
    actual = stability11._compare(p, q)
    np.testing.assert_array_equal(actual[0], scores)
    np.testing.assert_array_equal(actual[1], partners)


@pytest.mark.parametrize("missing", [0, 1])
def test_losing_either_match_invalidates_range(monkeypatch, missing):
    primary = _result([1, 1, 1, 1, 2])
    trials = [primary, primary]
    trials[missing] = _result([1, 1, 2, 2, 3])
    monkeypatch.setattr(core, "analyze_fibers", lambda *args: trials.pop(0))
    scores, spread = stability11.audit(primary, np.ones((1, 5)), None, None, core.FiberSettings(), 5)
    np.testing.assert_array_equal(scores, [0., 1.])
    np.testing.assert_array_equal(spread, [np.nan, 1.])


def test_strip_boundaries_and_packed_ids_above_int32(monkeypatch):
    # 65536**2 candidate pairs, only 65536 nonzero intersections.
    n = 65536
    labels = np.arange(1, n + 1, dtype=np.int32).reshape(256, 256)
    fibers = [SimpleNamespace(centerline_length=10.)] * n
    a = core.FiberAnalysisResult(label_image=labels, fibers=fibers)
    b = core.FiberAnalysisResult(label_image=labels[::-1], fibers=fibers)
    s, l = stability11._compare(a, b)
    assert np.all(s == 1) and np.all(l == 10)
    monkeypatch.setattr(stability11, "_STRIP_PIXELS", 1)
    a.label_image = np.array([[1, 2], [2, 2], [0, 2]], np.int32)
    b.label_image = np.array([[1, 2], [1, 2], [2, 2]], np.int32)
    a.fibers = b.fibers = fibers[:2]
    s, l = stability11._compare(a, b)
    np.testing.assert_array_equal(s, [2 / 3, 6 / 8])


def _inputs():
    a = np.zeros((82, 152), np.float32)
    a[13, 8:148] = 1.
    a[30, 8:95] = .4
    a[52, 8:98] = .6
    a[72, 22:130] = np.linspace(.1, .8, 108)
    image = ndi.gaussian_filter(a, 1.2)[:, ::-1]
    parents = np.ones_like(a, np.int32)
    parents[:, 75:] = 400
    valid = np.ones_like(a, bool)
    valid[:, :9] = False
    return image, parents, valid


def test_test_mode_reuses_filter_without_changing_any_measurement(monkeypatch):
    class Module:
        pass

    image, parents, domain = _inputs()
    for a in (image, parents, domain):
        a.setflags(write=False)
    cfg = core.FiberSettings(tracing_method="fire2d", threshold_method="otsu", minimum_length=8.)
    calls = []
    enhance = core._enhance

    def counted(*args):
        calls.append(1)
        return enhance(*args)

    monkeypatch.setattr(core, "_enhance", counted)
    snapshots = []
    module = Module()
    for enabled, expected in [(False, 6), (True, 2), (True, 0), (False, 6)]:
        workspace = SimpleNamespace(pipeline=SimpleNamespace(test_mode=enabled))
        calls.clear()
        with testcache11.test_mode_cache(module, workspace):
            r = core.analyze_fibers(image, parents, domain, cfg)
            before = pickle.dumps(r)
            s, l = stability11.audit(r, image, parents, domain, cfg, 20.)
            assert pickle.dumps(r) == before and len(calls) == expected
            assert {f.parent_object for f in r.fibers} == {1, 400}
            assert np.any((s > 0) & (s < 1)) and (l > 0).any()
            assert (s == 0).any() and np.array_equal(np.isnan(l), s == 0)
            snapshots.append((before, s.tobytes(), l.tobytes()))
    assert len(set(snapshots)) == 1


def test_empty_primary_and_invalid_parameters():
    image = np.zeros((21, 27), np.float32)
    cfg = core.FiberSettings()
    r = core.analyze_fibers(image, settings=cfg)
    values = stability11.audit(r, image, None, None, cfg, 5)
    assert all(x.dtype.kind == "f" and x.shape == (0,) for x in values)
    for bad in (0, -1, 100, 101, np.nan, np.inf):
        with pytest.raises(ValueError, match="percent"):
            stability11.audit(r, image, None, None, cfg, bad)
    for mode in ("manual", "percentile"):
        with pytest.raises(ValueError, match="automatic"):
            stability11.audit(r, image, None, None, replace(cfg, threshold_method=mode), 5)
    for bad in (image[None], image[1:]):
        with pytest.raises(ValueError, match="2D"):
            stability11.audit(r, bad, None, None, cfg, 5)
    with pytest.raises(ValueError, match="mask"):
        stability11.audit(r, image, None, image[1:], cfg, 5)
    with pytest.raises(ValueError, match="labels"):
        stability11.audit(r, image, image[1:], None, cfg, 5)
    r.label_image[0, 0] = 1
    with pytest.raises(ValueError, match="IDs"):
        stability11.audit(r, image, None, None, cfg, 5)


def _cp():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.object import ObjectSet
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.setting import ValidationError
    from cellprofiler_core.workspace import Workspace
    from identifyfibers import IdentifyFibers
    return SimpleNamespace(**locals())


def test_optional_columns_and_validation_follow_the_selected_workflow():
    c = _cp()
    m = c.IdentifyFibers()
    m.input_image.value = "Signal"
    fields = {"StabilityScore", "LengthRange_px"}
    assert not m.audit_stability.value
    assert fields.isdisjoint(m.get_measurements(None, "Fibers", "Fiber"))
    m.audit_stability.value = True
    for p in (0., 100., np.nan):
        m.stability_percent.value = p
        with pytest.raises(c.ValidationError, match="percentage"):
            m.validate_module(None)
    m.stability_percent.value = 5.
    m.validate_module(None)
    for choice in m.threshold_method.choices:
        m.threshold_method.value = choice
        active = choice in m._automatic_methods
        visible = [s.key() for s in m.visible_settings()]
        assert (m.stability_percent.key() in visible) == active
        assert (m.audit_stability.key() in visible) == active
        assert (fields <= set(m.get_measurements(None, "Fibers", "Fiber"))) == active
        assert ("ThresholdChangePct" in m.get_measurements(None, "Image", "FiberEvidence")) == active
        cols = [k for obj, k, typ in m.get_measurement_columns(None)]
        for col in ("Fiber_StabilityScore", "Fiber_LengthRange_px", "FiberEvidence_ThresholdChangePct"):
            assert cols.count(col) == int(active)
    m.threshold_method.value = "Otsu"
    m.workflow.value = m.VOLUME
    assert m.audit_stability.key() not in [s.key() for s in m.visible_settings()]
    assert all("StabilityScore" not in k and "LengthRange_px" not in k and "ThresholdChangePct" not in k
               for obj, k, typ in m.get_measurement_columns(None))


@pytest.mark.parametrize("blank", [False, True])
def test_pipeline_preserves_primary_and_writes_results_in_object_order(tmp_path, blank):
    c = _cp()
    m = c.IdentifyFibers()
    # Reference analysis below uses the original fixed Otsu width interval.
    m.width_mode.value = "Fixed widths"
    m.set_module_num(1)
    m.input_image.value = "Signal"
    m.minimum_length.value = 8.
    m.threshold_method.value = "Otsu"
    m.stability_percent.value = 20.
    pipeline = c.Pipeline()
    pipeline.add_module(m)
    image, _, mask = _inputs()
    if blank:
        image = np.zeros_like(image)
    cfg = core.FiberSettings(tracing_method="fire2d", threshold_method="otsu", minimum_length=8.)
    r = core.analyze_fibers(image, None, mask, cfg)
    assert bool(r.fibers) != blank
    expected = stability11.audit(r, image, None, mask, cfg, 20.)
    for idx, (active, test) in enumerate(((False, False), (True, False), (True, True))):
        m.audit_stability.value = active
        pipeline.test_mode = test
        images, objects = c.ImageSetList(), c.ObjectSet()
        src = images.get_image_set(0)
        src.add("Signal", c.Image(image, mask=mask))
        store = c.Measurements(filename=str(tmp_path / ("%d.h5" % idx)))
        try:
            workspace = c.Workspace(pipeline, m, src, objects, store, images)
            pipeline.run_module(m, workspace)
            np.testing.assert_array_equal(objects.get_objects("Fibers").segmented, r.label_image)
            np.testing.assert_array_equal(store.get_current_measurement("Fibers", "Fiber_CenterlineLength"),
                                          [f.centerline_length for f in r.fibers])
            for key, values in zip(("Fiber_StabilityScore", "Fiber_LengthRange_px"), expected):
                assert store.has_feature("Fibers", key) == active
                if active:
                    np.testing.assert_array_equal(store.get_current_measurement("Fibers", key), values)
            if active:
                assert store.get_current_image_measurement("FiberEvidence_ThresholdChangePct") == 20.
        finally:
            store.close()
