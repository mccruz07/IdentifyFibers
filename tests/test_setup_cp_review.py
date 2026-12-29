"""Exercise the public width controls with native CellProfiler workspaces."""
import csv
import io

import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless

set_headless()
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.object import Objects, ObjectSet
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.setting import ValidationError
from cellprofiler_core.workspace import Workspace
from identifyfibers import IdentifyFibers


@pytest.fixture
def store():
    measurements = Measurements(mode="memory")
    try:
        yield measurements
    finally:
        measurements.close()


def _module(ndim=2, reference=False):
    module = IdentifyFibers()
    module.set_module_num(1)
    module.input_image.value = "Signal"
    module.show_window = True
    if ndim == 3:
        module.workflow.value = module.VOLUME
        module.y_um.value = .25
    if reference:
        module.width_mode.value = "Estimate from reference"
        module.width_reference.value = "Reference"
    pipe = Pipeline()
    pipe.test_mode = True
    pipe.add_module(module)
    return module, pipe


def _ridge(ndim, width=3.4):
    """Offset the peak slightly so the sampled FWHM is not a round number."""
    z, y, _ = np.ogrid[-5:6, :56, :96]
    radius2 = (y - 28.2)**2 + (3*z)**2
    profile = np.exp(-4*np.log(2)*radius2 / width**2)
    data = np.broadcast_to(profile, (11, 56, 96)).astype(np.float32)
    return data if ndim == 3 else data[5]


def _image(data, ndim=None, **kwargs):
    ndim = ndim or data.ndim
    if ndim == 3:
        kwargs.setdefault("spacing", (.75, .25, .25))
    return Image(data, dimensions=ndim, **kwargs)


def _step(module, pipe, store, source, reference=None, objects=None):
    # The Test Mode controller uses Measurements as both the image set and
    # the measurement store. Stepping again can overwrite the same objects.
    store.add("Signal", source)
    if reference is not None:
        store.add("Reference", reference)
    if objects is None:
        objects = ObjectSet(can_overwrite=True)
    workspace = Workspace(pipe, module, store, objects, store, ImageSetList())
    pipe.run_module(module, workspace)
    return workspace


def _setup(workspace):
    module, pipe = workspace.module, workspace.pipeline
    keys = module.get_measurements(pipe, "Image", "FiberSetup")
    columns = [name for obj, name, _ in module.get_measurement_columns(pipe)
               if obj == "Image" and name.startswith("FiberSetup_")]
    assert set(columns) == {"FiberSetup_" + k for k in keys}
    assert len(columns) == len(set(columns)) == len(keys)
    assert ("FiberSetup" in module.get_categories(pipe, "Image")) == bool(keys)
    return {key: workspace.measurements.get_current_image_measurement("FiberSetup_" + key)
            for key in keys}


@pytest.mark.parametrize("ndim", [2, 3])
def test_visible_controls_and_revision_18_preserve_user_choices(ndim, store):
    module, pipe = _module(ndim)
    low, high = ((module.vol_min, module.vol_max) if ndim == 3
                 else (module.min_width, module.max_width))
    assert module.width_mode.value == "Estimate per image"
    assert module.width_mode in module.visible_settings()
    assert module.threshold_correction not in module.visible_settings()
    assert module.apply_widths not in module.settings()
    module.threshold_correction.value = .87
    assert module.threshold_correction in module.visible_settings()
    module.show_advanced.value = True
    assert all(s not in module.visible_settings() for s in
               (low, high, module.num_scales, module.width_reference, module.record_setup))
    module.width_mode.value = "Estimate from reference"
    assert module.width_reference in module.visible_settings()
    for name in ("None", "Signal"):
        module.width_reference.value = name
        with pytest.raises(ValidationError) as error:
            module.validate_module(pipe)
        assert error.value.setting is module.width_reference
    module.width_reference.value = module.enhanced_image.value
    with pytest.raises(ValidationError) as error:
        module.validate_module(pipe)
    assert error.value.setting is module.enhanced_image

    low.value, high.value = 1.125, 3.625
    original = Pipeline.capture_module_settings(module)[:47]
    module.set_settings_from_values(original, 18, module.module_name)
    restored = Pipeline.capture_module_settings(module)
    assert restored[:47] == original
    assert list(restored[47:]) == ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    assert all(s in module.visible_settings() for s in (low, high, module.record_setup))
    assert module.width_reference not in module.visible_settings()
    assert not _setup(_step(module, pipe, store, _image(_ridge(ndim))))
    assert not any(k.startswith("FiberSetup_") for k in store.get_feature_names("Image"))
    for malformed in (original[:-1], original + ["extra"]):
        with pytest.raises(ValueError, match="revision 18"):
            module.upgrade_settings(malformed, 18, module.module_name)


