"""Curvilinear pairs and alternative explanations for the transverse profile."""
from dataclasses import replace

import numpy as np
import pytest

from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.valleys10 import refine


CONFIG = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis",
                       protect_valleys=True)


def scene(bend=10., gap=4.5, case="pair"):
    y, x = np.indices((88, 128))
    t = x - 64
    center = 44 + bend * np.cos(t*np.pi/42.)
    sep = gap + .8 * np.sin(t*np.pi/34.)
    if case == "contact":
        sep = np.where(abs(t) <= 1, 0., sep)
    first = np.exp(-.5 * ((y - center + sep/2)/1.3)**2)
    second = np.exp(-.5 * ((y - center - sep/2)/1.3)**2)
    if case == "interrupted":
        second[abs(t) < 9] = 0.
    raw = first + second
    if case == "wide":
        raw = np.exp(-.5 * ((y - center)/3.)**2)
    if case == "plateau":
        raw = (abs(y - center) <= 4.).astype(float)
    if case == "saturated":
        raw = np.minimum(.6, np.exp(-.5 * ((y - center)/3.)**2))
    raw[abs(t) > 42] = 0.
    return raw.astype(np.float32), center[0]


@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("transpose", [False, True])
def test_two_bending_lanes_keep_the_foreground_and_photometry(dark, transpose):
    image, center = scene()
    cfg = replace(CONFIG, polarity="dark" if dark else "bright")
    a = 7. + (-3. if dark else 3.) * image
    if transpose:
        a = a.T
    original = a.copy()
    old = analyze_fibers(a, settings=replace(cfg, protect_valleys=False))
    out = analyze_fibers(a, settings=cfg)
    assert len(out.fibers) == 2
    np.testing.assert_array_equal(a, original)
    np.testing.assert_array_equal(old.binary_mask, out.binary_mask)
    np.testing.assert_array_equal(old.label_image > 0, out.label_image > 0)
    sides = []
    for f in out.fibers:
        path = f.coordinates
        assert f.valley_refined
        assert np.all(out.label_image[tuple(path.T)] == f.number)
        assert np.all(np.abs(np.diff(path, axis=0)).max(axis=1) == 1)
        y, x = (path[:, ::-1] if transpose else path).T
        assert x.min() <= 23 and x.max() >= 105
        sides.append(np.sign(y - center[x]))
        assert np.all(sides[-1] == sides[-1][0])
        assert f.intensity_integrated == pytest.approx(a[out.label_image == f.number].sum(dtype=float))
        assert 0 < f.assigned_width_mean <= f.width_mean
    assert sorted(v[0] for v in sides) == [-1, 1]


def proposal(image, center):
    x = np.arange(22, 107)
    track = np.column_stack((np.rint(center[x]).astype(int), x))
    mask = image > .1
    mask[tuple(track.T)] = True
    return [track], mask, np.ones_like(mask)


@pytest.mark.parametrize("case", ["wide", "plateau", "saturated", "contact", "interrupted"])
def test_one_bright_object_or_loss_of_pair_support_keeps_the_existing_path(case):
    a, center = scene(bend=0., case=case)
    tracks, mask, roi = proposal(a, center)
    saved = mask.copy()
    assert refine(tracks, mask, roi, a, CONFIG) is tracks
    np.testing.assert_array_equal(mask, saved)


def test_observation_excludes_missing_flank_and_other_parent():
    a, center = scene()
    tracks, mask, roi = proposal(a, center)
    new = refine(tracks, mask, roi, a, CONFIG)
    assert len(new) == 2
    assert refine(new, mask, roi, a, CONFIG) is new
    # One unobserved flank is not evidence for low brightness.
    y, x = int(center[64]) + 7, 64
    assert not mask[y, x]
    roi[y, x] = False
    assert refine(tracks, mask, roi, a, CONFIG) is tracks
    roi[y, x] = True
    a[y, x] = np.nan
    assert refine(tracks, mask, roi, a, CONFIG) is tracks


def test_simple_crossing_is_not_a_parallel_pair():
    y, x = np.indices((88, 128))
    t = x - 64
    image = sum(np.exp(-.5 * ((y - 44 + sign*.1*t)/1.3)**2) for sign in (-1, 1))
    image[abs(t) > 42] = 0.
    tracks, mask, roi = proposal(image, np.full(128, 44.))
    assert refine(tracks, mask, roi, image, CONFIG) is tracks


def test_impossible_range_and_external_mask():
    a, _ = scene()
    with pytest.raises(ValueError, match="Valley"):
        analyze_fibers(a, settings=replace(CONFIG, threshold_method="otsu"))
    with pytest.raises(ValueError, match="grayscale"):
        analyze_fibers(a, settings=CONFIG, segmentation_mask=a > .2)


@pytest.mark.parametrize("angle,bend,seed", [(16, 0, 496), (97, 9, 538)])
def test_fluctuations_on_a_noisy_clipped_single_band_are_not_two_lanes(angle, bend, seed):
    # A flat, bright emitter with shot noise can produce a convincing pair
    # of local peaks if the same rows both select and test the peak positions.
    from audits.synthetic.stress import emit

    t = np.linspace(-42., 42., 337)
    theta = np.deg2rad(angle)
    d = bend * np.cos(t * np.pi / 42.) - (4.8 + .8 * np.sin(t * np.pi / 34.)) / 2
    points = np.column_stack((t*np.sin(theta) + d*np.cos(theta),
                              t*np.cos(theta) - d*np.sin(theta))) + 64
    expected = .05 + emit(points, 6., 1 + .25*np.sin(t/12.), (np.arange(129),)*2)
    clipped = np.minimum(.6, expected)
    a = (np.random.default_rng(seed).poisson(clipped * 48) / 48).astype(np.float32)
    old = analyze_fibers(a, settings=replace(CONFIG, protect_valleys=False))
    result = analyze_fibers(a, settings=CONFIG)
    assert not any(f.valley_refined for f in result.fibers)
    np.testing.assert_array_equal(old.label_image, result.label_image)
