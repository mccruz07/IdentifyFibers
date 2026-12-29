import numpy as np
from skimage.draw import line

from identifyfibers_engine.core import FiberSettings, analyze_fibers


def synthetic_line(shape=(128, 128), start=(20, 15), end=(100, 110), width=5):
    image = np.zeros(shape, dtype=np.float32)
    rr, cc = line(*start, *end)
    image[rr, cc] = 1.0
    from scipy import ndimage as ndi
    image = ndi.gaussian_filter(image, width / 3.0)
    image /= image.max()
    return image


def settings(**kwargs):
    defaults = dict(min_width=1, max_width=7, minimum_length=10, minimum_area=5)
    defaults.update(kwargs)
    return FiberSettings(**defaults)


def test_identifies_a_straight_fiber():
    result = analyze_fibers(synthetic_line(), settings=settings())
    assert len(result.fibers) >= 1
    longest = max(result.fibers, key=lambda f: f.length)
    assert longest.length > 100
    assert longest.straightness > 0.95
    assert 35 < longest.orientation < 55
    assert np.count_nonzero(result.label_image) > np.count_nonzero(result.skeleton)
    assert np.all(result.binary_mask[result.label_image > 0])
    assert set(np.unique(result.label_image)) == set(range(len(result.fibers) + 1))


def test_parent_objects_are_analyzed_separately():
    image = synthetic_line(start=(64, 10), end=(64, 118), width=4)
    labels = np.zeros(image.shape, dtype=np.int32)
    labels[:, :64] = 1
    labels[:, 64:] = 2
    result = analyze_fibers(image, labels=labels, settings=settings(minimum_length=8))
    parents = {fiber.parent_object for fiber in result.fibers}
    assert parents == {1, 2}
    for fiber in result.fibers:
        x = fiber.coordinates[:, 1]
        assert np.all(x < 64) if fiber.parent_object == 1 else np.all(x >= 64)
        assert np.all(labels[result.label_image == fiber.number] == fiber.parent_object)


def test_mask_limits_analysis():
    image = synthetic_line(start=(64, 5), end=(64, 122), width=4)
    mask = np.zeros(image.shape, bool)
    mask[:, :64] = True
    result = analyze_fibers(image, mask=mask, settings=settings(minimum_length=8))
    assert result.fibers
    assert all(np.all(f.coordinates[:, 1] < 64) for f in result.fibers)


def test_rejects_non_2d_images():
    try:
        analyze_fibers(np.zeros((10, 10, 3)), settings=settings())
    except ValueError as error:
        assert "two-dimensional" in str(error)
    else:
        raise AssertionError("Expected ValueError")


def test_reconstructs_two_fibers_through_a_crossing():
    image = np.zeros((129, 129), dtype=np.float32)
    for start, end in [((64, 10), (64, 118)), ((10, 64), (118, 64))]:
        rr, cc = line(*start, *end)
        image[rr, cc] = 1.0
    from scipy import ndimage as ndi
    image = ndi.gaussian_filter(image, 1.2)
    image /= image.max()
    result = analyze_fibers(
        image,
        settings=settings(
            minimum_length=20,
            reconstruct_crossings=True,
            crossing_search_radius=4,
            crossing_max_angle=25,
        ),
    )
    long_fibers = [fiber for fiber in result.fibers if fiber.length > 90]
    assert len(long_fibers) == 2
    orientations = sorted(f.orientation for f in long_fibers)
    assert orientations[0] < 5
    assert orientations[1] > 85


def test_li_and_object_intensities_match_labeled_pixels():
    image = synthetic_line()
    result = analyze_fibers(image, settings=settings(threshold_method="li"))
    assert result.fibers
    for fiber in result.fibers:
        values = image[result.label_image == fiber.number]
        assert values.size > 0
        assert np.isclose(fiber.intensity_mean, values.mean())
        assert np.isclose(fiber.intensity_integrated, values.sum(), rtol=1e-5)
        assert fiber.centerline_length > 0


def test_threshold_bounds_are_validated():
    import pytest
    with pytest.raises(ValueError):
        settings(threshold_lower=0.8, threshold_upper=0.2).validate()


def test_neighbors_use_centroids_and_parent_regions():
    from types import SimpleNamespace
    from identifyfibers_engine.core import measure_neighbors
    fibers = [SimpleNamespace(parent_object=p, center_y=y, center_x=x, orientation=a,
                              isolated=0, nearest_distance=np.nan, neighbor_alignment=np.nan)
              for p, y, x, a in [(1, 0, 0, 0), (1, 0, 3, 0), (1, 0, 10, 90), (2, 0, 0, 0)]]
    measure_neighbors(fibers, 4)
    assert fibers[0].nearest_distance == 3
    assert fibers[0].neighbor_alignment == 1
    assert [f.isolated for f in fibers] == [0, 0, 1, 1]
    assert np.isnan(fibers[3].nearest_distance)


