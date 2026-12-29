"""Shared 3D measurements and geodesic voxel assignment in physical units.

Both external masks and intensity-based tracing use these primitives.
Keep them independent of the recovery policy and the analysis entry point.
"""

from heapq import heapify, heappop, heappush
from itertools import product

import numpy as np
from scipy import ndimage as ndi

OFFSETS = tuple(p for p in product((-1, 0, 1), repeat=3) if any(p))
_UNIT_STEPS = tuple((d, np.linalg.norm(d)) for d in OFFSETS)


# Working-set target for reordered Gaussian passes, in float32 samples.
_STRIP_SAMPLES = 256_000


def _sparse_lines(source, result, axis, sigma, mode):
    """Skip empty intervals on sparse 3D fields, including the full kernel halo."""
    radius = int(4 * sigma + .5)
    lines = np.moveaxis(source, axis, -1)
    target = np.moveaxis(result, axis, -1)
    length = lines.shape[-1]
    step = max(1, _STRIP_SAMPLES // (lines.shape[1] * length))
    for start in range(0, len(lines), step):
        block = lines[start:start+step]
        filtered = np.zeros(block.shape, np.float32)
        for left in range(0, length, 128):
            right = min(left+128, length)
            lo, hi = max(0, left-radius), min(length, right+radius)
            window = block[..., lo:hi]
            active = window.view(np.uint32).any(axis=2)
            if active.any():
                values = ndi.gaussian_filter1d(window[active], sigma, mode=mode)
                filtered[active, left:right] = values[:, left-lo:right-lo]
        target[start:start+step] = filtered


def gaussian_volume(a, scales, mode, *, output=None):
    """Apply the ordered SciPy passes with float32 rounding between axes.

    Z columns are grouped to improve memory locality. Sparse Y windows
    include the entire convolution footprint, keeping padding restricted
    to true boundaries. Wide kernels use full lines to avoid halo overhead.
    """
    if a.size < _STRIP_SAMPLES or a.dtype != np.float32:
        return ndi.gaussian_filter(a, scales, mode=mode, output=output)
    result = np.empty_like(a, order='C') if output is None else output
    source = a
    sparse = False
    for axis, sigma in enumerate(scales):
        if sigma <= 1e-15:  # scipy.ndimage.gaussian_filter identity pass
            continue
        # With sparse labeling many Z columns contain only positive zeros.
        # An all-zero column stays zero under every Gaussian pass. Test
        # the actual bits so that -0, denormals and NaNs follow SciPy.
        active = None
        if axis == 0:
            occupied = np.any(source.view(np.uint32), axis=0)
            if np.count_nonzero(occupied) * 2 < occupied.size:
                active = occupied
                sparse = (mode in ("constant","reflect") and
                          np.count_nonzero(occupied) * 4 < occupied.size)
        # Overlapping halos larger than half a block diminish the savings.
        if (axis == 1 and sparse and source.shape[axis] > 128
                and 2 * int(4 * sigma + .5) <= 64):
            _sparse_lines(source, result, axis, sigma, mode)
        elif axis == 2:
            ndi.gaussian_filter1d(source, sigma, axis, output=result, mode=mode)
        else:
            lines = np.moveaxis(source, axis, -1)
            target = np.moveaxis(result, axis, -1)
            step = max(1, _STRIP_SAMPLES // (lines.shape[1] * lines.shape[2]))
            for start in range(0, len(lines), step):
                block = slice(start, start + step)
                if active is not None:
                    rows = active[block]
                    packed = lines[block][rows]
                    dest = target[block]
                    dest.fill(0)
                    if len(packed):
                        dest[rows] = ndi.gaussian_filter1d(packed, sigma, mode=mode)
                else:
                    contiguous = np.ascontiguousarray(lines[block])
                    target[block] = ndi.gaussian_filter1d(contiguous, sigma, mode=mode)
        source = result
    if source is not result:
        result[...] = source
    return result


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


def _assignment_signal(image, mask):
    """Recover exact detector codes only for lossless normalized uint images.

    A second local normalization of already rounded CP intensities can
    break cost ties. Require an exact round trip for *every* pixel in
    this component. No tolerance, quantization of continuous data, or
    change to the source used for measurement. An 8-bit code divided
    by 255 is also a 16-bit code divided by 65535 (factor 257).
    """
    if image.dtype.kind == "f":
        values = image[mask]
        if values.size and values.min() >= 0 and values.max() <= 1:
            codes = np.rint(values.astype(float) * 65535)
            normalized = codes / 65535
            if (np.array_equal(normalized, values) or
                    np.array_equal(normalized.astype(np.float32), values)):
                out = np.zeros(mask.shape, np.float32)
                lo, hi = codes.min(), codes.max()
                if hi > lo:
                    out[mask] = (codes - lo) / (hi - lo)
                return out
    return normalize(image, mask)


def assign(mask, paths, image, spacing, *, min_wave=_MIN_WAVE):
    labels = np.zeros(mask.shape, np.int32)
    for i, path in enumerate(paths, 1):
        points = tuple(path.T)
        labels[points] = np.where(labels[points] == 0, i, labels[points])
    if len(paths) == 1:
        labels[mask] = 1
        return labels
    fixed = labels > 0
    signal = _assignment_signal(image, mask)
    costs = np.full(mask.shape, np.inf)
    costs[fixed] = 0
    # On cubic grids every route cost has the same physical multiplier.
    # Eliminate it exactly for ownership comparisons. Otherwise an equal
    # path cost may round differently with the chosen unit of length.
    # Measurements and non-cubic grid costs retain physical spacing.
    if spacing[0] == spacing[1] == spacing[2]:
        steps = _UNIT_STEPS
    else:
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


def component_distance(mask, spacing):
    """The distance to background includes one layer outside each crop face."""
    padded = np.zeros(tuple(n + 2 for n in mask.shape), dtype=bool)
    inside = np.s_[1:-1, 1:-1, 1:-1]
    padded[inside] = mask
    return ndi.distance_transform_edt(padded, sampling=spacing)[inside]


def _curve_metrics(path, spacing, *, minimum=0.):
    """Suppress voxel stair steps on a physical arc-length grid; retain both endpoints."""
    xyz = path * spacing
    steps = np.linalg.norm(xyz[1:] - xyz[:-1], axis=1)
    arc = np.empty(len(steps)+1, dtype=np.result_type(steps.dtype, float))
    arc[0] = 0.
    arc[1:] = steps.cumsum()
    # Equal-arc resampling contracts total variation. The positive
    # normalized Gaussian averages step vectors (even reflection of steps
    # at open ends, periodic at closed ends), so it cannot increase this
    # bound either. Keep near-equality on the full measurement path.
    if minimum > 0 and arc[-1] < minimum:
        err = np.finfo(float).eps * len(path) * max(abs(xyz).max(), minimum)
        if arc[-1] + 64 * err < minimum:
            return None, 0., arc[-1]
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
        if pad < len(sampled):
            # Mirror once about each endpoint. Oversize pads can reflect
            # across both ends and still use NumPy's general implementation.
            extended = np.empty((len(sampled)+2*pad, 3), dtype=sampled.dtype)
            extended[pad:-pad] = sampled
            extended[:pad] = 2*sampled[0] - sampled[pad:0:-1]
            extended[-pad:] = 2*sampled[-1] - sampled[-2:-pad-2:-1]
        else:
            extended = np.pad(
                sampled, ((pad, pad), (0, 0)), mode="reflect", reflect_type="odd"
            )
        smoothed = ndi.gaussian_filter1d(extended, sigma, axis=0)[pad:-pad]
        smoothed[[0, -1]] = xyz[[0, -1]]
    return smoothed, np.linalg.norm(np.diff(smoothed, axis=0), axis=1).sum(), arc[-1]


def half_height_length(curve, spacing, contrast, floor, valid, width):
    """Estimate the distance along a ridge between its terminal half-heights.

    An abrupt end of a locally uniform line emitter has half the interior
    signal at the end after convolution with a symmetric point-spread
    function. This is a photometric estimate, separate from the distance
    between traced voxel centers. It changes neither the path nor its mask.

    The smoothed curve is in physical ZYX coordinates relative to contrast.
    Inspect up to one maximum expected width on either side of each tip.
    Sample the curve on the inside and its terminal secant on the outside.
    Reject clipped profiles, unresolved tips, weak plateaus and ambiguous
    transitions. A missing estimate is NaN, never an imputed extension.
    """
    if len(curve) < 3:
        return np.nan
    distances = np.linalg.norm(np.diff(curve, axis=0), axis=1)
    length = distances.sum()
    span = min(width, length / 2)
    # A loop or two nearby tips cannot be resolved as independent ends.
    if span <= 0 or np.linalg.norm(curve[-1] - curve[0]) <= span:
        return np.nan
    # No subvoxel gains are assumed. Bound allocation for extreme anisotropy.
    count = int(np.ceil(min(span / np.min(spacing), sum(contrast.shape))))
    if count < 2:
        return np.nan
    grid = np.linspace(-span, span, 2 * count + 1)
    shifts = []
    for sign in (1, -1):
        points = curve[::sign]
        arc = np.r_[0., np.cumsum(distances[::sign])]
        inner = np.column_stack([
            np.interp(-grid[:count+1], arc, column) for column in points.T
        ])
        direction = points[0] - inner[0]
        # At least two voxel intervals are needed to estimate an interior
        # level independently of the sample at the tip.
        if np.linalg.norm(direction / spacing) < 2:
            return np.nan
        direction /= np.linalg.norm(direction)
        outer = points[0] + grid[count+1:, None] * direction
        coords = np.vstack((inner, outer)) / spacing
        if np.any(coords <= 0) or np.any(coords >= np.asarray(contrast.shape) - 1):
            return np.nan
        # Check every voxel contributing to each trilinear sample. A mask
        # boundary must not masquerade as a decrease in intensity.
        support = ndi.map_coordinates(valid, coords.T, order=1, output=float)
        if np.any(support < 1 - 16 * np.finfo(float).eps):
            return np.nan
        profile = ndi.map_coordinates(contrast, coords.T, order=1, output=float)
        half = np.median(profile[:count]) / 2
        if not np.isfinite(profile).all() or not half > max(0., floor):
            return np.nan
        # Require one downward crossing with at least two exterior samples.
        # A second bright ridge past a dark dip invalidates the estimate.
        above = profile >= half
        right = int(np.argmin(above))
        if right <= count // 2 or right >= len(grid) - 1 or above[right:].any():
            return np.nan
        left = right - 1
        if profile[left-1] == profile[left] == half:
            return np.nan
        fraction = (profile[left] - half) / (profile[left] - profile[right])
        shifts.append(grid[left] + fraction * (grid[right] - grid[left]))
    return length + sum(shifts)
