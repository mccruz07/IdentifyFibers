"""Regression cases for independently masked regions and measurement validity."""
import numpy as np
import pytest
from skimage.draw import circle_perimeter

from identifyfibers_engine.core import FiberSettings, analyze_fibers, measure_neighbors
from identifyfibers_engine.volume import Settings3D, analyze_volume


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_parent_boundary_matches_identical_mask(axis):
    z, y, x = np.indices((17, 56, 56))
    roi = (z >= 3) & (z < 13) & (y > 4) & (y < 40) & (x > 2) & (x < 46)
    tube = np.exp(-((z - 3.)**2 + (y - 22.)**2) / 5) * ((x > 6) & (x < 44))
    tube = np.swapaxes(tube, 0, axis)
    roi = np.swapaxes(roi, 0, axis)
    cfg = Settings3D(1, 5, 4)
    reference = analyze_volume(tube, (1, 1, 1), cfg, mask=roi)
    actual = analyze_volume(tube, (1, 1, 1), cfg, parents=7 * roi)
    assert len(reference.fibers) == len(actual.fibers) == 1
    np.testing.assert_array_equal(actual.enhanced, reference.enhanced)
    np.testing.assert_array_equal(actual.labels, reference.labels)
    np.testing.assert_array_equal(actual.centers, reference.centers)
    assert actual.fibers[0]["parent"] == 7


def test_balanced_loop_has_no_preferred_orientation():
    image = np.zeros((17, 56, 56), float)
    y, x = circle_perimeter(27, 27, 15)
    image[8, y, x] = 1
    fiber, = analyze_volume(image, (1, 1, 1), binary=image.astype(bool)).fibers
    assert np.isnan(fiber["Azimuth_deg"]) and np.isnan(fiber["Inclination_deg"])


def test_same_objects_can_be_measured_at_two_neighborhood_radii():
    image = np.zeros((70, 100))
    image[15:20, 10:80] = image[30:35, 10:80] = 1
    result = analyze_fibers(image, settings=FiberSettings(tracing_method="fire2d"))
    assert len(result.fibers) == 2
    measure_neighbors(result.fibers, 30)
    assert all(f.neighbor_alignment == 1 for f in result.fibers)
    measure_neighbors(result.fibers, 5)
    assert all(f.isolated and np.isnan(f.neighbor_alignment) for f in result.fibers)


def test_2d_external_mask_has_a_hard_exclusion_even_with_closing(tmp_path):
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
    m.input_image.value = "Signal"
    m.binary_image.value = "Seg"
    m.threshold_method.value = "CellProfiler binary image"
    binary = np.zeros((72, 90), bool)
    binary[31:38, 6:84] = True
    allowed = np.ones_like(binary)
    allowed[:, 45] = False
    images = ImageSetList()
    image_set = images.get_image_set(0)
    image_set.add("Signal", Image(binary.astype(float)))
    image_set.add("Seg", Image(binary, mask=allowed))
    objects = ObjectSet()
    pipeline = Pipeline()
    pipeline.add_module(m)
    store = Measurements(filename=str(tmp_path / "masked.h5"))
    try:
        m.run(Workspace(pipeline, m, image_set, objects, store, images))
        labels = objects.get_objects(m.output_objects.value).segmented
        assert not labels[~allowed].any()
        assert labels.max() == 2
        assert not image_set.get_image(m.skeleton_image.value).pixel_data[~allowed].any()
    finally:
        store.close()


@pytest.mark.parametrize("two_peaks", [False, True])
def test_early_and_late_duplicate_checks_agree_on_two_intensity_peaks(two_peaks):
    from scipy import ndimage as ndi
    from identifyfibers_engine.fire2d import _deduplicate
    from identifyfibers_engine.path_identity import _prepare_signal, resolve_shared_segments

    y, x = np.indices((60, 140))
    mask = (y > 19) & (y < 41) & (x > 4) & (x < 135)
    paths = [np.column_stack((np.full(110, row), np.arange(15, 125))) for row in (28, 32)]
    if two_peaks:
        image = np.exp(-.5*((y-28)/.8)**2) + np.exp(-.5*((y-32)/.8)**2)
    else:
        image = np.exp(-.5*((y-30)/4.)**2)
    signal = _prepare_signal(image, mask)
    distance = ndi.distance_transform_edt(mask)
    early = _deduplicate(paths, distance, mask, signal=signal)
    late, _ = resolve_shared_segments(paths, distance, mask, 15, image)
    expected = 2 if two_peaks else 1
    assert len(early) == len(late) == expected


def test_signal_outside_parent_cannot_change_the_valley_test():
    from identifyfibers_engine.path_identity import _prepare_signal
    image = np.indices((50, 64))[1].astype(float)
    roi = image < 40
    before = _prepare_signal(image, roi, roi)
    image[~roi] = 1e6
    after = _prepare_signal(image, roi, roi)
    np.testing.assert_array_equal(before[roi], after[roi])


def test_invalid_fft_range_is_caught_before_running():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.setting import ValidationError
    from identifyfibers import IdentifyFibers
    module = IdentifyFibers()
    module.use_fft.value = True
    module.fft_low.value = module.fft_high.value
    with pytest.raises(ValidationError, match="FFT"):
        module.validate_module(None)
