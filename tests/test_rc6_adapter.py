"""CellProfiler 4.2.8 regressions for measurement ownership and physical domains."""
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()

from cellprofiler_core.constants.measurement import COLTYPE_INTEGER
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.object import Objects, ObjectSet
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.setting import ValidationError
from cellprofiler_core.workspace import Workspace
from identifyfibers import IdentifyFibers
from identifyfibers_engine.volume_module import _relative_spacing


def add_module(pipeline, name):
    m = IdentifyFibers()
    m.set_module_num(len(pipeline.modules(False)) + 1)
    m.input_image.value = "Signal" + name
    m.output_objects.value = name
    m.use_fft.value = True
    for output in m._image_outputs():
        output.value += name
    m.show_window = False
    pipeline.add_module(m)
    return m


def test_planar_channels_preserve_image_parent_and_fft_measurements(tmp_path):
    pipeline = Pipeline()
    sets = ImageSetList()
    images = sets.get_image_set(0)
    objects = ObjectSet()
    tissue = Objects()
    labels = np.ones((100, 100), int)
    labels[50:] = 2
    tissue.segmented = labels
    objects.add_objects(tissue, "Tissue")
    store = Measurements(filename=str(tmp_path / "channels.h5"))
    try:
        store.add_image_measurement("Count_Tissue", 2)
        for i, name in enumerate(["Actin", "Collagen"]):
            m = add_module(pipeline, name)
            m.analysis_mode.value = m.MODE_OBJECTS
            m.input_objects.value = "Tissue"
            m.threshold_method.value = "CellProfiler binary image"
            m.binary_image.value = "Mask" + name
            mask = np.zeros(labels.shape, bool)
            if i == 0:
                mask[20:23, 10:90] = True
            else:
                mask[55:95, 40:43] = True
            images.add(m.input_image.value, Image(mask.astype(np.float32)))
            images.add(m.binary_image.value, Image(mask))
            if not i:
                original = m.get_measurement_columns(pipeline)

        first, second = pipeline.modules()
        assert original == first.get_measurement_columns(pipeline)
        registered = set()
        for m in pipeline.modules():
            m.validate_module(pipeline)
            m.run(Workspace(pipeline, m, images, objects, store, sets))
            for obj, key, dtype in m.get_measurement_columns(pipeline):
                assert (obj, key) not in registered
                registered.add((obj, key))
                cat, feature = key.split("_", 1)
                assert feature in m.get_measurements(pipeline, obj, cat)
                assert key in store.get_feature_names(obj)
                if key in ("Fiber_Isolated", "Fiber_ComponentPathCount",
                           "Fiber_TouchesAnalysisEdge", "FiberQC_ReferenceSkeletonPixels"):
                    assert dtype == COLTYPE_INTEGER

        for i, suffix in enumerate(["", "_Collagen"]):
            f = "FiberSummary_TotalCenterlineLength" + suffix
            expected = store.get_current_measurement(("Actin", "Collagen")[i], "Fiber_CenterlineLength")
            assert len(expected) == 1
            assert store.get_current_image_measurement(f) == pytest.approx(expected[0])
            np.testing.assert_allclose(store.get_current_measurement("Tissue", f),
                                       np.eye(2)[i] * expected[0])
            fft = "FiberFFT_Orientation" + suffix
            angle = store.get_current_image_measurement(fft)
            assert min(abs(angle - 90 * i), abs(180 - angle - 90 * i)) < 5
            assert np.isfinite(store.get_current_measurement("Tissue", fft)[i])
        assert (store.get_current_image_measurement("FiberQC_ReferenceSkeletonPixels") >
                store.get_current_image_measurement("FiberQC_ReferenceSkeletonPixels_Collagen"))
        current = second.get_measurement_columns(pipeline)
        first.enabled = False
        assert second.get_measurement_columns(pipeline) == current
    finally:
        store.close()


def test_mixed_dimensionality_does_not_reuse_summary_keys():
    pipeline = Pipeline()
    a = add_module(pipeline, "Projection")
    b = add_module(pipeline, "Fibers")
    b.workflow.value = b.VOLUME
    assert not set(a.get_measurement_columns(pipeline)) & set(b.get_measurement_columns(pipeline))
    assert "MeanStraightness_Fibers" in b.get_measurements(pipeline, "Image", "FiberSummary")
    assert a.get_measurements(pipeline, "Projection", "Parent") == []
    assert a.get_measurements(pipeline, a.input_objects.value, "Children") == []


