"""Independent grid-center oracle and analytic cases for network measurements."""

import numpy as np
import pytest

from identifyfibers_engine import network11
from identifyfibers_engine.network11 import network_metrics


def _brute(labels, domain, parents, steps):
    """Enumerate all centers, including an exterior shell, in integer units."""
    owners = np.ones_like(labels) if parents is None else parents.copy()
    if domain is not None:
        owners[~domain] = 0
    owners = np.pad(owners, 1)
    accepted = np.pad(labels > 0, 1) & (owners > 0)
    background = np.argwhere((owners > 0) & ~accepted)
    distances = []
    for point in background:
        same = owners == owners[tuple(point)]
        fiber = np.argwhere(accepted & same)
        if not len(fiber):
            continue
        outside = np.argwhere(~same)
        near = np.sum(((fiber - point) * steps) ** 2, axis=1).min()
        bound = np.sum(((outside - point) * steps) ** 2, axis=1).min()
        if near < bound:
            distances.append(np.sqrt(near))
    return (accepted.sum() / np.count_nonzero(owners),
            len(distances) / len(background),
            np.mean(distances) if distances else np.nan)


@pytest.mark.parametrize("steps", [(1, 1), (1, 1, 1), (17, 3, 4), (3, 2, 1)])
@pytest.mark.parametrize("masked,grouped", [(False, False), (True, False),
                                            (False, True), (True, True)])
def test_enumerated_oracle_with_holes_touching_parents_and_sparse_ids(steps, masked, grouped):
    shape = (9, 15) if len(steps) == 2 else (5, 9, 15)
    rng = np.random.default_rng(691)
    labels = rng.integers(0, 10, shape, dtype=np.int32)
    labels[labels < 8] = 0
    domain = rng.random(shape) > .12 if masked else None
    parents = None
    if grouped:
        parents = np.full(shape, 2 ** 63 + 3, np.uint64)
        parents[..., :7] = 2 ** 63 + 5
        parents[..., 4, 9] = 2 ** 63 + 5  # disconnected island of the first region
        parents[..., 1:4, 1] = 0
        parents[..., -3:, -3:] = 11
        labels[..., -3:, -3:] = 0  # this parent's background still counts
    occ, fraction, dist = _brute(labels, domain, parents, steps)
    for a in (labels, parents, domain):
        if a is not None:
            a.flags.writeable = False
    actual = network_metrics(labels, domain, parents, np.asarray(steps) / 10)
    np.testing.assert_allclose(actual, (occ, fraction, dist / 10), rtol=1e-13)
    assert all(isinstance(x, float) for x in actual)


def test_distance_to_accepted_region_and_ties_at_all_four_faces():
    labels = np.zeros((9, 11), int)
    labels[:, 4:7] = 1
    # Seven samples per side at d=1 and five per side at d=2. At x=1,9
    # d=3 loses to an exterior center. Rows at distance exactly d also lose.
    assert network_metrics(labels) == pytest.approx((27 / 99, 24 / 72, 34 / 24))


def test_axial_calibration_changes_censoring_at_stack_faces():
    labels = np.zeros((3, 9, 11), int)
    labels[..., 5] = 14
    fine = network_metrics(labels, spacing=(.25, .25, .25))
    coarse = network_metrics(labels, spacing=(.75, .25, .25))
    assert fine == pytest.approx((1 / 11, 14 / 270, .25))
    assert coarse == pytest.approx((1 / 11, 72 / 270, .25 * 34 / 24))


def test_equal_distances_on_distinct_axes_are_censored_after_unit_conversion():
    labels = np.zeros((5, 7, 7), int)
    labels[..., 3] = 7
    # 3 * 0.1 is slightly larger than 0.3 in binary floating point.
    for pitch in [(1, 1, 3), (.1, .1, .3)]:
        np.testing.assert_equal(network_metrics(labels, spacing=pitch), (1 / 7, 0., np.nan))


def test_one_void_center_next_to_excluded_mask_or_another_positive_parent():
    labels = np.ones((5, 5), int)
    labels[2, 2] = 0
    mask = np.ones_like(labels, bool)
    mask[2, 1] = False
    assert network_metrics(labels) == (24 / 25, 1., 1.)
    np.testing.assert_equal(network_metrics(labels, mask), (23 / 24, 0., np.nan))
    np.testing.assert_equal(network_metrics(labels, parents=mask.astype(int) + 1),
                            (24 / 25, 0., np.nan))


def test_empty_denominators_and_no_accepted_fiber_inside_domain():
    full = np.ones((7, 11), bool)
    empty = ~full
    np.testing.assert_equal(network_metrics(full), (1., np.nan, np.nan))
    np.testing.assert_equal(network_metrics(empty), (0., 0., np.nan))
    np.testing.assert_equal(network_metrics(full, empty), (np.nan,) * 3)
    np.testing.assert_equal(network_metrics(full, parents=empty.astype(int)), (np.nan,) * 3)
    half = full.copy()
    half[:, :6] = False
    np.testing.assert_equal(network_metrics(half, ~half), (0., 0., np.nan))
    np.testing.assert_equal(network_metrics(half, parents=(~half).astype(int)), (0., 0., np.nan))


