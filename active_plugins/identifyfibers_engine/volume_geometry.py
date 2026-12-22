"""Shared 3D measurements and geodesic voxel assignment in physical units.

Both external masks and intensity-based tracing use these primitives.
Keep them independent of the recovery policy and the analysis entry point.
"""

from heapq import heapify, heappop, heappush
from itertools import product

import numpy as np
from scipy import ndimage as ndi

OFFSETS = tuple(p for p in product((-1, 0, 1), repeat=3) if any(p))


def normalize(image, valid):
    """Scale the valid intensity range without saturating sparse ridges.

    A fixed upper percentile can be background in a sparse Z-stack,
    flattening the entire fiber before the Hessian is computed. A single
    affine transform preserves relative contrast in the raw signal and
    in its response, independently of the fraction of dark voxels.
    """
    out = np.zeros(image.shape, np.float32)
    if not valid.any():
        return out
    complete = valid.all()
    values = image if complete else image[valid]
    lo, hi = float(values.min()), float(values.max())
    del values
    if hi > lo:
        for z in range(len(image)):
            if complete:
                out[z] = (image[z].astype(float) - lo) / (hi - lo)
                continue
            select = valid[z]
            if select.any():
                out[z][select] = (image[z][select].astype(float) - lo) / (hi - lo)
    return out


_MIN_WAVE = 128


def _relax_frontier(front, mutable, signal, labels, costs, steps):
    """Relax one wave of the same 26-neighbor geodesic used by the heap.

    For a given direction each destination has a unique source, so that
    NumPy writes are unambiguous. Revisit every changed vertex, including
    equal-distance changes of owner. Small waves return to heap processing.
    """
    nz, ny, nx = mutable.shape
    z, y, x = np.unravel_index(front, mutable.shape)
    enabled = mutable.ravel()
    owner, distance, intensity = labels.ravel(), costs.ravel(), signal.ravel()
    # Dense waves can improve the same voxel in many directions. A bitmap
    # saves repeated coordinate lists without scanning vast sparse domains.
    bitmap = np.zeros(mutable.size, bool) if len(front) * 64 >= mutable.size else None
    changed = []
    for (dz, dy, dx), length in steps:
        inside = (
            (z + dz >= 0) & (z + dz < nz) & (y + dy >= 0) & (y + dy < ny)
            & (x + dx >= 0) & (x + dx < nx)
        )
        src = front[inside]
        dst = src + (dz * ny + dy) * nx + dx
        active = enabled[dst]
        src, dst = src[active], dst[active]
        if not len(src):
            continue
        delta = np.abs(intensity[dst].astype(float) - intensity[src])
        trial = distance[src] + length * (1 + 2 * delta)
        better = (trial < distance[dst]) | (
            (trial == distance[dst]) & (owner[src] < owner[dst])
        )
        if better.any():
            take = dst[better]
            owner[take], distance[take] = owner[src[better]], trial[better]
            if bitmap is None:
                changed.append(take)
            else:
                bitmap[take] = True
    if bitmap is not None:
        return np.flatnonzero(bitmap)
    return np.unique(np.concatenate(changed)) if changed else front[:0]


def assign(mask, paths, image, spacing, *, min_wave=_MIN_WAVE):
    labels = np.zeros(mask.shape, np.int32)
    for i, path in enumerate(paths, 1):
        points = tuple(path.T)
        labels[points] = np.where(labels[points] == 0, i, labels[points])
    if len(paths) == 1:
        labels[mask] = 1
        return labels
    fixed = labels > 0
    signal = normalize(image, mask)
    costs = np.full(mask.shape, np.inf)
    costs[fixed] = 0
    steps = [(d, np.linalg.norm(spacing * d)) for d in OFFSETS]
    front = np.flatnonzero(fixed)
    if len(front) >= min_wave and mask.size >= 1024:
        mutable = mask & ~fixed
        # Stop batching when a branch narrows or a long, winding route
        # would require too many waves. The heap finishes all open work.
        for _ in range(32):
            front = _relax_frontier(front, mutable, signal, labels, costs, steps)
            if not len(front):
                return labels
            if len(front) < min_wave:
                break
    queue = [
        (costs[p], int(labels[p]), *map(int, p))
        for p in zip(*np.unravel_index(front, mask.shape))
    ]
    heapify(queue)
    nz, ny, nx = mask.shape
    while queue:
        cost, owner, z, y, x = heappop(queue)
        if cost != costs[z, y, x] or labels[z, y, x] != owner:
            continue
        for (dz, dy, dx), length in steps:
            zz, yy, xx = z + dz, y + dy, x + dx
            if not (0 <= zz < nz and 0 <= yy < ny and 0 <= xx < nx):
                continue
            q = (zz, yy, xx)
            if not mask[q] or fixed[q]:
                continue
            value = cost + length * (1 + 2 * abs(float(signal[q]) - signal[z, y, x]))
            if value < costs[q] or (value == costs[q] and owner < labels[q]):
                labels[q], costs[q] = owner, value
                heappush(queue, (value, owner, *q))
    return labels


def _curve_metrics(path, spacing):
    """Suppress voxel stair steps on a physical arc-length grid; retain both endpoints."""
    xyz = path * spacing
    steps = np.linalg.norm(np.diff(xyz, axis=0), axis=1)
    arc = np.r_[0.0, np.cumsum(steps)]
    if len(path) < 3 or arc[-1] == 0:
        return xyz, arc[-1], arc[-1]
    grid = np.linspace(0, arc[-1], len(path))
    sampled = np.column_stack([np.interp(grid, arc, v) for v in xyz.T])
    # One traversed voxel step in physical units sets the smoothing scale.
    sigma = min(steps.max() / grid[1], (len(path) - 1) / 4)
    if np.array_equal(path[0], path[-1]):
        smoothed = ndi.gaussian_filter1d(sampled[:-1], sigma, axis=0, mode="wrap")
        smoothed = np.vstack((smoothed, smoothed[0]))
    else:
        pad = int(np.ceil(4 * sigma)) + 1
        extended = np.pad(
            sampled, ((pad, pad), (0, 0)), mode="reflect", reflect_type="odd"
        )
        smoothed = ndi.gaussian_filter1d(extended, sigma, axis=0)[pad:-pad]
        smoothed[[0, -1]] = xyz[[0, -1]]
    return smoothed, np.linalg.norm(np.diff(smoothed, axis=0), axis=1).sum(), arc[-1]
