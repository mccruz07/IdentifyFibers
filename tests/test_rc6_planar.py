"""Boundary, noise and polarity controls for 2D fiber identity."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.acute import _tips
from identifyfibers_engine.fire2d import nucleate
from identifyfibers_engine.path_identity import _prepare_signal
from identifyfibers_engine.planar_pairs import _radiometric_support
from identifyfibers_engine.planar_ridges import recover


CFG = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")


def test_plateau_uses_full_global_pixel_coordinates():
    plateau = np.ones((80, 117), bool)
    dy, dx = 313, 719
    # Python integer arithmetic provides a platform-independent oracle.
    rank = np.array([[((y + dy)*73856093 ^ (x + dx)*19349663) % 997
                      for x in range(plateau.shape[1])] for y in range(plateau.shape[0])])
    expected = rank == ndi.maximum_filter(rank, size=9, mode="constant")
    actual = nucleate(plateau, plateau.astype(float), origin=(dy, dx))
    np.testing.assert_array_equal(actual, np.argwhere(expected))


def test_dark_peaks_guide_identity_and_keep_raw_measurements():
    y, x = np.indices((61, 121))
    profile = np.exp(-.5*((y-28)/.8)**2) + .7*np.exp(-.5*((y-32)/.8)**2)
    image = np.rint(255*profile*((x > 10) & (x < 111))).astype(np.uint8)
    dark = 255 - image
    original = dark.copy()
    mask = (y >= 26) & (y <= 34) & (x > 10) & (x < 111)
    signal = _prepare_signal(dark, mask, dark=True)
    assert _tips(mask, signal, range(11, 15), 1) == (12, 28, 32)
    bright = analyze_fibers(image, settings=CFG)
    inverted = analyze_fibers(dark, settings=replace(CFG, polarity="dark"))
    assert len(bright.fibers) == len(inverted.fibers) == 2
    np.testing.assert_array_equal(dark, original)
    np.testing.assert_array_equal(bright.label_image, inverted.label_image)
    for a, b in zip(bright.fibers, inverted.fibers):
        np.testing.assert_array_equal(a.coordinates, b.coordinates)
        region = inverted.label_image == b.number
        assert b.intensity_integrated == original[region].sum(dtype=float)


@pytest.mark.parametrize("dark", [False, True])
def test_thin_crossing_keeps_noise_guard(dark):
    # FWHM from three half-pixel samples. Reference fluctuations have
    # opposite signs on the two arms and leave their median unchanged.
    y, x = np.indices((61, 61))
    path = np.column_stack((np.full(51, 30), np.arange(5, 56)))
    full = np.exp(-.5*((y-30)/1.5)**2) + np.exp(-.5*((x-30)/.6)**2)
    cfg = replace(CFG, polarity="dark" if dark else "bright")

    def support(noise, drop):
        field = full + noise*np.sign(x-30)*(abs(x-30) > 4)
        field[30, 30] -= drop
        return _radiometric_support(2 - field if dark else field, np.ones_like(y, bool),
                                    path, path[:, ::-1], cfg)

    assert support(.05, 0.)
    assert support(0., .12)
    assert not support(.05, .12)
    assert not support(0., .3)


def test_real_flanks_can_resolve_pair_unavailable_flanks_cannot():
    y, x = np.indices((61, 121))
    signal = np.exp(-.5*((y-28)/1.6)**2) + .65*np.exp(-.5*((y-32)/1.1)**2)
    mask = (y >= 28) & (y <= 32) & (x >= 10) & (x <= 110)
    track = np.column_stack((np.full(101, 30), np.arange(10, 111)))
    evidence = dict(radius=1., smooth=signal, low=.5, foreground=mask,
                    signal=signal, bg=0., noise=.01)

    def result(region):
        domain = mask.copy()
        out, changed = recover([track], domain, mask.astype(float), region, CFG,
                               evidence, signal)
        np.testing.assert_array_equal(domain, mask)
        return out, changed

    paths, changed = result(np.ones_like(mask))
    assert changed and len(paths) == 2
    assert sorted(np.median(path[:, 0]) for path in paths) == [28, 32]
    paths, changed = result(mask)
    assert not changed and len(paths) == 1
    np.testing.assert_array_equal(paths[0], track)
