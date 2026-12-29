"""The Test Mode shortcut must be invisible to measurements and ordinary runs."""

from dataclasses import replace
import gc
import pickle
from types import SimpleNamespace
import weakref

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import core, testcache11 as cache, volume


class _Module:
    pass


def _workspace(enabled=True):
    return SimpleNamespace(pipeline=SimpleNamespace(test_mode=enabled))


def _plane():
    image = np.zeros((42, 121), np.float32)
    image[20, 8:113] = 1
    return ndi.gaussian_filter(image, 1.1)[:, ::-1]


def _stack():
    image = np.zeros((33, 24, 25), np.float32)
    image[:, 10:14, 10:14] = np.exp(-.12 * np.arange(33))[:, None, None]
    return image


def _count(monkeypatch, target, name):
    original = getattr(target, name)
    calls = []

    def count(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(target, name, count)
    return calls


def test_ordinary_execution_never_hashes_or_copies_responses(monkeypatch):
    def forbidden(*args):
        pytest.fail("an inactive or oversized request was hashed")

    monkeypatch.setattr(cache, "_fingerprint", forbidden)
    image = _plane()
    valid = np.isfinite(image)
    owner = _Module()
    for workspace in (None, SimpleNamespace(), _workspace(False), _workspace("True")):
        with cache.test_mode_cache(owner, workspace):
            assert cache.reuse_sato(lambda a, m: a, image, valid, ()) is image
    with pytest.raises(RuntimeError):
        with cache.test_mode_cache(owner, _workspace()):
            monkeypatch.setattr(cache, "_MAX_BYTES", image.nbytes - 1)
            assert cache.reuse_sato(lambda a, m: a, image, valid, ()) is image
            raise RuntimeError
    assert cache._active.get() is None
    core.analyze_fibers(image)
    volume.analyze_volume(_stack(), (.75, .25, .25))


def test_planar_reuse_is_limited_to_matching_signal_and_roi(monkeypatch):
    image = _plane()
    valid = np.ones(image.shape, bool)
    parents = np.ones(image.shape, np.int32)
    cfg = core.FiberSettings(tracing_method="fire2d", threshold_method="manual")
    strict = replace(cfg, minimum_length=500)
    expected = core.analyze_fibers(image, parents, valid, strict)
    calls = _count(monkeypatch, core, "_enhance")
    owner = _Module()
    with cache.test_mode_cache(owner, _workspace()):
        result = core.analyze_fibers(image, parents, valid, cfg)
        assert result.fibers and not expected.fibers
        for _ in range(2):
            result.enhanced.fill(-1)
            result = core.analyze_fibers(image, parents, valid, strict)
            assert pickle.dumps(result) == pickle.dumps(expected)
        assert len(calls) == 1
        for changes in (dict(num_scales=2), dict(min_width=2), dict(max_width=9),
                        dict(polarity="dark"), dict(threshold_method="ridge hysteresis")):
            core.analyze_fibers(image, parents, valid, replace(cfg, **changes))
        core.analyze_fibers(image, parents, valid,
                            replace(cfg, threshold_method="ridge + contact check"))
        assert len(calls) == 6
        image[20, 60] = np.nan
        core.analyze_fibers(image, parents, valid, cfg)
        valid[20, 57] = False
        core.analyze_fibers(image, parents, valid, cfg)
        parents[20, 55] = 0
        result = core.analyze_fibers(image, parents, valid, cfg)
        assert len(calls) == 9
    assert pickle.dumps(result) == pickle.dumps(core.analyze_fibers(image, parents, valid, cfg))


def test_volume_recomputes_depth_diagnostics_and_raw_intensities(monkeypatch):
    from identifyfibers_engine import depth10

    image = _stack()
    pitch = np.array([.75, .25, .25])
    mask = np.ones_like(image, bool)
    cfg = volume.Settings3D(ridge_hysteresis=True, depth_correction=True)
    expected = volume.analyze_volume(image, pitch, cfg, mask)
    assert expected.fibers and expected.fibers[0]["DepthLogSlopePerUm"] < 0
    calls = _count(monkeypatch, volume, "tubeness")
    fits = _count(monkeypatch, depth10, "prepare")
    owner = _Module()
    with cache.test_mode_cache(owner, _workspace()):
        result = volume.analyze_volume(image, pitch, cfg, mask)
        for _ in range(2):
            result.enhanced.fill(-1)
            result = volume.analyze_volume(image.copy(), pitch, cfg, mask)
            assert pickle.dumps(result) == pickle.dumps(expected)
        assert len(calls) == 1 and len(fits) == 3
        volume.analyze_volume(image, pitch, replace(cfg, correction=.88), mask)
        assert len(calls) == 1
        plain = replace(cfg, depth_correction=False)
        volume.analyze_volume(image, pitch, plain, mask)
        pitch[0] = 1.
        volume.analyze_volume(image, pitch, plain, mask)
        mask[:, 10, 10] = False
        volume.analyze_volume(image, pitch, plain, mask)
        image[:, 11, 11] *= .5
        volume.analyze_volume(image, pitch, plain, mask)
        volume.analyze_volume(image, pitch, replace(plain, width_min=.6), mask)
        volume.analyze_volume(image, pitch, replace(plain, width_max=1.8), mask)
        assert len(calls) == 7
        assert volume.analyze_volume(image, pitch, binary=image > .5).enhanced is None
        assert len(calls) == 7


@pytest.mark.parametrize("limit", ["_MAX_ENTRIES", "_MAX_BYTES"])
def test_lru_budget_instance_lifetime_and_nested_contexts(monkeypatch, limit):
    owner, other = _Module(), _Module()
    ref = weakref.ref(owner)
    image = _plane()
    valid = np.isfinite(image)
    monkeypatch.setattr(cache, "_entries", cache.OrderedDict())
    monkeypatch.setattr(cache, limit, 2 if limit == "_MAX_ENTRIES" else 2 * image.nbytes)
    calls = []

    def run(parameter):
        def compute(a, m):
            calls.append(parameter)
            return a.copy()
        return cache.reuse_sato(compute, image, valid, (parameter,))

    with cache.test_mode_cache(owner, _workspace()):
        for number in (1, 2, 1, 3, 1, 2):
            run(number)
        assert calls == [1, 2, 3, 2]
        with cache.test_mode_cache(other, _workspace()):
            run(2)
        run(2)
        assert calls == [1, 2, 3, 2, 2]
    assert len(cache._entries) == 2 and not vars(owner)
    del owner
    gc.collect()
    assert ref() is None and len(cache._entries) == 1
    with cache.test_mode_cache(other, _workspace(False)):
        assert not cache._entries


@pytest.mark.parametrize("stack", [False, True])
def test_cellprofiler_pipeline_switch_controls_reuse(monkeypatch, tmp_path, stack):
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.object import ObjectSet
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.workspace import Workspace
    from identifyfibers import IdentifyFibers

    module = IdentifyFibers()
    module.set_module_num(1)
    module.input_image.value = "Signal"
    if stack:
        module.workflow.value = module.VOLUME
        module.y_um.value = .25
        module.vol_seg.value = "Sato + Otsu"
        calls = _count(monkeypatch, volume, "tubeness")
    else:
        module.threshold_method.value = "Otsu"
        calls = _count(monkeypatch, core, "_enhance")
    pipeline = Pipeline()
    pipeline.add_module(module)
    snapshots = []
    for index, mode in enumerate((False, True, True, False)):
        pipeline.test_mode = mode
        images = ImageSetList()
        src = images.get_image_set(0)
        src.add("Signal", Image(_stack(), dimensions=3, spacing=(.75, .25, .25))
                if stack else Image(_plane()))
        objects = ObjectSet()
        store = Measurements(filename=str(tmp_path / ("%d.h5" % index)))
        try:
            workspace = Workspace(pipeline, module, src, objects, store, images)
            pipeline.run_module(module, workspace)
            labels = objects.get_objects(module.output_objects.value).segmented
            response = src.get_image(module.enhanced_image.value).pixel_data
            snapshots.append((labels.tobytes(), response.tobytes()))
            response.fill(0)
        finally:
            store.close()
        assert len(calls) == (1, 2, 2, 3)[index]
    assert len(set(snapshots)) == 1
