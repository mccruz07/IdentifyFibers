"""CellProfiler output discovery, name safety and 3D display checks."""

from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.colors import Normalize

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()

from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.setting import ValidationError
from identifyfibers import IdentifyFibers
from identifyfibers_engine.geometry import label_overlay


@pytest.mark.parametrize("volume,binary,fft", [
    (False, False, False), (False, True, True),
    (True, False, True), (True, True, True),
])
def test_saveimages_sees_only_active_outputs_in_both_layouts(volume, binary, fft):
    SaveImages = pytest.importorskip("cellprofiler.modules.saveimages").SaveImages
    module = IdentifyFibers()
    module.set_module_num(1)
    module.skeleton_image.value = "TestPaths"
    module.use_fft.value = fft
    expected = {"TestPaths"}
    if volume:
        module.workflow.value = module.VOLUME
        if binary:
            module.vol_seg.value = "CellProfiler binary volume"
        else:
            expected.add("FiberEnhanced")
    else:
        if binary:
            module.threshold_method.value = "CellProfiler binary image"
        expected.update(["FiberEnhanced", "FiberUncoveredSkeleton"])
        if fft:
            expected.update(["FiberFFTDistribution", "FiberFFTReport"])
    pipeline = Pipeline()
    pipeline.add_module(module)
    save = SaveImages()
    save.set_module_num(2)
    pipeline.add_module(save)
    save.image_name.value = "TestPaths"
    for advanced in [False, True, False]:
        module.show_advanced.value = advanced
        choices = save.image_name.get_choices(pipeline)
        assert sorted(v[0] for v in choices) == sorted(expected)
        assert set(pipeline.get_provider_dictionary("imagegroup", save)) == expected
        save.image_name.test_valid(pipeline)
    module.enabled = False
    assert save.image_name.get_choices(pipeline) == []


def test_duplicate_name_when_hidden_identifies_the_advanced_switch():
    module = IdentifyFibers()
    module.enhanced_image.value = module.skeleton_image.value
    with pytest.raises(ValidationError, match="already in use") as err:
        module.validate_module(None)
    assert err.value.setting is module.show_advanced
    module.show_advanced.value = True
    with pytest.raises(ValidationError, match="already in use") as err:
        module.validate_module(None)
    assert err.value.setting is module.skeleton_image


def test_name_conflicts_only_consider_the_active_inputs_and_outputs():
    module = IdentifyFibers()
    module.input_image.value = "Signal"
    module.binary_image.value = module.skeleton_image.value
    module.fft_plot_name.value = module.skeleton_image.value
    module.use_fft.value = False
    module.validate_module(None)
    module.threshold_method.value = "CellProfiler binary image"
    with pytest.raises(ValidationError, match="already in use"):
        module.validate_module(None)
    module.workflow.value = module.VOLUME
    module.y_um.value = 0.25
    module.use_fft.value = True
    module.validate_module(None)
    module.vol_seg.value = "CellProfiler binary volume"
    with pytest.raises(ValidationError, match="already in use"):
        module.validate_module(None)
    module.binary_image.value = "Mask"
    module.enhanced_image.value = "Signal"  # not produced in binary volume mode
    module.validate_module(None)
    module.skeleton_image.value = "Signal"
    with pytest.raises(ValidationError, match="already in use"):
        module.validate_module(None)


def test_fiber_output_cannot_overwrite_its_parent():
    module = IdentifyFibers()
    module.input_objects.value = module.output_objects.value
    module.validate_module(None)
    module.analysis_mode.value = module.MODE_OBJECTS
    with pytest.raises(ValidationError, match="parent objects"):
        module.validate_module(None)


@pytest.mark.parametrize("count", [0, 1, 311])
def test_volume_colors_are_stable_for_object_ids_on_different_planes(count):
    module = IdentifyFibers()
    module.workflow.value = module.VOLUME
    labels = np.zeros((3, 4, 8), np.int32)
    labels[0, 1, 2] = min(1, count)
    labels[2, 1, 2] = count
    centers = labels.copy()
    centers[2] = 0  # deliberately test a different maximum
    data = SimpleNamespace(source=labels, detection=labels, labels=labels,
                           centers=centers, count=count,
                           volume_rows=[["Fiber count", str(count), "objects"]])

    class Figure:
        def set_subplots(self, shape, dimensions):
            assert shape == (3, 2) and dimensions == 3
            self.panels = {}

        def subplot_table(self, x, y, rows, col_labels, n_rows):
            assert (x, y, n_rows) == (2, 0, 2)
            assert col_labels == ["Full volume", "Value", "Unit"]
            self.rows = rows

        def subplot_imshow_grayscale(self, *args, **kwargs):
            return self

        def subplot_imshow(self, x, y, image, **kwargs):
            assert kwargs["sharexy"] is self
            assert kwargs["normalize"] is False
            assert kwargs["interpolation"] == "nearest"
            assert kwargs["vmax"] > kwargs["vmin"]
            norm = Normalize(kwargs["vmin"], kwargs["vmax"])
            self.panels[x, y] = kwargs["colormap"](norm(image))[..., :3]

    figure = Figure()
    module.display(SimpleNamespace(display_data=data), figure)
    assert figure.rows == data.volume_rows
    np.testing.assert_allclose(figure.panels[0, 1], np.stack([label_overlay(z) for z in labels]))
    np.testing.assert_allclose(figure.panels[1, 1], np.stack([label_overlay(z) for z in centers]))
