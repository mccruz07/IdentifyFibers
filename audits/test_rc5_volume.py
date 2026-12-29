"""Intensity and field-of-view controls for sparse grayscale Z-stacks."""
import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume


def test_sparse_intensity_ratios_are_preserved_and_excluded_voxels_ignored():
    image = np.full((10, 80, 120), 12, np.uint16)
    # The dim shell alone occupies more than 0.5%, the core less than 0.5%.
    image[5, 36:45, 10:110] += 1
    image[5, 40, 10:110] = 112
    valid = np.ones(image.shape, bool)
    valid[0] = False
    image[0] = np.iinfo(image.dtype).max
    expected = np.zeros(image.shape, np.float32)
    expected[5, 36:45, 10:110] = 0.01
    expected[5, 40, 10:110] = 1
    np.testing.assert_array_equal(volume.normalize(image, valid), expected)
    np.testing.assert_array_equal(volume.normalize(image * 2.0 - 100, valid), expected)


@pytest.mark.parametrize("spacing", [(0.25, 0.25, 0.25), (0.8, 0.25, 0.25)])
def test_dark_padding_does_not_change_sparse_tube_response_or_geometry(spacing):
    line = np.zeros((31, 52, 97), np.float32)
    line[15, 26, 20:77] = 1
    image = ndi.gaussian_filter(line, 0.25 / np.asarray(spacing))
    cfg = volume.Settings3D(width_min=0.5, width_max=1, min_length=3)
    # Keep both edges beyond the filter support. Only dark occupancy changes.
    ref = volume.analyze_volume(image, spacing, cfg)
    wider = volume.analyze_volume(np.pad(image, 8), spacing, cfg)
    assert len(ref.fibers) == len(wider.fibers) == 1
    for field in ("enhanced", "labels", "centers"):
        np.testing.assert_array_equal(np.pad(getattr(ref, field), 8), getattr(wider, field))
    for measure in ("PathLength_um", "ApparentWidth_um", "Volume_um3", "IntensityIntegrated"):
        assert ref.fibers[0][measure] == wider.fibers[0][measure]


@pytest.mark.parametrize("masked", [True, False])
def test_flat_and_fully_masked_volumes_have_no_response(masked):
    image = np.full((7, 16, 16), 9.0)
    valid = np.full(image.shape, not masked)
    result = volume.analyze_volume(image, (0.7, 0.2, 0.2), mask=valid)
    assert not result.enhanced.any()
    assert not result.labels.any()
    assert not result.centers.any()
    assert not result.fibers


@pytest.mark.parametrize("axis", range(3))
def test_plane_gradient_cannot_generate_tubes_at_frame_edges(axis):
    # With variation along only one direction the Hessian has rank <= 1.
    # Padding with zeros used to introduce a second curvature at edges.
    field = np.indices((13, 26, 32), dtype=np.float32)[axis]
    valid = np.ones_like(field, bool)
    response = volume.tubeness(field, valid, np.array([.8, .25, .25]), volume.Settings3D())
    assert not response.any()


def test_missing_voxels_are_not_dark_signal():
    x = np.zeros((17, 45, 61), dtype=np.float32)
    x[8, 15, 10:50] = 1
    valid = np.ones(x.shape, bool)
    valid[:, 22:25, :] = False
    space = np.array([.8, .25, .25])
    settings = volume.Settings3D()
    ref = volume.tubeness(x, valid, space, settings)
    x[~valid] = 100.
    np.testing.assert_array_equal(ref, volume.tubeness(x, valid, space, settings))
    assert not ref[~valid].any()


@pytest.mark.parametrize("level", [0., .2])
def test_hysteresis_needs_connected_signal_not_just_proximity(level):
    z, y, x = np.indices((15, 47, 112))
    image = np.exp(-((z-7)**2+(y-16)**2)/2) * ((x>7)&(x<104))
    image *= np.where((x<37)|(x>70), 1., level)
    image += np.exp(-((z-7)**2+(y-36)**2)/2) * ((x>37)&(x<70)) * level
    cfg = volume.Settings3D(1, 4, 8, hysteresis=True)
    r = volume.analyze_volume(image, (1, 1, 1), cfg)
    assert not r.labels[7, 36, 50]
    assert len(r.fibers) == (1 if level else 2)
    assert bool(r.labels[7, 16, 50]) == bool(level)


@pytest.mark.parametrize('axis', range(3))
def test_parent_is_independent_of_the_reflection_crop_for_small_interior_rois(axis):
    a = np.zeros((31, 72, 78), np.float32)
    roi = np.zeros_like(a, bool)
    roi[6:25, 24:48, 20:60] = True
    a[8:11, 24:27, 20:60] = 1
    a, roi = a.swapaxes(axis, 0), roi.swapaxes(axis, 0)
    spacing = np.array([.8, .25, .25])
    cfg = volume.Settings3D(.5, 2, 3, hysteresis=True)
    ref = volume.analyze_volume(a, spacing, cfg, mask=roi)
    test = volume.analyze_volume(a, spacing, cfg, parents=roi*7)
    assert test.fibers
    for attr in ('labels', 'centers', 'enhanced'):
        np.testing.assert_array_equal(getattr(ref, attr), getattr(test, attr))


def test_sorted_component_traversal_matches_minimum_root_seeding():
    from identifyfibers_engine.volume_trace import _components
    rng = np.random.default_rng(19)
    for size in range(1, 101):
        graph = {i: set() for i in range(size)}
        for a, b in rng.integers(0, size, (size//2, 2)):
            graph[a].add(b)
            graph[b].add(a)
        pending = set(graph)
        expected = []
        while pending:
            root = min(pending)
            component, work = {root}, [root]
            while work:
                add = graph[work.pop()] - component
                component.update(add)
                work.extend(add)
            expected.append(component)
            pending -= component
        assert _components(iter(graph), graph) == expected