def test_invariance_to_relabeling_and_strips_on_noncontiguous_input(monkeypatch):
    labels = np.zeros((7, 19, 31), np.int32)
    labels[:, 2:12, 5:7] = 1
    labels[4, :, 17:19] = 2
    parents = np.ones_like(labels)
    parents[:, :, 12:] = 3
    parents[:, 2, 8] = 0
    valid = labels >= 0
    valid[2, 7, 28] = False
    pitch = np.array([1.3, .25, .4])
    reference = network_metrics(labels, valid, parents, pitch)
    assert 0 < reference[1] < 1
    monkeypatch.setattr(network11, "_STRIP_SAMPLES", 1)
    changed = np.choose(labels, [0, 48, 3])
    owners = np.choose(parents, [0, 5, 0, 2])
    assert network_metrics(changed, valid, owners, pitch) == pytest.approx(reference)
    assert network_metrics(changed.T, valid.T, owners.T, pitch[::-1]) == pytest.approx(reference)
    assert network_metrics(labels > 0, valid, parents, pitch * 4) == pytest.approx(
        (reference[0], reference[1], reference[2] * 4)
    )


def test_many_parents_transform_only_local_boxes(monkeypatch):
    parents = np.arange(1, 65).reshape(8, 8).repeat(9, axis=0).repeat(11, axis=1)
    labels = np.zeros_like(parents)
    labels[:, 5::11] = 2
    original = network11.ndi.distance_transform_edt
    shapes = []

    def measure(mask, **kwargs):
        shapes.append(mask.shape)
        return original(mask, **kwargs)

    monkeypatch.setattr(network11.ndi, "distance_transform_edt", measure)
    actual = network_metrics(labels, parents=parents)
    assert actual == pytest.approx((1 / 11, 24 / 90, 34 / 24))
    assert shapes == [(9, 11)] * 64


@pytest.mark.parametrize("kwargs", [
    dict(domain=np.zeros((2, 4))), dict(parents=np.ones((4, 2), int)),
    dict(parents=-np.ones((3, 4), int)), dict(parents=np.full((3, 4), 1.5)),
    dict(spacing=(1, 1, 1)), dict(spacing=(np.nan, 1)), dict(spacing=(0, 1)),
    dict(spacing=(1, -1)), dict(spacing=(1, np.inf)),
])
def test_reject_invalid_masks_parents_or_pitch_even_on_blank_image(kwargs):
    with pytest.raises(ValueError):
        network_metrics(np.zeros((3, 4), int), **kwargs)


@pytest.mark.parametrize("volume", [False, True])
def test_cellprofiler_exports_use_both_masks_finite_signal_and_parent_boundaries(tmp_path, volume):
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.object import Objects, ObjectSet
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.workspace import Workspace
    from identifyfibers import IdentifyFibers

    module = IdentifyFibers()
    module.set_module_num(1)
    module.analysis_mode.value = module.MODE_OBJECTS
    module.input_objects.value = "Regions"
    module.input_image.value = "Signal"
    module.binary_image.value = "Binary"
    module.measure_network.value = True
    steps = (3, 1, 1) if volume else (1, 1)
    scale = .25 if volume else 1.
    if volume:
        module.workflow.value = module.VOLUME
        module.y_um.value = scale
        module.vol_seg.value = "CellProfiler binary volume"
        module.vol_length.value = .75
    else:
        module.threshold_method.value = "CellProfiler binary image"
        module.minimum_length.value = 3
        module.minimum_area.value = 1
        module.closing_radius.value = 0

    fg = np.zeros((3, 9, 25) if volume else (9, 25), bool)
    plane = fg[1] if volume else fg
    plane[4, 1:11] = plane[4, 15:24] = True
    plane[1, 3] = True  # too short to contribute to occupancy
    raw = fg.astype(np.float32)
    raw[..., 3, 4] = np.nan
    signal_mask = np.ones_like(fg)
    signal_mask[..., 5, 8] = False
    binary_mask = np.ones_like(fg)
    binary_mask[..., 3, 20] = False
    parents = np.ones(fg.shape, np.int32)
    parents[..., 13:] = 2
    parents[..., 0] = 0

    sets = ImageSetList()
    images = sets.get_image_set(0)
    source = Image(raw, mask=signal_mask, dimensions=fg.ndim, spacing=steps)
    images.add("Signal", source)
    images.add("Binary", Image(fg, mask=binary_mask, dimensions=fg.ndim, spacing=steps))
    objects = ObjectSet()
    regions = Objects()
    regions.segmented = parents
    regions.parent_image = source
    objects.add_objects(regions, "Regions")
    pipeline = Pipeline()
    pipeline.add_module(module)
    measurements = Measurements(filename=str(tmp_path / "network.h5"))
    try:
        workspace = Workspace(pipeline, module, images, objects, measurements, sets)
        pipeline.run_module(module, workspace)
        labels = objects.get_objects(module.output_objects.value).segmented
        assert 0 < np.count_nonzero(labels) < np.count_nonzero(fg)
        domain = signal_mask & binary_mask & np.isfinite(raw)
        occ, fraction, dist = _brute(labels, domain, parents, steps)
        assert 0 < fraction < 1
        keys = ["OccupiedFraction", "UncensoredVoidFraction",
                "MeanVoidClearance_um" if volume else "MeanVoidClearance_px"]
        values = [measurements.get_current_image_measurement("FiberNetwork_" + k) for k in keys]
        assert values == pytest.approx([occ, fraction, dist * scale])
    finally:
        measurements.close()
