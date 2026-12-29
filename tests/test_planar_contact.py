"""Identity at a transient contact and guards for genuinely ambiguous scenes."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.special import ndtr

from identifyfibers_engine import FiberSettings, analyze_fibers, planar_contact


CONTACT = FiberSettings(threshold_method="ridge + contact check", tracing_method="fire2d")


def _example(case="contact"):
    """Two Gaussian tracks approach and separate again without crossing."""
    y, x = np.indices((80, 141))
    sigma = 1.3
    fall = np.exp(-.5 * ((x - 70) / 15.)**2)
    gap = 7. - 4. * fall
    if case == "cross":
        gap = (x - 70) / 8
    if case == "coincident":
        gap = 7 * (1 - fall)
    if case == "uniform":
        gap = np.full_like(gap, 7)
    left = 40. - gap / 2
    right = 40. + gap / 2
    ends = ndtr((x - 14) / sigma) * ndtr((126 - x) / sigma)

    def line(pos):
        return ends * np.exp(-.5 * ((y - pos) / sigma)**2)

    light = np.ones(x.shape)
    if case == "interruption":
        light[:, 65:76] = 0
    image = line(left) + .8 * line(right) * light
    if case == "clipped":
        image = image.clip(max=.5)
    # Model an upstream tracer that has split the lower emitter in two.
    s = np.arange(14, 127)
    a = np.column_stack((np.rint(left[0, s]), s)).astype(int)
    b = np.column_stack((np.rint(right[0, s]), s)).astype(int)
    tracks = [a, b[:44], b[-44:]]
    return image, image > .1, tracks


@pytest.mark.parametrize("dark,transpose", [(False, False), (True, True)])
def test_two_distinct_sources_keep_their_original_sides(dark, transpose):
    raw, mask, tracks = _example()
    if transpose:
        raw, mask, tracks = raw.T, mask.T, [p[:, ::-1] for p in tracks]
    cfg = replace(CONTACT, polarity="dark" if dark else "bright")
    im = 2 - raw if dark else raw
    paths = planar_contact.resolve(tracks, mask, cfg, im, np.ones_like(mask))
    assert len(paths) == 2
    for p in paths:
        assert mask[tuple(p.T)].all()
        assert np.all(np.max(np.abs(np.diff(p, axis=0)), axis=1) == 1)
        assert np.ptp(p[:, int(not transpose)]) >= 110
    sides = [p[:, int(transpose)] - 40 for p in paths]
    assert any(np.all(s > 0) for s in sides)
    assert any(np.all(s < 0) for s in sides)


@pytest.mark.parametrize("case", ["cross", "coincident", "uniform", "interruption", "clipped"])
def test_contact_correction_abstains_without_two_persistent_converging_sources(case):
    im, mask, tracks = _example(case)
    assert planar_contact.resolve(tracks, mask, CONTACT, im, np.ones_like(mask)) is None


def test_existing_identity_missing_support_and_third_track():
    im, mask, tracks = _example()
    region = np.ones_like(mask)
    pair = planar_contact.resolve(tracks, mask, CONTACT, im, region)
    assert planar_contact.resolve(pair, mask, CONTACT, im, region) is None
    assert planar_contact.resolve(tracks + [tracks[0][20:50]], mask, CONTACT, im, region) is None
    assert planar_contact.resolve(tracks[:-1], mask, CONTACT, im, region) is None
    assert planar_contact.resolve(tracks, mask, replace(CONTACT, crossing_max_angle=0), im, region) is None
    # A single blank column makes a new crossing path impossible even with
    # the same photometric evidence and ROI. Do not add a bridge.
    mask[:, 70] = False
    assert planar_contact.resolve(tracks, mask, CONTACT, im, region) is None


def test_spatial_grouping_and_offset_keep_unrelated_track():
    im, mask, tracks = _example()
    im[6, 6:95] = 1
    mask[6, 6:95] = True
    labels, count = ndi.label(mask, np.ones((3, 3)))
    assert count == 2
    unrelated = np.argwhere(labels == 1)
    old = labels.copy()
    output = planar_contact.refine_contacts([unrelated] + tracks, labels, im, np.ones_like(mask), CONTACT)
    assert len(output) == 3
    np.testing.assert_array_equal(unrelated, output[0])
    np.testing.assert_array_equal(old, labels)
    for p in output[1:]:
        assert (labels[tuple(p.T)] == 2).all()


def test_opt_in_raw_only(monkeypatch):
    im, mask, tracks = _example()
    calls = []
    initial = planar_contact.refine_contacts

    def watched(*args):
        calls.append(True)
        return initial(*args)

    monkeypatch.setattr(planar_contact, "refine_contacts", watched)
    analyze_fibers(im, settings=CONTACT, segmentation_mask=mask)
    analyze_fibers(im, settings=replace(CONTACT, threshold_method="ridge hysteresis"))
    analyze_fibers(im, settings=replace(CONTACT, reconstruct_crossings=False))
    assert not calls
    result = analyze_fibers(im, settings=CONTACT)
    assert calls
    assert len(result.fibers) == 2
    assert np.isclose(sum(f.intensity_integrated for f in result.fibers), im[result.label_image > 0].sum())
    for fiber in result.fibers:
        p = fiber.coordinates
        assert (result.label_image[tuple(p.T)] == fiber.number).all()
        assert np.ptp(p[:, 1]) >= 110
        assert (p[:, 0].min() > 40) or (p[:, 0].max() < 40)
