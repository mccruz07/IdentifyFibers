"""Two IdentifyFibers instances must coexist in one CellProfiler image cycle."""

import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless

set_headless()
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.object import Objects, ObjectSet
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.workspace import Workspace

from identifyfibers import IdentifyFibers
from identifyfibers_engine.volume_summary import SUMMARY_KEYS


def test_two_volumes_preserve_image_and_parent_summaries_and_calibration():
    pipeline = Pipeline()
    image_sets = ImageSetList()
    images = image_sets.get_image_set(0)
    objects = ObjectSet()
    tissue = Objects()
    labels = np.ones((7, 20, 35), np.int32)
    labels[:, 10:] = 2
    tissue.segmented = labels
    objects.add_objects(tissue, "Tissue")

    # Different calibrations expose overwrites even if both images have one fiber.
    for i, name in enumerate(("FibersA", "FibersB")):
        module = IdentifyFibers()
        module.set_module_num(i + 1)
        module.workflow.value = module.VOLUME
        module.analysis_mode.value = module.MODE_OBJECTS
        module.input_objects.value = "Tissue"
        module.output_objects.value = name
        module.input_image.value = "Source" + name
        module.binary_image.value = "Mask" + name
        module.skeleton_image.value = "Skeleton" + name
        module.vol_seg.value = "CellProfiler binary volume"
        module.y_um.value = (1.0, 0.5)[i]
        module.vol_length.value = 0.0
        module.show_window = False
        mask = np.zeros(labels.shape, bool)
        mask[3, 4 + 10 * i, 1:11 + 10 * i] = True
        for key, data in ((module.input_image, mask.astype(np.float32)), (module.binary_image, mask)):
            images.add(key.value, Image(data, dimensions=3, spacing=(3, 1, 2)))
        pipeline.add_module(module)

    store = Measurements(mode="memory")
    try:
        store.add_image_measurement("Count_Tissue", tissue.count)
        for module in pipeline.modules():
            module.validate_module(pipeline)
            module.run(Workspace(pipeline, module, images, objects, store, image_sets))

        # Read only after the second run, as ExportToSpreadsheet would.
        # The two straight lines span 9 and 19 steps along X, respectively.
        for i, module in enumerate(pipeline.modules()):
            name = module.output_objects.value
            length = (18.0, 19.0)[i]
            totals = [0.0, 0.0]
            totals[i] = length
            feature = "FiberSummary_TotalPathLength_um_" + name
            assert store.get_current_image_measurement(feature) == pytest.approx(length)
            np.testing.assert_allclose(store.get_current_measurement("Tissue", feature), totals)
            columns = {(obj, key) for obj, key, _ in module.get_measurement_columns(pipeline)}
            for obj in ("Image", "Tissue"):
                expected = {key + "_" + name for key in SUMMARY_KEYS}
                assert set(module.get_measurements(pipeline, obj, "FiberSummary")) == expected
                for key in expected:
                    assert (obj, "FiberSummary_" + key) in columns
                    assert "FiberSummary_" + key in store.get_feature_names(obj)

            # Keep legacy calibration names for the first 3D module only.
            suffix = "" if i == 0 else "_" + name
            spacing = ((3.0, 1.0, 2.0), (1.5, 0.5, 1.0))[i]
            for axis, size in zip("ZYX", spacing):
                key = f"VoxelSize{axis}_um{suffix}"
                assert key in module.get_measurements(pipeline, "Image", "Fiber3D")
                assert ("Image", "Fiber3D_" + key) in columns
                assert store.get_current_image_measurement("Fiber3D_" + key) == size
    finally:
        store.close()
