"""Regression tests for optional noisy-field mode. No downloads required."""

from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest
import tifffile

from identifyfibers_engine import FiberSettings, analyze_fibers, coherence

CFG = FiberSettings(tracing_method="fire2d", threshold_method="coherence hysteresis")
ROOT = Path(__file__).resolve().parents[1]


def bar():
    y, x = np.indices((128, 128))
    return (np.exp(-0.5 * ((y - 53) / 1.4) ** 2) * ((x >= 15) & (x < 113))).astype("f")


@pytest.mark.parametrize(
    "kind",
    ["zero", "full", "noise", "spot", "step", "all_nan", "one_row", "one_column"],
)
def test_no_paths(kind):
    a = bar()
    y, x = np.indices(a.shape)
    if kind == "zero":
        a.fill(0)
    if kind == "full":
        a.fill(1)
    if kind == "noise":
        a = np.random.default_rng(29).normal(size=a.shape)
    if kind == "spot":
        a = np.exp(-((y - 70) ** 2 + (x - 80) ** 2) / 25)
    if kind == "step":
        a = (y > 30).astype("f")
    if kind == "all_nan":
        a.fill(np.nan)
    if kind == "one_row":
        a = a[53:54]
    if kind == "one_column":
        a = a[:, 24:25]
    z = analyze_fibers(a, settings=CFG)
    assert not z.fibers and not z.label_image.any()
    assert np.isfinite(z.enhanced).all()


@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize("rotations", range(4))
def test_orientation_and_noise(flip, rotations):
    a = bar() + np.random.default_rng(4).normal(scale=0.08, size=(128, 128)).astype("f")
    a = np.rot90(a, rotations)
    if flip:
        a = a[:, ::-1]
    z = analyze_fibers(a, settings=CFG)
    assert len(z.fibers) == 1
    assert z.fibers[0].centerline_length > 85
    assert z.fibers[0].intensity_integrated == pytest.approx(
        a[z.label_image > 0].sum(dtype=float)
    )
    assert z.enhanced.min() >= 0 and z.enhanced.max() <= 1


def test_true_crossing_and_well_separated_bars():
    a = bar()
    for data in (a + a.T, a + np.roll(a, 17, axis=0)):
        z = analyze_fibers(data, settings=CFG)
        assert len(z.fibers) == 2
        assert np.array_equal(np.unique(z.label_image), [0, 1, 2])
        assert sum(f.intensity_integrated for f in z.fibers) == pytest.approx(
            data[z.label_image > 0].sum(dtype=float)
        )


def test_parent_labels_and_nonfinite_exclusions():
    a = bar() + np.roll(bar(), 17, axis=0)
    a[44, 45] = np.nan
    parents = np.zeros_like(a, dtype=int)
    parents[38:62, :] = 3
    parents[62:84, :] = 35
    a[parents == 0] = np.inf
    z = analyze_fibers(a, labels=parents, settings=CFG)
    assert sorted(f.parent_object for f in z.fibers) == [3, 35]
    assert not z.label_image[~np.isfinite(a)].any()
    for f in z.fibers:
        assert (parents[z.label_image == f.number] == f.parent_object).all()
    assert np.isfinite(z.enhanced).all()


def test_background_outside_roi_has_no_effect():
    m = np.zeros((128, 128), bool)
    m[25:81, 5:121] = True
    a = bar()
    x = analyze_fibers(a, mask=m, settings=CFG)
    a[~m] = 1e6
    y = analyze_fibers(a, mask=m, settings=CFG)
    assert x.fibers
    np.testing.assert_array_equal(x.enhanced, y.enhanced)
    np.testing.assert_array_equal(x.label_image, y.label_image)


def test_sustained_requires_valid_sides_and_rejects_one_bright_edge():
    a = bar()
    p = np.column_stack((np.full(77, 53), np.arange(22, 99)))
    m = np.ones_like(a, bool)
    assert coherence.contrast_support(p, a, m, 0, CFG)[0]
    m[55:] = False
    assert not coherence.contrast_support(p, a, m, 0, CFG)[0]
    m[:] = True
    a[54:] = 1
    assert not coherence.contrast_support(p, a, m, 0, CFG)[0]


def test_synthetic_dark_polarity_and_repeated_runs():
    a = bar()
    x = analyze_fibers(a, settings=CFG)
    y = analyze_fibers(1 - a, settings=replace(CFG, polarity="dark"))
    z = analyze_fibers(a.copy(), settings=CFG)
    assert len(x.fibers) == len(y.fibers) == 1
    np.testing.assert_array_equal(x.label_image, z.label_image)
    np.testing.assert_array_equal(x.fibers[0].coordinates, y.fibers[0].coordinates)


def test_external_segmentation_remains_authoritative():
    m = bar() > 0.6
    z = analyze_fibers(np.zeros_like(m, "f"), settings=CFG, segmentation_mask=m)
    assert len(z.fibers) == 1
    np.testing.assert_array_equal(z.label_image > 0, m)


def test_irm_dev_image_has_no_mask_input():
    folder = ROOT / "examples" / "IRM"
    a = tifffile.imread(folder / "input" / "IRM_000_inverted.tif")
    z = analyze_fibers(a, settings=CFG)
    assert len(z.fibers) == 71
    with np.load(folder / "IRM_000_reference.npz", allow_pickle=False) as archive:
        refs = archive["masks"]
    assert refs.shape == (65, 512, 512)
    ref = refs.any(0)
    seg = z.label_image > 0
    assert 2 * (seg & ref).sum() / (seg.sum() + ref.sum()) == pytest.approx(
        0.7536033914272257
    )
    assert sum(f.intensity_integrated for f in z.fibers) == pytest.approx(
        a[seg].sum(dtype=float)
    )


@pytest.mark.parametrize("min_length", [40, 80, 120])
def test_background_support_reaches_across_crop(min_length):
    # The broad scale can exceed the size of the Sato stencil.
    y, x = np.indices((240, 300))
    m = (y >= 55) & (y < 185) & (x >= 38) & (x < 250)
    a = (np.exp(-0.5 * (y - 81 - x / 8)**2) + x / 400).astype('f')
    cfg = replace(CFG, max_width=2, minimum_length=min_length)
    z = analyze_fibers(a, mask=m, settings=cfg)
    p = analyze_fibers(a, labels=m.astype(int), settings=cfg)
    assert p.fibers
    np.testing.assert_array_equal(z.enhanced, p.enhanced)
    np.testing.assert_array_equal(z.binary_mask, p.binary_mask)
    np.testing.assert_array_equal(z.label_image, p.label_image)


def test_incomplete_transverse_profiles_are_reported():
    y, x = np.indices((128, 128))
    m = (abs(y - 53) <= 2) | (x == 46)
    r = analyze_fibers(bar(), mask=m, settings=CFG)
    assert len(r.fibers) == 1
    f = r.fibers[0]
    assert f.flank_support_fraction == pytest.approx(1 / len(f.coordinates))
    assert analyze_fibers(bar(), settings=CFG).fibers[0].flank_support_fraction == 1
