"""Regressions for exclusive regions and the distinct-pixel contact measure."""
import numpy as np
import pytest
from pathlib import Path
import tifffile
from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.core import _contrast_image
from identifyfibers_engine.planar_contact import shared_fractions

def test_shared_centers_not_self_revisits():
    a = np.array([(0, 0), (0, 1), (0, 0)])
    b = np.array([(0, 1), (1, 1)])
    empty = np.empty((0, 2), int)
    np.testing.assert_equal(shared_fractions([a, b, empty], (2, 3)), [.5, .5, 0.])
    np.testing.assert_equal(shared_fractions([a], (2, 3)), [0.])
    assert not len(shared_fractions([], (2, 3)))

def test_dark_no_invalid_sqrt():
    image = np.random.default_rng(7).random((171, 148)).astype('f')
    roi = np.ones_like(image, bool)
    roi[0] = False
    signal = _contrast_image(image, roi, FiberSettings(polarity='dark', threshold_method='ridge hysteresis'))
    assert np.isfinite(np.sqrt(signal)).all() and signal.max() <= 1.
    assert not signal[0].any()

@pytest.mark.parametrize('name,n_refit',[('Approach', 2), ('Coincident', 0), ('Interrupted', 0)])
def test_contact_keeps_support(name, n_refit):
    image = tifffile.imread(Path(__file__).resolve().parents[1] / 'examples' / 'Contact' / 'input' / (name + '.tif'))
    runs = [analyze_fibers(image.astype('f')/np.float32(65535), settings=FiberSettings(tracing_method='fire2d', threshold_method=t)) for t in ('ridge hysteresis', 'ridge + contact check')]
    base, candidate = runs
    assert len(base.fibers) == 3
    assert len(candidate.fibers) == (2 if n_refit else 3)
    np.testing.assert_equal(candidate.binary_mask, base.binary_mask)
    np.testing.assert_equal(candidate.label_image>0, base.label_image>0)
    assert sum(x.contact_refined for x in candidate.fibers) == n_refit
    if not n_refit:
        np.testing.assert_equal(candidate.label_image, base.label_image)
