"""Review of boundary settings, independent identity edits and donor intensity."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.special import ndtr
from skimage.draw import line

from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.identity10 import refine


@pytest.mark.parametrize("b", (0, 1), ids=("axial", "diagonal"))
def test_zero_deflection_accepts_exact_continuations_in_both_frames(b):
    y, x = np.indices((121, 121)) - 60
    u = (y - b*x) / np.hypot(1, b)
    v = (x + b*y) / np.hypot(1, b)
    raw = np.exp(-.5*(u/1.6)**2) + .72*np.exp(-.5*(v/1.55)**2)
    p = np.column_stack(line(60-42*b, 18, 60+42*b, 102))
    q = np.column_stack(line(102, 60-42*b, 18, 60+42*b))
    paths = [p[:41], p[44:], q[:41], q[44:]]
    cfg = FiberSettings(tracing_method='fire2d', refine_junctions=True, crossing_max_angle=0.)
    result = refine(paths, raw > .2, np.ones_like(raw, bool), raw, cfg)
    assert len(result) == 2
    for expected in (p, q):
        assert any(np.array_equal(expected, a) or np.array_equal(expected, a[::-1])
                   for a in result)


def interrupted(angle):
    y, x = np.indices((128, 128)) - 64
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    d, t = c*y - s*x, s*y + c*x
    return (.18 + np.exp(-.5*(d/1.2)**2)*np.where(abs(t) < 5, .12, 1.)*
            (abs(t) < 42.)).astype(np.float32)


@pytest.mark.parametrize("angle, method", [(32, "otsu"), (58, "otsu")])
def test_minimum_length_uses_observed_arms_without_subtractive_roundoff(angle, method):
    image = interrupted(angle)
    cfg = FiberSettings(tracing_method="fire2d", threshold_method=method)
    separate = analyze_fibers(image, settings=cfg)
    assert len(separate.fibers) == 2
    minimum = sum(f.centerline_length for f in separate.fibers)
    active = replace(cfg, bridge_gaps=True, minimum_length=minimum)
    accepted = analyze_fibers(image, settings=active)
    (f,) = accepted.fibers
    assert f.inferred_length > 0.
    assert f.observed_length == minimum
    assert f.centerline_length == pytest.approx(minimum + f.inferred_length)
    assert not analyze_fibers(image, settings=replace(
        active, minimum_length=np.nextafter(minimum, np.inf)
    )).fibers
    np.testing.assert_array_equal(accepted.label_image > 0, separate.label_image > 0)
    assert f.intensity_integrated == pytest.approx(image[accepted.label_image == 1].sum(dtype=float))
    assert ndi.label(accepted.label_image == 1, np.ones((3, 3)))[1] == 2


def test_all_reviews_preserve_offset_parent_and_intensity():
    """Exercise three independent identity operations in a single multi-ROI image."""
    from pathlib import Path
    import tifffile
    folder = Path(__file__).resolve().parents[1] / "examples" / "Checks" / "2D" / "input"
    tiles = [tifffile.imread(folder / name).astype(np.float32)/65535
             for name in ("Crossings.tif", "Neighbors.tif")]

    # Curved positive control from the gap challenge, shifted and scaled.
    y, x = np.indices((112, 128))
    c, s = np.cos(np.radians(19)), np.sin(np.radians(19))
    t, normal = (x-64)*c + (y-56)*s, (y-56)*c - (x-64)*s
    arc = np.exp(-.5*((normal - t*t/180)/1.35)**2)
    raw = arc * np.where(abs(t) < 4, .12, 1.) * (abs(t) < 44)
    raw += .18 + np.random.default_rng(15208).normal(0, .012, raw.shape)
    tiles.append(raw.astype(np.float32))

    shape = (max(a.shape[0] for a in tiles)+24, sum(a.shape[1]+25 for a in tiles)+10)
    image = np.zeros(shape, np.float32)
    labels = np.zeros(shape, int)
    left = 9
    for parent, patch in zip((7, 23, 91), tiles):
        h, w = patch.shape
        roi = np.s_[8:8+h, left:left+w]
        image[roi], labels[roi] = patch, parent
        left += w+25
    cfg = FiberSettings(tracing_method="fire2d", threshold_method="ridge + contact check",
                        pixel_size=.5, minimum_length=7.5, refine_junctions=True,
                        protect_valleys=True, bridge_gaps=True)
    test = analyze_fibers(image, labels=labels, settings=cfg)
    assert {f.parent_object for f in test.fibers if f.junction_refined} == {7}
    assert {f.parent_object for f in test.fibers if f.valley_refined} == {23}
    assert {f.parent_object for f in test.fibers if f.inferred_length > 0} == {91}
    assert not (test.label_image[labels == 0] > 0).any()
    assert not (test.label_image[~test.binary_mask] > 0).any()
    for index, f in enumerate(test.fibers, 1):
        mask = test.label_image == f.number
        assert index == f.number and mask.any()
        assert (labels[mask] == f.parent_object).all()
        assert (labels[tuple(f.coordinates.T)] == f.parent_object).all()
        length = np.linalg.norm(np.diff(f.coordinates,axis=0),axis=1).sum() * cfg.pixel_size
        assert f.observed_length + f.inferred_length == pytest.approx(length)
        assert f.intensity_integrated == pytest.approx(image[mask].sum(dtype=float))

@pytest.mark.parametrize('polarity', ['bright','dark'])
def test_longitudinal_broadening_cannot_prove_continuity(polarity):
    """Gaussian spreading along two collinear rays separated by 14 pixels."""
    y, x = np.indices((129, 129)) - 64
    blurred = ndtr((-7-x)/3.9) + ndtr((x-7)/3.9)
    strand = np.exp(-.5*(y/1.3)**2) * (abs(x)<48)
    image = (.1 + blurred*strand).astype(np.float32)
    if polarity == 'dark':
        image = 1.2 - image
    cfg = FiberSettings(tracing_method="fire2d", threshold_method="otsu", polarity=polarity)
    before = analyze_fibers(image, settings=cfg)
    after = analyze_fibers(image, settings=replace(cfg, bridge_gaps=True))
    assert len(before.fibers) == len(after.fibers) == 2
    assert all(f.inferred_length == 0. for f in after.fibers)
    np.testing.assert_array_equal(before.label_image, after.label_image)
