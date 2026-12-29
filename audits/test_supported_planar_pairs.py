"""Mechanism and invariants for registered shoulders and attenuated crossings."""

import numpy as np
import pytest

from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.planar_pairs import complete_crossing


CFG = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")


def _pair(amplitude):
    y, x = np.indices((96, 120))
    t = x - 60
    center = 48 + .12 * t + 1.5 * np.sin(t / 14.)
    image = np.exp(-.5 * ((y - center + 2) / 1.6)**2)
    image += amplitude * np.exp(-.5 * ((y - center - 2) / 1.1)**2)
    image[abs(t) > 37] = 0.
    rng = np.random.default_rng(927)
    return np.maximum(image + rng.normal(0., .02, image.shape), 0.).astype('f'), center


@pytest.mark.parametrize("amplitude", [1., .35, 0.])
def test_continuous_lanes_have_separate_ids_without_ghosts(amplitude):
    image, center = _pair(amplitude)
    r = analyze_fibers(image, settings=CFG)
    assert len(r.fibers) == (2 if amplitude else 1)
    signs = []
    for f in r.fibers:
        p = f.coordinates
        assert np.all(np.max(abs(np.diff(p, axis=0)), axis=1) == 1)
        assert np.ptp(p[:, 1]) >= 70
        assert np.all(r.label_image[tuple(p.T)] == f.number)
        offset = p[:, 0] - center[tuple(p.T)]
        assert np.all(offset < 0) or np.all(offset > 0)
        signs.append(np.sign(offset[0]))
    assert sorted(signs) == ([-1, 1] if amplitude else [-1])
    np.testing.assert_allclose(sum(f.intensity_integrated for f in r.fibers),
                               image[r.label_image > 0].sum(dtype=float))


def test_crossing_requires_four_endpoints_and_observed_support():
    mask = np.zeros((65, 65), bool)
    tracks = [np.column_stack((np.full(57, 32), np.arange(4, 61))),
              np.column_stack((np.arange(4, 28), np.full(24, 32))),
              np.column_stack((np.arange(37, 61), np.full(24, 32)))]
    for path in tracks:
        mask[tuple(path.T)] = True
    support = mask.copy()
    support[4:61, 32] = True
    y, x = np.indices(mask.shape)
    main = np.exp(-.5 * ((y - 32) / 1.3)**2)
    other = .3 * np.exp(-.5 * ((x - 32) / 1.3)**2)
    image = main + other
    roi = np.ones_like(mask)
    for order in (tracks, [tracks[2][::-1], tracks[0], tracks[1]]):
        recovered = complete_crossing(order, support, CFG, mask, image, roi)
        assert len(recovered) == 2
        assert sorted(len(p) for p in recovered) == [57, 57]
    assert complete_crossing(tracks[:2], support, CFG, mask, image, roi) is None
    hidden_gap = main + other * (abs(y - 32) > 2)
    assert complete_crossing(tracks, support, CFG, mask, hidden_gap, roi) is None
    support[30, 32] = False
    assert complete_crossing(tracks, support, CFG, mask, image, roi) is None


def test_roi_gaps_are_not_bridged():
    image, _ = _pair(.35)
    labels = np.ones(image.shape, np.int32)
    labels[:, 57:63] = 0
    labels[:, 63:] = 17
    result = analyze_fibers(image, labels=labels, settings=CFG)
    assert result.fibers
    assert not np.any(result.binary_mask[labels == 0])
    for f in result.fibers:
        assert np.all(labels[tuple(f.coordinates.T)] == f.parent_object)
