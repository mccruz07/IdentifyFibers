"""Check accepted planar fades against interrupted and parallel controls."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine.core import FiberSettings, analyze_fibers
from audits.synthetic import phantoms
from audits.synthetic import stress

CFG = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")


def specimen(case, seed):
    rng = np.random.default_rng([seed, 2, phantoms.CASES.index(case)])
    image, _, _, refs = phantoms.generate(2, case, rng)
    return image, refs


def measure(image, cfg=CFG, **kwargs):
    out = analyze_fibers(image, settings=cfg, **kwargs)
    for f in out.fibers:
        assert out.binary_mask[tuple(f.coordinates.T)].all()
        assert np.isclose(f.intensity_integrated, image[out.label_image == f.number].sum(dtype=float))
    return out


@pytest.mark.parametrize("seed", [0, 1, 2, 8, 10, 61, 70])
@pytest.mark.parametrize("case", ["dim_curve", "complete_gap", "parallel"])
def test_planar_fade_and_alternatives(seed, case):
    image, refs = specimen(case, seed)
    out = measure(image)
    paths = [f.coordinates for f in out.fibers]
    score = phantoms.compare(refs, paths)
    if case == "complete_gap":
        # A complete erasure has a generating ID but no intensity support.
        assert len(paths) == 2 and score["paired"] == 0
    else:
        assert score["paired"] == len(refs) == len(paths)


@pytest.mark.parametrize("width", [4., 6., 8., 10., 12., 14.])
def test_planar_short_optical_interruption(monkeypatch, width):
    monkeypatch.setattr(stress, "DESIGNS", ((15., 1., 6., width, width),))
    image, _, refs, ghost = stress.generate(2, 0, "gap")
    paths = [f.coordinates for f in measure(image).fibers]
    score = stress.evaluate(refs, paths, ghost, True)
    assert score["paired"] == len(refs) == len(paths)
    assert not score["gap_link"]


def test_planar_fade_respects_mask_parents_and_external_segmentation():
    image, _ = specimen("dim_curve", 0)
    x = np.indices(image.shape)[1]
    roi = x != 40
    parents = np.where(x < 40, 17, 27)
    external = (image > 0.5) & roi
    for kwargs in (dict(mask=roi), dict(labels=parents), dict(segmentation_mask=external)):
        out = measure(image, **kwargs)
        assert len(out.fibers) >= 2
        for f in out.fibers:
            xy = f.coordinates[:, 1]
            assert (xy < 40).all() or (xy >= 40).all()
        if "labels" not in kwargs:
            assert not out.binary_mask[~roi].any()


def test_planar_fade_signal_scale_and_polarity():
    image, _ = specimen("dim_curve", 0)
    ref = measure(image)
    scaled = measure(8 * image)
    assert np.array_equal(ref.label_image, scaled.label_image)
    assert np.isclose(8 * ref.fibers[0].intensity_integrated, scaled.fibers[0].intensity_integrated)
    dark = measure(1 - image, replace(CFG, polarity="dark"))
    assert len(dark.fibers) == len(ref.fibers) == 1
    # Reversed contrast can select the adjacent center pixel on an even
    # ridge. Check pixel assignment and measured length independently.
    assert np.array_equal(dark.label_image, ref.label_image)
    assert np.isclose(dark.fibers[0].length, ref.fibers[0].length)


@pytest.mark.parametrize("turns", range(4))
def test_planar_segmented_corner_respects_join_angle(turns):
    """Two contacting tracks need a compatible direction even on bright pixels."""
    sample = np.zeros((100, 120))
    sample[50, 8:61] = 1
    sample[50:79, 60] = 1
    image = ndi.gaussian_filter(np.rot90(sample, turns), 1)
    out = measure(image)
    assert len(out.fibers) == 2
    # A permissive angle allows a single bent path on the same input.
    permissive = measure(image, replace(CFG, crossing_max_angle=90.))
    assert len(permissive.fibers) == 1


@pytest.mark.parametrize("attenuation", [1., .05])
def test_planar_independent_optical_gaps(attenuation):
    """One dim region cannot authorize a separate interruption on that line."""
    sample = np.zeros((96, 136))
    sample[48, 10:126] = 1
    sample[:, 38:58] *= attenuation
    sample[:, 88:92] = 0
    out = measure(ndi.gaussian_filter(sample, 1))
    spans = [(f.coordinates[:, 1].min(), f.coordinates[:, 1].max()) for f in out.fibers]
    assert any(lo < 88 for lo, hi in spans)
    assert any(hi >= 92 for lo, hi in spans)
    assert not any(lo < 88 and hi >= 92 for lo, hi in spans)
