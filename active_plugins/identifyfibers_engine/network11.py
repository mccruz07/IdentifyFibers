"""Image statistics of accepted fiber regions and the space between them."""

import math

import numpy as np
from scipy import ndimage as ndi

from .core import _parent_boxes


# Compute distances from the nearest-site indices in strips. SciPy's full
# distance output also builds dense coordinate and float64 displacement grids.
_STRIP_SAMPLES = 256_000


def _squared_edt(mask, spacing):
    """Yield squared distances to zero samples. The caller guarantees a zero."""
    nearest = ndi.distance_transform_edt(
        mask, sampling=spacing, return_distances=False, return_indices=True
    )
    axes = np.ogrid[tuple(slice(n) for n in mask.shape)]
    step = max(1, _STRIP_SAMPLES // math.prod(mask.shape[1:]))
    for start in range(0, len(mask), step):
        rows = slice(start, start + step)
        d2 = np.zeros(mask[rows].shape, dtype=float)
        delta = np.empty_like(d2)
        for i, axis in enumerate(axes):
            np.subtract(nearest[i, rows], axis if i else axis[rows], out=delta)
            delta *= spacing[i]
            delta *= delta
            d2 += delta
        yield rows, d2


def _clearance(occupied, valid, spacing):
    """Count eligible centers and sum their distances in one parent box."""
    if not occupied.any():
        return 0, 0.

    # A tight parent box has no samples of that parent beyond any face.
    # The first unobserved center is one grid step past the last sample.
    axes = np.ogrid[tuple(slice(n) for n in occupied.shape)]
    edge2 = [(np.minimum(a + 1, n - a) * h) ** 2
             for a, n, h in zip(axes, occupied.shape, spacing)]
    invalid2 = None
    if valid is not None and not valid.all():
        invalid2 = np.empty(valid.shape, dtype=float)
        for rows, d2 in _squared_edt(valid, spacing):
            invalid2[rows] = d2

    count, total = 0, 0.
    for rows, d2 in _squared_edt(~occupied, spacing):
        keep = d2 > 0
        # Censor ties, including roundoff in physically equal distances
        # expressed on different axes (e.g. 3 * 0.1 versus 1 * 0.3).
        limit = d2 * (1. + 8 * np.finfo(float).eps)
        if invalid2 is not None:
            keep &= limit < invalid2[rows]  # invalid centers have bound zero
        for i, edge in enumerate(edge2):
            keep &= limit < (edge if i else edge[rows])
        count += np.count_nonzero(keep)
        total += float(np.sqrt(d2[keep]).sum())
    return count, total


def network_metrics(labels, domain=None, parents=None, spacing=None):
    """Return occupied fraction, uncensored background fraction and mean distance.

    Positive labels mark accepted regions. The domain includes only unmasked
    centers with a positive parent, if parents are supplied. A background
    center contributes a distance only when the nearest accepted center in
    its parent is strictly closer than any masked, other-parent or exterior
    center. Distances are Euclidean in array-axis order (Y,X or Z,Y,X) with
    unit pitch by default. The mean pools centers across all parents. Each
    statistic with an empty denominator is NaN.
    """
    labels = np.asarray(labels)
    if labels.ndim not in (2, 3):
        raise ValueError("Expected a 2D or 3D label image.")
    if labels.dtype.kind not in "biu" or (labels.size and labels.min() < 0):
        raise ValueError("Fiber labels must be nonnegative integers.")
    if spacing is None:
        spacing = np.ones(labels.ndim)
    spacing = np.asarray(spacing, dtype=float)
    if spacing.shape != (labels.ndim,) or not np.isfinite(spacing).all() or min(spacing) <= 0:
        raise ValueError("Specify one positive finite spacing per axis.")

    valid = None
    if domain is not None:
        valid = np.asarray(domain, dtype=bool)
        if valid.shape != labels.shape:
            raise ValueError("The domain must match the label image.")
    if parents is not None:
        parents = np.asarray(parents)
        if parents.shape != labels.shape:
            raise ValueError("Parent objects must match the label image.")
        if parents.dtype.kind not in "biu" or (parents.size and parents.min() < 0):
            raise ValueError("Parent labels must be nonnegative integers.")
        inside = parents > 0
        if valid is not None:
            inside &= valid
        valid = inside

    size = labels.size if valid is None else np.count_nonzero(valid)
    if not size:
        return math.nan, math.nan, math.nan
    occupied = labels > 0
    if valid is not None:
        occupied &= valid
    fibers = np.count_nonzero(occupied)
    background = size - fibers
    if not background:
        return 1., math.nan, math.nan
    if not fibers:
        return 0., 0., math.nan

    if parents is None:
        count, total = _clearance(occupied, valid, spacing)
    else:
        count, sums = 0, []
        for parent, box in _parent_boxes(parents):
            roi = (parents[box] == parent) & valid[box]
            n, subtotal = _clearance(occupied[box] & roi, roi, spacing)
            count += n
            sums.append(subtotal)
        total = math.fsum(sums)
    return fibers / size, count / background, total / count if count else math.nan
