import numpy as np
from scipy import ndimage as ndi
from skimage.draw import line
from identifyfibers_engine.geometry import partition_regions, coverage_diagnostic, label_overlay


def a_fixture():
    markers = np.zeros((100, 90), np.int32)
    for number, vertices in enumerate([[(8, 45), (38, 40), (87, 12)],
                                      [(38, 44), (88, 73)], [(63, 28), (63, 59)]], 1):
        for start, end in zip(vertices, vertices[1:]):
            rr, cc = line(*start, *end)
            markers[rr, cc] = number
    mask = ndi.distance_transform_edt(markers == 0) <= 5
    image = np.exp(-ndi.distance_transform_edt(markers == 0)**2/15)*mask
    return mask, markers, image


def test_a_partition_preserves_all_seeds_and_counts_signal_once():
    mask, markers, image = a_fixture()
    result = partition_regions(mask, markers, image)
    assert np.array_equal(result[markers > 0], markers[markers > 0])
    assert np.array_equal(result > 0, mask)
    assert set(np.unique(result)) == {0, 1, 2, 3}
    assert np.isclose(sum(image[result == n].sum() for n in (1, 2, 3)), image[mask].sum())
    for n in (1, 2, 3):
        components, count = ndi.label(result == n, np.ones((3, 3)))
        # Exclusive allocation can split one fiber at another crossing marker.
        # Every piece must remain attached to its own centerline.
        for component in range(1, count+1):
            assert np.any((components == component) & (markers == n))


def test_flat_strip_is_nearest_full_line_not_centroid():
    mask = np.ones((30, 31), bool)
    seeds = np.zeros(mask.shape, int); seeds[:, 5] = 1; seeds[:, 25] = 2
    result = partition_regions(mask, seeds, np.ones(mask.shape))
    assert (result[:, :16] == 1).all()
    assert (result[:, 16:] == 2).all()
    swapped = np.where(seeds == 1, 2, np.where(seeds == 2, 1, 0))
    other = partition_regions(mask, swapped, np.ones(mask.shape))
    assert np.array_equal(result[:, :15], 3-other[:, :15])


def test_intensity_barrier_changes_ambiguous_boundary():
    mask = np.ones((11, 21), bool)
    seeds = np.zeros(mask.shape, int); seeds[:, 2] = 1; seeds[:, 18] = 2
    flat = partition_regions(mask, seeds, np.ones(mask.shape))
    intensity = np.zeros(mask.shape); intensity[:, :10] = 1
    guided = partition_regions(mask, seeds, intensity)
    assert (flat[:, 10] == 1).all() and (guided[:, 10] == 2).all()


def test_unseeded_components_and_background_stay_empty():
    mask = np.ones((20, 20), bool); mask[:, 9:11] = False
    seeds = np.zeros(mask.shape, int); seeds[10, 3] = 7
    result = partition_regions(mask, seeds, mask.astype(float))
    assert (result[:, :9] == 7).all() and not result[:, 9:].any()


def test_coverage_tolerance_and_empty_cases():
    reference = np.zeros((10, 10), bool); reference[5, 1:9] = True
    paths = np.zeros_like(reference); paths[5, 1:5] = True
    percent, uncovered = coverage_diagnostic(reference, paths)
    assert percent == 75. and uncovered.sum() == 2
    percent, uncovered = coverage_diagnostic(reference, np.zeros_like(paths))
    assert percent == 0. and np.array_equal(uncovered, reference)
    assert np.isnan(coverage_diagnostic(np.zeros_like(reference), paths)[0])


def test_colors_depend_on_id_not_present_subset():
    full = label_overlay(np.array([[0, 1, 2, 3, 77]]))
    subset = label_overlay(np.array([[0, 3, 77]]))
    assert np.array_equal(full[0, 3:], subset[0, 1:])
