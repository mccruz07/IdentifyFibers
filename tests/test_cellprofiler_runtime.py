"""Optional headless integration checks using the real CellProfiler 4 objects."""
import csv

import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import ABSOLUTE_FOLDER_NAME, set_headless
set_headless()
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.object import Objects, ObjectSet
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.workspace import Workspace

from identifyfibers import IdentifyFibers


@pytest.mark.parametrize("within_parents,export", [(False, False), (True, False), (True, True)])
def test_run_with_cellprofiler_measurement_store(within_parents, export, tmp_path):
    if export:
        exporter_module = pytest.importorskip("cellprofiler.modules.exporttospreadsheet")
    module = IdentifyFibers()
    module.input_image.value = "FibrousSignal"
    module.show_window = False
    image = np.zeros((72, 96), dtype=np.float32)
    image[20:23, 12:82] = 0.8
    image[50:53, 12:82] = 1
    images = ImageSetList()
    image_set = images.get_image_set(0)
    image_set.add("FibrousSignal", Image(image))
    objects = ObjectSet()
    if within_parents:
        parent_labels = np.ones(image.shape, dtype=np.int32)
        parent_labels[36:] = 2
        parents = Objects()
        parents.segmented = parent_labels
        objects.add_objects(parents, "Tissue")
        module.input_objects.value = "Tissue"
        module.analysis_mode.value = module.MODE_OBJECTS
        module.use_fft.value = True
    pipeline = Pipeline()
    pipeline.add_module(module)
    store = Measurements(filename=str(tmp_path / "measurements.h5"))
    try:
        if within_parents:
            # Normally recorded by the upstream module that creates Tissue.
            store.add_image_measurement("Count_Tissue", parents.count)
        workspace = Workspace(pipeline, module, image_set, objects, store, images)
        module.run(workspace)
        name = module.output_objects.value
        labels = objects.get_objects(name).segmented
        assert store.get_current_image_measurement("Count_" + name) == 2
        for idx, total in enumerate(store.get_current_measurement(name, "Fiber_IntensityIntegrated"), start=1):
            assert total == pytest.approx(image[labels == idx].sum())
        lengths = store.get_current_measurement(name, "Fiber_CenterlineLength")
        assert store.get_current_image_measurement("FiberSummary_TotalCenterlineLength") == pytest.approx(lengths.sum())
        if within_parents:
            np.testing.assert_allclose(store.get_current_measurement("Tissue", "FiberSummary_MeanCenterlineLength"), lengths)
            assert np.array_equal(store.get_current_measurement(name, "Parent_Tissue"), [1, 2])
            assert np.array_equal(store.get_current_measurement("Tissue", "Children_" + name + "_Count"), [1, 1])
            assert np.isfinite(store.get_current_measurement("Tissue", "FiberFFT_Orientation")).all()
            assert image_set.get_image(module.fft_report_name.value).pixel_data.shape[2] == 3
        if export:
            exporter = exporter_module.ExportToSpreadsheet()
            exporter.set_module_num(2)
            pipeline.add_module(exporter)
            exporter.directory.dir_choice = ABSOLUTE_FOLDER_NAME
            exporter.directory.custom_path = str(tmp_path)
            exporter.wants_everything.value = True
            exporter.wants_prefix.value = False
            exporter.delimiter.value = exporter_module.DELIMITER_COMMA
            exporter.post_run(Workspace(pipeline, exporter, image_set, objects, store, images))
            with (tmp_path / "Image.csv").open(newline="") as stream:
                summary = next(csv.DictReader(stream))
            assert float(summary["FiberSummary_TotalCenterlineLength"]) == pytest.approx(lengths.sum())
            with (tmp_path / "Tissue.csv").open(newline="") as stream:
                parents_csv = list(csv.DictReader(stream))
            np.testing.assert_allclose([float(r["FiberSummary_MeanCenterlineLength"]) for r in parents_csv], lengths)
            with (tmp_path / "Fibers.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            assert [int(row["Parent_Tissue"]) for row in rows] == [1, 2]
            assert np.allclose([float(row["Fiber_CenterlineLength"]) for row in rows],
                               store.get_current_measurement(name, "Fiber_CenterlineLength"))
    finally:
        store.close()
