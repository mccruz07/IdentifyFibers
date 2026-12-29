"""Private 2D workspaces for column-wise image filters."""

import numpy as np


_CACHE_LINE_BYTES = 64  # Storage pitch only, independent of image calibration.


def _line_workspace(shape, dtype):
    """Keep adjacent scan lines out of the same cache sets on wide images.

    At power-of-two pitches (for example 2048 doubles per row), reading
    one column at a time repeatedly evicts neighboring columns. Add one
    cache line to even cache-line pitches. The padding is outside the view:
    filters see exactly the original field, including its boundary.
    """
    rows, cols = shape
    elements = _CACHE_LINE_BYTES // np.dtype(dtype).itemsize
    if cols % (2 * elements) == 0:
        return np.empty((rows, cols + elements), dtype)[:, :cols]
    return np.empty(shape, dtype)


def _line_input(data):
    """Copy only if the existing row stride also needs padding."""
    if data.strides[0] % (2 * _CACHE_LINE_BYTES):
        return data
    work = _line_workspace(data.shape, data.dtype)
    work[...] = data
    return work


def _line_filter(func, data, *args, **kwargs):
    work = _line_workspace(data.shape, data.dtype)
    return func(_line_input(data), *args, output=work, **kwargs)