@pytest.mark.parametrize("ndim", [2, 3])
@pytest.mark.parametrize("reference", [False, True])
def test_fix_last_estimate_undo_and_cppipe_roundtrip(ndim, reference, store, monkeypatch):
    from cellprofiler_core.modules import namesandtypes
    from cellprofiler_core.constants.modules import all_modules

    # Use the real pipeline reader without changing global plugin preferences.
    monkeypatch.setitem(all_modules, "IdentifyFibers", IdentifyFibers)
    module, pipe = _module(ndim, reference)
    names = namesandtypes.NamesAndTypes()
    names.set_module_num(1)
    names.process_as_3d.value = ndim == 3
    names.z.value = 3
    names.assignment_method.value = namesandtypes.ASSIGN_RULES
    names.assignments[0].image_name.value = "Signal"
    if reference:
        names.add_single_image()
        names.single_images[0].image_name.value = "Reference"
    pipe.add_module(names)
    module.threshold_method.value = "Coherence hysteresis"
    module.record_setup.value = False
    module.minimum_length.value = 7.25
    module.vol_length.value = 4.25
    pipe.edit_module(module.module_num, False)
    original = Pipeline.capture_module_settings(module)
    module.test_valid(pipe)

    signal = _image(_ridge(ndim, 3.4 if reference else 9.6))
    ref = _image(_ridge(ndim, 9.6)) if reference else None
    workspace = _step(module, pipe, store, signal, ref)
    before = _setup(workspace)
    assert before["Source"] == (2 if reference else 1)
    assert before["Applied"] == 1 and before["Fallback"] == 0
    assert before["Profiles"] >= 3
    assert before["MinimumLength_um" if ndim == 3 else "MinimumLength_px"] == (
        4.25 if ndim == 3 else 7.25)
    assert Pipeline.capture_module_settings(module) == original
    labels = workspace.object_set.get_objects("Fibers").segmented.copy()
    enhanced = store.get_image("FiberEnhanced").pixel_data.copy()
    button = module.apply_widths
    assert button in module.visible_settings() and not button.save_to_pipeline
    module.test_valid(pipe)
    # Emulate ModuleView and PipelineController after clicking DoSomething.
    button.on_event_fired()
    button.set_value_text(None)
    module.on_setting_changed(button, pipe)
    pipe.edit_module(module.module_num, module.change_causes_prepare_run(button))
    module.on_setting_changed(button, pipe)  # ModuleView after controller notification
    assert module.width_mode.value == "Fixed widths" and module.record_setup.value
    assert button not in module.visible_settings()
    module.test_valid(pipe)
    saved = io.StringIO()
    pipe.dump(saved, save_image_plane_details=False)
    loaded = Pipeline()
    loaded.loadtxt(io.StringIO(saved.getvalue()), raise_on_error=True)
    fixed = loaded.modules()[-1]
    if reference:
        # A locked detector must remain valid after the user removes
        # the now-unused reference channel from NamesAndTypes.
        upstream = next(m for m in loaded.modules() if m.module_name == "NamesAndTypes")
        upstream.single_images[0].remover.on_event_fired()
        loaded.edit_module(upstream.module_num, True)
    fixed.test_valid(loaded)
    assert Pipeline.capture_module_settings(fixed) == Pipeline.capture_module_settings(module)
    pipe.undo()
    assert Pipeline.capture_module_settings(module) == original
    assert button not in module.visible_settings()

    # No reference is provided to the reloaded pipeline. Compare actual
    # detector state and output, including precision beyond CP's six decimals.
    store.next_image_set()
    output = _step(fixed, loaded, store, signal)
    after = _setup(output)
    unit = "_um" if ndim == 3 else "_px"
    assert before["MinWidth" + unit] != round(before["MinWidth" + unit], 6)
    assert after["Source"] == after["Applied"] == after["Fallback"] == 0
    for key in ("MinWidth" + unit, "MaxWidth" + unit, "Scales",
                "MinimumLength" + unit, "MedianLowCut", "MedianHighCut"):
        assert before[key] == after[key]
    np.testing.assert_array_equal(output.object_set.get_objects("Fibers").segmented, labels)
    np.testing.assert_array_equal(store.get_image("FiberEnhanced").pixel_data, enhanced)


