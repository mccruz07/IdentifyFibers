"""Exactness of the disputed-component shortcut and low-memory 2D FFT."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine.geometry import (
    centerline_direction_tensor, partition_competition, partition_regions,
)
from identifyfibers_engine.fft_orientation import _spectrum, _power_orientation


def path(y, x):
    return SimpleNamespace(coordinates=np.column_stack((y, x)))


def test_tiled_tangents_preserve_ties_near_edges_and_overlapping_paths():
    shape = (401, 460)
    target = np.zeros(shape, bool)
    target[0:255, 185:212] = True
    target[381:, 185:400] = True
    y = np.arange(0, shape[0])
    x = np.arange(160, shape[1])
    fibers = [path(y, y*0+185), path(y, y*0+199), path(x*0+385, x),
              path(y, y*0+185), path(y, y//3+180)]
    expected = centerline_direction_tensor(fibers, shape)
    actual = centerline_direction_tensor(fibers, shape, target=target)
    for old, new in zip(expected, actual):
        assert old[target].tobytes() == new[target].tobytes()


def test_tangent_search_does_not_cut_off_at_tile_boundary():
    shape = (487, 413)
    target = np.zeros(shape, bool)
    target[-1, -1] = True
    yy, yx, xx = centerline_direction_tensor(
        [path([0, 1, 2], [0, 0, 0])], shape, target=target)
    assert (yy[-1, -1], yx[-1, -1], xx[-1, -1]) == (1., 0., 0.)


@pytest.mark.parametrize("weight", [0., 1.])
def test_partition_preserves_global_percentiles_and_markerless_components(weight):
    shape = (370, 435)
    mask = np.zeros(shape, bool)
    mask[30:258, 90:195] = True
    mask[20:258, 196:406] = True
    mask[300:, 300:] = True
    components, n = ndi.label(mask, np.ones((3, 3)))
    assert n == 3
    rng = np.random.default_rng(4)
    y = np.arange(40, 250)
    fibers = [path(y, y*0+183), path(y, y*0+194), path(y, y*0+196)]
    markers = np.zeros(shape, np.int32)
    for k, fiber in enumerate(fibers, 1):
        markers[tuple(fiber.coordinates.T)] = k
    single, disputed = components[40, 196], components[40, 180]
    lookup = np.zeros(n+1, np.int32)
    groups = np.zeros(n+1, np.int32)
    lookup[single], groups[single] = 3, 1
    lookup[disputed], groups[disputed] = 2, 2
    intensity = rng.normal(size=shape)
    intensity[components == single] *= 30
    intensity[55, 187] = np.nan
    expected = partition_regions(lookup[components] > 0, markers, intensity,
                                 centerline_direction_tensor(fibers, shape), weight)
    actual = partition_competition(components, lookup, groups, fibers, markers,
                                   intensity, weight)
    assert expected.tobytes() == actual.tobytes()
    assert np.all(actual[components == single] == 3)
    assert not actual[-1, -1]


@pytest.mark.parametrize("masked", [False, True])
def test_fft_matches_full_window_reference_and_does_not_modify_input(masked):
    rng = np.random.default_rng(27)
    image = np.asfortranarray(rng.normal(size=(137, 151)))
    original = image.copy()
    region = np.ones_like(image, bool)
    if masked:
        region[6:125:4, 10:125:3] = False
    values = image[region]
    relative = values - values[0]
    relative /= np.max(np.abs(relative))
    centered = np.zeros(image.shape, dtype=float)
    centered[region] = relative - relative.mean()
    window = np.outer(np.hanning(image.shape[0]), np.hanning(image.shape[1]))
    ref = np.abs(np.fft.fft2(centered*window))**2
    power = _spectrum(image, region)
    assert ref.tobytes() == power.tobytes()
    fy = np.fft.fftfreq(image.shape[0])[:, None]
    fx = np.fft.fftfreq(image.shape[1])[None, :]
    radius = np.hypot(fy, fx)
    use = (radius > 0) & (radius <= .5)
    weights = np.where(use, ref, 0.)
    total = float(weights.sum())
    angle = np.arctan2(fy, fx) + np.pi / 2
    c = float(np.sum(weights * np.cos(2*angle)) / total)
    s = float(np.sum(weights * np.sin(2*angle)) / total)
    bins, _ = np.histogram((np.degrees(angle) % 180)[use], bins=36,
                           range=(0, 180), weights=weights[use])
    orientation, alignment, (_, histogram) = _power_orientation(power, 0., .5, True)
    assert orientation == (np.degrees(np.arctan2(s, c))/2) % 180
    assert alignment == np.hypot(c, s)
    assert histogram.tobytes() == (bins/total).tobytes()
    assert ref.tobytes() == power.tobytes()
    assert image.tobytes() == original.tobytes()
