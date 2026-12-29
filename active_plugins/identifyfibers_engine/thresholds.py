"""Shared Otsu threshold for finite intensity samples in 2D and 3D."""
import numpy as np
from skimage.filters import threshold_otsu as _otsu


def threshold_otsu(values):
    """Preserve the native result whenever the histogram can be constructed."""
    try:
        return _otsu(values)
    except ValueError as error:
        # NumPy can reject nearly uniform floating-point samples when
        # adjacent bin edges round to the same value. Other errors matter.
        if "Too many bins for data range" not in str(error):
            raise
        low, high = float(values.min()), float(values.max())
        if not (np.isfinite(low) and np.isfinite(high) and low < high):
            raise

    # Otsu's between-class variance changes by a common factor under a
    # positive affine transformation. Keep the bin count, use a unit span
    # for the histogram only, then return the threshold in signal units.
    relative = np.subtract(values, low, dtype=np.float64)
    relative /= high - low
    return low + (high - low) * _otsu(relative)