@pytest.mark.parametrize("ndim", [2, 3])
def test_per_image_and_reference_estimates_stay_distinct_in_csv(ndim, store, tmp_path):
    exporter_module = pytest.importorskip("cellprofiler.modules.exporttospreadsheet")
    from cellprofiler_core.preferences import ABSOLUTE_FOLDER_NAME

    local, pipe = _module(ndim)
    pipe.test_mode = False
    external, _ = _module(ndim, reference=True)
    external.set_module_num(2)
    external.output_objects.value = "Control"
    for image in (external.enhanced_image, external.skeleton_image, external.uncovered_image):
        image.value += "Control"
    pipe.add_module(external)
    exporter = exporter_module.ExportToSpreadsheet()
    exporter.set_module_num(3)
    pipe.add_module(exporter)
    exporter.directory.dir_choice = ABSOLUTE_FOLDER_NAME
    exporter.directory.custom_path = str(tmp_path)
    exporter.wants_everything.value = True
    exporter.wants_prefix.value = False
    exporter.delimiter.value = exporter_module.DELIMITER_COMMA

    for index, width in enumerate((2., 5.)):
        if index:
            store.next_image_set()
        objects = ObjectSet()
        signal = _image(_ridge(ndim, width))
        reference = _image(_ridge(ndim, 6.))
        first = _step(local, pipe, store, signal, objects=objects)
        second = _step(external, pipe, store, signal, reference, objects)
        keys = set(_setup(first))
        assert set(_setup(second)) == {key + "_Control" for key in keys}
    exporter.post_run(Workspace(pipe, exporter, store, objects, store, ImageSetList()))
    with (tmp_path / "Image.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2
    key = "FiberSetup_MedianFWHM" + ("_um" if ndim == 3 else "_px")
    assert float(rows[0][key]) < float(rows[1][key])
    assert float(rows[0][key + "_Control"]) == float(rows[1][key + "_Control"])
    for row in rows:
        assert float(row["FiberSetup_Source"]) == 1
        assert float(row["FiberSetup_Source_Control"]) == 2


def test_last_estimate_replaced_or_invalidated_between_steps(store):
    module, pipe = _module()
    module.show_window = False
    module.min_width.value, module.max_width.value = 10., 2.  # inactive fields
    module.validate_module(pipe)
    initial = Pipeline.capture_module_settings(module)
    button = module.apply_widths
    label = button.label
    objects = ObjectSet(can_overwrite=True)
    for width in (2., 6.):
        workspace = _step(module, pipe, store, _image(_ridge(2, width)), objects=objects)
        assert _setup(workspace)["MedianFWHM_px"] == pytest.approx(width, abs=.2)
        # The GUI does not redraw a previously visible button on every Step.
        assert button in module.visible_settings() and button.label == label
        store.next_image_set()
    assert store.get_measurement("Image", "FiberSetup_MedianFWHM_px", 1) < 3
    blank = _image(np.zeros((56, 96), np.float32))
    fallback = _setup(_step(module, pipe, store, blank, objects=objects))
    assert fallback["Fallback"] == 1 and fallback["Applied"] == 0
    assert np.isnan(fallback["MedianFWHM_px"])
    assert (fallback["MinWidth_px"], fallback["MaxWidth_px"]) == (1, 8)
    assert button not in module.visible_settings()
    button.on_event_fired()
    assert Pipeline.capture_module_settings(module) == initial
    _step(module, pipe, store, _image(_ridge(2)), objects=objects)
    module.on_setting_changed(module.input_image, pipe)
    assert button not in module.visible_settings()
    _step(module, pipe, store, _image(_ridge(2)), objects=objects)
    module.minimum_length.value = 37
    button.on_event_fired()
    assert module.width_mode.value == "Estimate per image"
    pipe.test_mode = False
    _step(module, pipe, store, _image(_ridge(2)), objects=objects)
    assert button not in module.visible_settings()


def test_reference_uses_own_mask_and_preserves_target_regions(store):
    module, pipe = _module()
    module.threshold_method.value = "Manual"
    module.threshold_value.value = .31
    module.analysis_mode.value = module.MODE_OBJECTS
    module.input_objects.value = "Parents"
    data = np.zeros((72, 96), np.float32)
    data[12:15], data[34:41], data[53:64] = 1., .8, .75
    mask = np.indices(data.shape)[0] < 48
    labels = np.zeros(data.shape, np.int32)
    labels[20:, :48], labels[20:, 48:] = 1, 2
    parents = Objects()
    parents.segmented = labels
    objects = ObjectSet(can_overwrite=True)
    objects.add_objects(parents, "Parents")
    source = _image(data, mask=mask)
    # A 3 px ridge is outside the parents. Another 11 px ridge is masked.
    local = _setup(_step(module, pipe, store, source, objects=objects))
    assert local["MedianFWHM_px"] == 7
    store.next_image_set()
    module.width_mode.value = "Estimate from reference"
    module.width_reference.value = "Reference"
    external = np.zeros((96, 120), np.float32)
    external[12:15], external[60:69] = 1., .8
    ref_mask = np.indices(external.shape)[0] >= 45
    ref = _image(external, mask=ref_mask)
    result = _setup(_step(module, pipe, store, source, ref, objects))
    assert result["MedianFWHM_px"] == 9
    assert result["ThresholdRegions"] == 2
    assert result["MedianLowCut"] == result["MedianHighCut"] == .31
    regions = objects.get_objects("Fibers").segmented
    assert not regions[~mask | (labels == 0)].any()
    np.testing.assert_array_equal(store.get_current_measurement("Fibers", "Parent_Parents"), [1, 2])
    np.testing.assert_allclose(store.get_current_measurement("Fibers", "Fiber_IntensityIntegrated"),
                               np.bincount(regions.ravel(), weights=data.ravel())[1:])
    ref.mask = np.zeros_like(ref_mask)
    with pytest.raises(ValueError, match="reference"):
        _step(module, pipe, store, source, ref, objects)
    assert module.apply_widths not in module.visible_settings()
    module.apply_widths.on_event_fired()
    assert module.width_mode.value == "Estimate from reference"


def test_reference_volume_and_target_use_opposite_masks(store):
    module, pipe = _module(3, reference=True)
    module.vol_seg.value = "Sato + ridge hysteresis"
    module.analysis_mode.value = module.MODE_OBJECTS
    module.input_objects.value = "Parents"
    narrow = _ridge(3)
    data = np.concatenate([narrow, _ridge(3, 8.)], axis=1)
    mask = np.zeros_like(data, bool)
    mask[:, :narrow.shape[1]] = True
    target = _image(data, mask=mask)
    reference = _image(np.concatenate([narrow, _ridge(3, 9.6)], axis=1), mask=~mask)
    labels = np.ones_like(data, np.int32)
    labels[:, :, 48:] = 2
    parents = Objects()
    parents.segmented = labels
    parents.parent_image = target
    objects = ObjectSet()
    objects.add_objects(parents, "Parents")
    result = _setup(_step(module, pipe, store, target, reference, objects))
    assert result["MedianFWHM_um"] == pytest.approx(9.6 * .25, rel=.02)
    assert result["ThresholdRegions"] == 2
    regions = objects.get_objects("Fibers").segmented
    assert not regions[~mask].any()
    np.testing.assert_array_equal(store.get_current_measurement("Fibers", "Parent_Parents"), [1, 2])
    np.testing.assert_allclose(store.get_current_measurement("Fibers", "Fiber3D_IntensityIntegrated"),
                               np.bincount(regions.ravel(), weights=data.ravel())[1:])


@pytest.mark.parametrize("ndim", [2, 3])
@pytest.mark.parametrize("reference", [False, True])
@pytest.mark.parametrize("issue", ["binary", "singleton", "rgb"])
def test_auto_requires_one_native_intensity_channel(ndim, reference, issue, store):
    module, pipe = _module(ndim, reference)
    data = _ridge(ndim)
    # CellProfiler's grayscale getter can silently convert masks and RGB
    # images with equal channels. A singleton channel may also cause IndexError.
    raw = data > .5 if issue == "binary" else data[..., None]
    if issue == "rgb":
        raw = np.repeat(raw, 3, axis=-1)
    invalid = _image(raw, ndim)
    with pytest.raises(ValueError, match="grayscale"):
        if reference:
            _step(module, pipe, store, _image(data), invalid)
        else:
            _step(module, pipe, store, invalid)
    assert not store.has_feature("Image", "Count_Fibers")


@pytest.mark.parametrize("ndim", [2, 3])
@pytest.mark.parametrize("message,make_reference", [
    pytest.param("dimensionality", lambda data: _image(_ridge(5 - data.ndim)), id="dimensions"),
    pytest.param("mask", lambda data: _image(data, mask=np.ones_like(data[:1], bool)), id="mask"),
    pytest.param("spacing", lambda data: _image(data, spacing=(3, 1, 2)), id="sampling"),
    pytest.param("spacing", lambda data: _image(data, spacing=(1,)), id="malformed"),
    pytest.param("spacing", lambda data: _image(data, spacing=(0,) * data.ndim), id="zero"),
    pytest.param("reference", lambda data: _image(np.zeros_like(data)), id="blank"),
])
def test_reference_errors_stop_before_measurement(ndim, message, make_reference, store):
    module, pipe = _module(ndim, reference=True)
    data = _ridge(ndim)
    with np.errstate(all="raise"), pytest.raises(ValueError, match=message):
        _step(module, pipe, store, _image(data), make_reference(data))
    assert not store.has_feature("Image", "Count_Fibers")
    assert module.apply_widths not in module.visible_settings()


@pytest.mark.parametrize("pixel_size", [.001, 3.])
def test_unresolved_volume_cannot_use_physically_inapplicable_fallback(pixel_size, store):
    module, pipe = _module(3)
    module.y_um.value = pixel_size
    with pytest.raises(ValueError, match="fallback"):
        _step(module, pipe, store, _image(np.zeros((5, 20, 32), np.float32)))


@pytest.mark.parametrize("ndim", [2, 3])
@pytest.mark.parametrize("probability", [False, True])
def test_external_segmentation_bypasses_reference_and_setup(ndim, probability, store):
    module, pipe = _module(ndim, reference=True)
    module.show_advanced.value = True
    selector = module.vol_seg if ndim == 3 else module.threshold_method
    if probability:
        selector.value = "Fiber probability map"
        module.probability_image.value = "External"
    else:
        selector.value = "CellProfiler binary volume" if ndim == 3 else "CellProfiler binary image"
        module.binary_image.value = "External"
    assert all(s not in module.visible_settings() for s in
               (module.width_mode, module.width_reference, module.record_setup, module.apply_widths))
    module.validate_module(pipe)
    data = _ridge(ndim)
    store.add("External", _image(data if probability else data >= .5))
    assert not _setup(_step(module, pipe, store, _image(data)))
    assert store.get_current_image_measurement("Count_Fibers") > 0
    assert not any(k.startswith("FiberSetup_") for k in store.get_feature_names("Image"))


@pytest.mark.parametrize("ndim", [2, 3])
def test_switching_to_external_in_same_test_cycle_drops_stale_setup_only(ndim, store):
    module, pipe = _module(ndim)
    raw = _ridge(ndim, 6.)
    key = "FiberSetup_MedianFWHM_" + ("um" if ndim == 3 else "px")
    _step(module, pipe, store, _image(raw))
    previous = store.get_current_image_measurement(key)
    store.next_image_set()
    current = _step(module, pipe, store, _image(raw))
    if ndim == 3:
        assert current.display_data.volume_rows[1][0] == "Per image widths"
        module.vol_seg.value = "CellProfiler binary volume"
    else:
        module.threshold_method.value = "CellProfiler binary image"
    assert store.has_current_measurements("Image", key)
    store.add_image_measurement(key + "_Control", 72.)
    store.add("Binary", _image(raw > .4))
    module.binary_image.value = "Binary"
    _step(module, pipe, store, _image(raw))
    assert not store.has_current_measurements("Image", key)
    assert store.get_current_image_measurement(key) is None
    assert store.get_measurement("Image", key, 1) == previous
    assert store.get_current_image_measurement(key + "_Control") == 72.
    if ndim == 3:
        module.vol_seg.value = "Sato + ridge hysteresis"
    else:
        module.threshold_method.value = "Ridge hysteresis"
    _step(module, pipe, store, _image(raw))
    assert store.get_current_image_measurement(key) == previous