def test_reused_object_and_hidden_image_outputs_are_rejected():
    pipeline = Pipeline()
    a = add_module(pipeline, "Actin")
    b = add_module(pipeline, "Collagen")
    b.output_objects.value = a.output_objects.value
    with pytest.raises(ValidationError, match="distinct output object"):
        b.validate_module(pipeline)
    b.output_objects.value = "Collagen"
    b.uncovered_image.value = a.uncovered_image.value
    with pytest.raises(ValidationError, match="already in use") as err:
        b.validate_module(pipeline)
    assert err.value.setting is b.show_advanced
    a.enabled = False
    b.validate_module(pipeline)


@pytest.mark.parametrize("spacing", [(2, 1), (np.nan, 1, 1), (1, 1, 0), (1, .5, 1)])
def test_custom_image_provider_must_obey_relative_spacing_contract(spacing):
    with pytest.raises(ValueError, match="relative spacing"):
        _relative_spacing(SimpleNamespace(spacing=spacing))


def test_binary_volume_mask_marks_analysis_edge_without_changing_calibration():
    pipeline = Pipeline()
    m = add_module(pipeline, "Fibers")
    m.workflow.value = m.VOLUME
    m.vol_seg.value = "CellProfiler binary volume"
    m.binary_image.value = "Binary"
    m.y_um.value = .25
    m.vol_length.value = 1.
    m.show_window = True
    sets = ImageSetList()
    images = sets.get_image_set(0)
    binary = np.zeros((9, 40, 50), bool)
    binary[4, 10, 5:45] = binary[4, 20, 10:40] = binary[4, 30, 8:38] = True
    source_mask = np.ones_like(binary)
    source_mask[:, 30, 35:] = False
    binary_mask = np.ones_like(binary)
    binary_mask[:, 10, :12] = False
    images.add(m.input_image.value, Image(binary.astype(np.float32), mask=source_mask,
                                          dimensions=3, spacing=(.8, .25, .25)))
    images.add("Binary", Image(binary, mask=binary_mask, dimensions=3, spacing=(3.2, 1, 1)))
    objects = ObjectSet()
    store = Measurements(mode="memory")
    try:
        w = Workspace(pipeline, m, images, objects, store, sets)
        m.run(w)
        valid = binary & source_mask & binary_mask
        np.testing.assert_array_equal(objects.get_objects("Fibers").segmented > 0, valid)
        np.testing.assert_array_equal(w.display_data.detection, valid)
        assert store.get_current_image_measurement("Fiber3D_VoxelSizeZ_um") == pytest.approx(.8)
        assert store.get_current_image_measurement("Fiber3D_VoxelSizeX_um") == pytest.approx(.25)
        def get(key):
            return store.get_current_measurement("Fibers", "Fiber3D_" + key)

        np.testing.assert_array_equal(get("TouchesImageEdge"), [0, 0, 0])
        np.testing.assert_array_equal(get("TouchesAnalysisEdge"), [1, 0, 1])
        assert get("IntensityIntegrated").sum() == valid.sum()
    finally:
        store.close()


@pytest.mark.parametrize("volume", [True, False])
@pytest.mark.parametrize("wrong_input", ["source", "binary"])
def test_broadcastable_mask_is_not_a_valid_analysis_domain(volume, wrong_input):
    pipeline = Pipeline()
    m = add_module(pipeline, "Fibers")
    m.binary_image.value = "Seg"
    m.threshold_method.value = "CellProfiler binary image"
    if volume:
        m.workflow.value = m.VOLUME
        m.vol_seg.value = "CellProfiler binary volume"
        m.y_um.value = .25
    binary = np.zeros((5, 24, 30) if volume else (24, 30), bool)
    sets = ImageSetList()
    images = sets.get_image_set(0)
    for label, key, data in (("source", m.input_image, binary.astype(np.float32)),
                             ("binary", m.binary_image, binary)):
        mask = np.ones_like(binary)
        if wrong_input == label:
            mask = mask[:1]
        images.add(key.value, Image(data, mask=mask, dimensions=binary.ndim))
    store = Measurements(mode="memory")
    try:
        with pytest.raises(ValueError, match="mask"):
            m.run(Workspace(pipeline, m, images, ObjectSet(), store, sets))
    finally:
        store.close()
