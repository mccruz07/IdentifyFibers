from pathlib import Path
import csv
import numpy as np
import pytest
from tifffile import imread
from identifyfibers_engine.volume import analyze_volume, Settings3D

DEMO = Path(__file__).resolve().parents[1] / "demo"
SP = (0.8, 0.25, 0.25)
CFG = Settings3D(0.6, 1.5, 4.0)


def test_anisotropic_oblique_phantom_matches_designed_length():
    r = analyze_volume(imread(DEMO / "fiber_phantom.ome.tif"), SP, CFG)
    assert len(r.fibers) == 3
    f = max(r.fibers, key=lambda v: v["Inclination_deg"])
    expected = np.linalg.norm(np.array((16, 15, 78)) * SP)
    assert abs(f["PathLength_um"] / expected - 1) < 0.10
    assert f["Straightness"] > 0.90


def test_4_2_8_parent_binary_export_and_native_volume_outputs(tmp_path):
    pytest.importorskip("cellprofiler")
    from cellprofiler_core.preferences import set_headless, ABSOLUTE_FOLDER_NAME

    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.module import Module
    from cellprofiler_core.object import ObjectSet, Objects
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.workspace import Workspace
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler.modules.exporttospreadsheet import (
        ExportToSpreadsheet,
        DELIMITER_COMMA,
    )
    from identifyfibers import IdentifyFibers

    m = IdentifyFibers()
    m.workflow.value = m.VOLUME
    m.input_image.value = "Input"
    m.y_um.value = 0.25
    m.vol_length.value = 1.0
    m.analysis_mode.value = m.MODE_OBJECTS
    m.input_objects.value = "Tissue"
    m.vol_seg.value = "CellProfiler binary volume"
    m.binary_image.value = "Binary"
    m.show_window = True
    mask = np.zeros((10, 20, 48), bool)
    mask[4, 10, 3:45] = True
    signal = mask.astype(np.float32) * 0.5
    sets = ImageSetList()
    s = sets.get_image_set(0)
    src = Image(signal, dimensions=3, spacing=SP)
    s.add("Input", src)
    s.add("Binary", Image(mask, dimensions=3, parent_image=src))
    ps = Objects()
    parent = np.ones(mask.shape, int)
    parent[:, :, 22:] = 2
    ps.segmented = parent
    ps.parent_image = src
    objs = ObjectSet()
    objs.add_objects(ps, "Tissue")
    p = Pipeline()
    p.add_module(m)
    store = Measurements(filename=str(tmp_path / "r.h5"))
    try:
        store.add_image_measurement("Count_Tissue", 2)
        w = Workspace(p, m, s, objs, store, sets)
        m.run(w)
        assert store.get_current_image_measurement("Count_Fibers") == 2
        assert np.allclose(
            [store.get_current_image_measurement("Fiber3D_" + k) for k in m.SPACING], SP
        )
        assert np.array_equal(
            store.get_current_measurement("Tissue", "Children_Fibers_Count"), [1, 1]
        )
        assert store.get_current_image_measurement("FiberSummary_TotalVolume_um3") == pytest.approx(2.1)
        assert store.get_current_image_measurement("FiberSummary_TotalIntegratedIntensity") == pytest.approx(21.)
        assert store.get_current_measurement("Tissue", "FiberSummary_TotalVolume_um3") == pytest.approx([.95, 1.15])
        assert ["Total volume", "2.1", "µm³"] in w.display_data.volume_rows
        assert s.get_image(m.skeleton_image.value).dimensions == 3
        assert s.get_image(m.skeleton_image.value).pixel_data.shape == mask.shape
        assert np.array_equal(objs.get_objects("Fibers").segmented > 0, mask)
        assert w.display_data.labels.shape == w.display_data.centers.shape == mask.shape
        exp = ExportToSpreadsheet()
        exp.set_module_num(2)
        p.add_module(exp)
        exp.directory.dir_choice = ABSOLUTE_FOLDER_NAME
        exp.directory.custom_path = str(tmp_path)
        exp.wants_prefix.value = False
        exp.wants_everything.value = True
        exp.delimiter.value = DELIMITER_COMMA
        exp.post_run(Workspace(p, exp, s, objs, store, sets))
        with (tmp_path / "Fibers.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        assert [int(row["Parent_Tissue"]) for row in rows] == [1, 2]
        assert [float(row["Fiber3D_Volume_um3"]) for row in rows] == pytest.approx(
            [19 * 0.05, 23 * 0.05]
        )
        assert [int(float(row["Location_Center_Z"])) for row in rows] == [4, 4]
        with (tmp_path / "Tissue.csv").open() as stream:
            parents = list(csv.DictReader(stream))
        assert [float(r["FiberSummary_TotalVolume_um3"]) for r in parents] == pytest.approx([.95, 1.15])
        with (tmp_path / "Image.csv").open() as stream:
            image = next(csv.DictReader(stream))
        assert float(image["FiberSummary_TotalVolume_um3"]) == pytest.approx(2.1)
        for obj, feature, _ in m.get_measurement_columns(p):
            assert feature in store.get_feature_names(obj)
    finally:
        store.close()


def test_2d_settings_round_trip_from_revision14():
    pytest.importorskip("cellprofiler_core")
    from identifyfibers_engine.cellprofiler_module import IdentifyFibers as Original
    from identifyfibers import IdentifyFibers

    old = Original()
    old.threshold_correction.value = 0.91
    values = [s.value_text for s in old.settings()]
    m = IdentifyFibers()
    converted, revision = m.upgrade_settings(values, 14, m.module_name)
    assert (
        revision == 19
        and converted[: len(values)] == values
        and len(converted) == len(m.settings())
    )
    assert converted[len(values)] == "2D image"
    assert converted[-6:] == ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    m.set_settings_from_values(values, 14, m.module_name)
    assert old.get_measurement_columns(None) == m.get_measurement_columns(None)


def test_single_plane_error_identifies_wrong_input_mode():
    with pytest.raises(ValueError, match="two Z planes"):
        analyze_volume(np.ones((1, 9, 9)), SP)