def test_external_mask_is_used_and_restricted_to_parent():
    image = synthetic_line(start=(64, 10), end=(64, 118), width=4)
    binary = image > 0.15
    labels = np.zeros(image.shape, int)
    labels[:, :64] = 1
    result = analyze_fibers(image, labels=labels, segmentation_mask=binary,
                            settings=settings(minimum_length=8, closing_radius=0))
    assert result.fibers
    assert np.all(labels[result.label_image > 0] == 1)
    assert not np.any(result.label_image[~binary])



def test_reconstruction_starts_at_end_of_multi_segment_chain(monkeypatch):
    from identifyfibers_engine import core
    monkeypatch.setattr(core, '_junction_regions', lambda skeleton, radius: np.ones(skeleton.shape, dtype=int))
    paths = [np.array([[10, x] for x in range(10, 16)]),
             np.array([[10, x] for x in range(5, 11)]),
             np.array([[10, x] for x in range(15, 21)])]
    skeleton = np.zeros((30, 30), dtype=bool)
    skeleton[10, 5:21] = True
    result = core._merge_paths_at_crossings(paths, skeleton,
        FiberSettings(crossing_search_radius=2, crossing_max_angle=10, tangent_points=3))
    assert len(result) == 1
    assert set(result[0][:, 1]) == set(range(5, 21))


def test_pixel_corner_is_one_path_not_a_junction():
    from identifyfibers_engine import core
    skeleton = np.zeros((15, 15), bool)
    skeleton[5, 2:8] = True
    skeleton[5:11, 7] = True
    paths = core._trace_paths(skeleton)
    assert len(paths) == 1
    assert len(paths[0]) == skeleton.sum()
    assert not core._junction_regions(skeleton, 2).any()


def test_connector_follows_bend_and_rejects_background_gap():
    from identifyfibers_engine import core
    skeleton = np.zeros((20, 20), bool)
    skeleton[5, 3:9] = True
    skeleton[5:11, 8] = True
    route = core._skeleton_connector(np.array([5, 3]), np.array([10, 8]), skeleton, 6)
    assert route is not None
    assert np.all(skeleton[route[:, 0], route[:, 1]])
    skeleton[5, 6] = False
    assert core._skeleton_connector(np.array([5, 3]), np.array([10, 8]), skeleton, 6) is None


def test_two_successive_crossings_preserve_main_trajectory():
    image = np.zeros((129, 129), np.float32)
    image[64, 10:119] = 1
    image[15:114, 40] = 1
    image[15:114, 88] = 1
    from scipy.ndimage import gaussian_filter
    image = gaussian_filter(image, 1.2)
    image /= image.max()
    result = analyze_fibers(image, segmentation_mask=image > .15,
        settings=settings(minimum_length=20, closing_radius=0,
                          crossing_search_radius=4, crossing_max_angle=25))
    horizontal = [f for f in result.fibers if min(f.orientation, 180-f.orientation) < 5
                  and f.centerline_length > 100]
    assert len(horizontal) == 1
    for fiber in result.fibers:
        assert np.all(result.skeleton[fiber.coordinates[:, 0], fiber.coordinates[:, 1]])


def test_centerline_labels_use_accepted_paths_and_do_not_change_them():
    from identifyfibers_engine.core import centerline_labels
    from types import SimpleNamespace
    path1 = np.array([[2, 1], [2, 2], [2, 3]])
    path2 = np.array([[1, 2], [2, 2], [3, 2]])
    labels = centerline_labels([SimpleNamespace(number=1, coordinates=path1),
                               SimpleNamespace(number=2, coordinates=path2)], (5, 5))
    assert labels[2, 1] == 1 and labels[1, 2] == 2
    assert labels[2, 2] == 2 and np.count_nonzero(labels) == 5
    assert np.array_equal(path1, [[2, 1], [2, 2], [2, 3]])
    assert not centerline_labels([], (5, 5)).any()


def test_distance_guided_tracker_crossing_and_no_background():
    from identifyfibers_engine.core import _trace_distance_guided
    from scipy.ndimage import distance_transform_edt
    skeleton = np.zeros((61, 61), bool)
    skeleton[30, 5:56] = True
    skeleton[5:56, 30] = True
    paths = _trace_distance_guided(skeleton, distance_transform_edt(skeleton),
                                  FiberSettings(tracing_method='distance_guided', crossing_max_angle=45))
    assert any(p[:, 1].min() == 5 and p[:, 1].max() == 55 for p in paths)
    assert any(p[:, 0].min() == 5 and p[:, 0].max() == 55 for p in paths)
    assert all(skeleton[p[:, 0], p[:, 1]].all() for p in paths)


def test_distance_guided_empty():
    from identifyfibers_engine.core import _trace_distance_guided
    z = np.zeros((10, 10), bool)
    assert _trace_distance_guided(z, z.astype(float), FiberSettings(tracing_method='distance_guided')) == []
