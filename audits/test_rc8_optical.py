"""Controls for short dim necks with overlapping point spread."""
import numpy as np
from scipy.special import ndtr

from identifyfibers_engine.volume_fade import _above_tails


def test_short_neck_requires_a_spatially_consistent_residual():
    x = np.arange(-8., 9.)
    curve = np.column_stack([x, np.zeros((len(x), 2))])
    radius = 2.
    sigma = 2 * radius / np.sqrt(8 * np.log(2))
    tips = ndtr((-3. - x)/sigma) + ndtr((x - 3.)/sigma)
    # Only one connected plateau above the optical tails is acceptable.
    def positive(y):
        return _above_tails(y, curve, 6, 10, 1., 1., .5, radius, .04)

    assert not positive(tips)
    assert not positive(tips + .3 * (x == 0))
    assert positive(tips + .15 * (np.abs(x) <= 2))
