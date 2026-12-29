"""Check a possible isolated low-angle crossing in calibrated coordinates.

Use the observed terminal lobes to predict the intersection. An off-centre
crossing can taper around this point without tapering around the bounding
box midpoint. Use intensity as an independent check on a merged waist.
"""

from itertools import product

import numpy as np
from scipy.special import ndtri
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy import ndimage as ndi


def _arms(points, axis, side, step, width):
    """Locate two separated tips in the distal half of the terminal slab."""
    ends = axis >= axis.max() - width
    tips = np.sort(side[axis >= axis.max() - width / 2])
    gaps = np.flatnonzero(np.diff(tips) > step)
    if len(gaps) != 1:
        return
    mid = (tips[gaps[0]] + tips[gaps[0] + 1]) / 2
    result = []
    for sign in (-1, 1):
        take = ends & (sign * (side - mid) > 0)
        selected = axis[take]
        if len(selected) < 2 or np.ptp(selected) < width / 2:
            return
        # Move the centre of a terminal slab to one transverse radius
        # from the last foreground cell. Do not extrapolate past support.
        shift = max(0.0, selected.max() - np.ptp(side[take]) / 2 - selected.mean())
        result.append((points[take].mean(0), shift))
    return result


def _compatible_arms(positions, side, u, bins, weights, width, spacing, spans):
    """Which unresolved assignments are compatible with the observed arms?

    A change in relative brightness may reflect local staining. Use it
    only to corroborate an existing connection. When neither flank has
    a distinct brighter branch, require consistent depth separation as
    well as the taper and local superposition checks. These are hypotheses,
    not direct observations of continuity through the common waist.
    """
    brightness, depth = [], []
    for sign in (-1, 1):
        along = sign * u
        # Exclude the rounded ends before comparing the two arms.
        near = (along > along.max() / 2) & (along <= along.max() - width / 2)
        peaks = []
        z = []
        for branch in (-1, 1):
            take = near & (branch * side > 0)
            if not take.any():
                return False
            h = np.full(bins.max() + 1, -np.inf)
            np.maximum.at(h, bins[take], weights[take])
            peaks.append(h)
            if len(spacing) == 3:
                z.append(np.mean(positions[take, 0]))
        valid = np.isfinite(peaks).all(0)
        if valid.sum() < 2:
            return False
        diffs = peaks[0][valid] - peaks[1][valid]
        center = np.median(diffs)
        sigma = np.median(np.abs(diffs - center)) / ndtri(0.75)
        brightness.append(np.sign(center) if abs(center) > sigma else 0)
        if z:
            delta = z[0] - z[1]
            depth.append(np.sign(delta) if abs(delta) > spacing[0] / 2 else 0)
    if any(brightness):
        return spans and brightness[0] * brightness[1] < 0
    return len(depth) == 2 and depth[0] * depth[1] > 0


def _route(cloud, penalties, ends, shape, spacing):
    """Geometric minimum cost on occupied samples only, never empty volume."""
    # argwhere and boolean indexing preserve row-major order.
    if ends[0] == ends[1]:
        return
    n = len(cloud)
    flat = np.ravel_multi_index(cloud.T, shape)
    strides = np.cumprod((1,) + shape[:0:-1])[::-1]
    src, dst, data = [], [], []
    for delta in product((-1, 0, 1), repeat=cloud.shape[1]):
        shift = strides @ delta
        if shift <= 0:
            continue
        j = np.searchsorted(flat, flat + shift)
        i = np.flatnonzero(j < n)
        i = i[(cloud[i] + delta == cloud[j[i]]).all(1)]
        if len(i):
            src.append(i)
            dst.append(j[i])
            data.append(
                np.linalg.norm(delta * spacing) * (penalties[i] + penalties[j[i]]) / 2
            )
    if not data:
        return
    mat = csr_matrix(
        (np.concatenate(data), (np.concatenate(src), np.concatenate(dst))), shape=(n, n)
    )
    dist, pred = dijkstra(
        mat, directed=False, indices=ends[0], return_predecessors=True
    )
    if not np.isfinite(dist[ends[1]]):
        return
    trace = [ends[1]]
    while trace[-1] != ends[0]:
        trace.append(pred[trace[-1]])
    return cloud[trace[::-1]]


def _sparse_profile(shape, vox, weights, loc):
    """Linear interpolation on the active samples of a zero-filled box.

    Matches map_coordinates(order=1, mode="constant", cval=0) on the
    input component. Use row-major argwhere order for the active voxels.
    Additional memory depends on sample count, not box size.
    """
    flat = np.ravel_multi_index(vox.T, shape)
    values = np.asarray(weights, float)
    values = values - values.min()
    coords = loc.reshape(-1, len(shape))
    out = np.zeros(len(coords))
    upper = np.asarray(shape) - 1
    for start in range(0, len(coords), 65536):
        points = coords[start : start + 65536]
        valid = np.flatnonzero(((points >= 0) & (points <= upper)).all(1))
        points = points[valid]
        base = np.floor(points).astype(np.intp)
        f = points - base
        for corner in product((0, 1), repeat=len(shape)):
            key = np.ravel_multi_index(np.minimum(base + corner, upper).T, shape)
            idx = np.minimum(np.searchsorted(flat, key), len(flat) - 1)
            active = flat[idx] == key
            part = values[idx[active]]
            for axis, shift in enumerate(corner):
                r = f[active, axis]
                part *= r if shift else 1.0 - r
            out[start + valid[active]] += part
    return out.reshape(loc.shape[:-1])


def _valley(
    shape, vox, weights, center, mean, normal, spacing, pitch, width, scale, use
):
    """Compare axial profiles only where the two ridges could meet."""

    # Gaussian support is finite. Retain the original image edges if the
    # kernel reaches them, so that SciPy's reflection is unchanged.
    indices = np.flatnonzero(use)
    halo = int(4 * scale + 0.5)
    region = slice(max(0, indices[0] - halo), indices[-1] + halo + 1)
    origin = center + mean[region]
    rows = use[region]
    # A transverse step spans at least one voxel in index space, since
    # ||spacing*normal|| * ||normal/spacing|| >= 1 for a unit normal.
    diagonal = np.linalg.norm(np.asarray(shape) - 1)
    t = int(np.ceil(min(width / pitch, diagonal + 1)))
    chunk = max(1, 65536 // len(origin))
    left = np.zeros(len(indices))
    right = np.zeros(len(indices))
    for start in range(-t, t + 1, chunk):
        k = np.arange(start, min(t + 1, start + chunk))
        loc = (origin[:, None, :] + (k * pitch)[None, :, None] * normal) / spacing
        profile = _sparse_profile(shape, vox, weights, loc)
        block = ndi.gaussian_filter1d(profile, scale, axis=0)[rows]
        if k[0] < 0:
            np.maximum(left, block[:, k < 0].max(1), out=left)
        if k[0] <= 0 <= k[-1]:
            mid = block[:, -k[0]].copy()
        if k[-1] > 0:
            np.maximum(right, block[:, k > 0].max(1), out=right)
    return np.all(mid < np.minimum(left, right))


def _ordered_pair(
    mask,
    vox,
    xyz,
    center,
    mean,
    axis,
    normal,
    transverse,
    weights,
    spacing,
    pitch,
    width,
    minimum,
    first,
    last,
    meeting,
):
    """Keep left and right distinct if the observed waist has two ridges.

    Measure the valley in a local frame on the raw intensity. Require the
    two peaks to persist through the whole overlap, including the narrowest
    section. Never fill absent voxels or introduce a gap in the labels.
    """
    axial = mean @ axis
    use = np.abs(axial - meeting) <= width
    if use.sum() < 3:
        return
    # Smooth along the trunk with FWHM equal to the upper width setting.
    scale = width / np.sqrt(8 * np.log(2)) / np.linalg.norm(spacing * axis)
    if not _valley(
        mask.shape,
        vox,
        weights,
        center,
        mean,
        normal,
        spacing,
        pitch,
        width,
        scale,
        use,
    ):
        return
    # Restrict each geodesic to its observed side of the trunk.
    result = []
    for i, sign in enumerate((-1, 1)):
        take = sign * transverse > 0
        cloud = vox[take]
        if not len(cloud):
            return
        tips = [
            np.sum((xyz[take] - anchor) ** 2, axis=1).argmin()
            for anchor in (first[i], last[1 - i])
        ]
        if np.linalg.norm((cloud[tips[0]] - cloud[tips[1]]) * spacing) < minimum:
            return
        brightness = weights[take] - weights.min()
        peak = brightness.max()
        if peak <= 0:
            return
        # Distance in dim support costs more than distance on a crest.
        costs = 1 / (brightness / peak + np.finfo(float).eps)
        path = _route(cloud, costs, tips, mask.shape, spacing)
        if path is None:
            return
        result.append(path)
    return result


def split(mask, signal, spacing, width, min_length, max_angle, paths=(), dark=False):
    """Require both proposed paths to account for the original long branches."""
    spacing = np.asarray(spacing, dtype=float)
    pair = _proposal(mask, signal, spacing, width, min_length, max_angle, paths, dark)
    if pair is None:
        return
    # Check that an additional branch would not disappear. Distance is
    # measured between voxel cells, allowing for axis quantization.
    cloud = np.vstack(pair)
    tree = cKDTree(cloud * spacing)
    for path in paths:
        if np.linalg.norm(np.ptp(path, axis=0) * spacing) < min_length:
            continue
        nearest = cloud[tree.query(path * spacing)[1]]
        gap = np.maximum(abs(path - nearest) - 1, 0) * spacing
        if np.any(np.sum(gap**2, axis=1) > (width / 2) ** 2):
            return
    return pair


def _proposal(
    mask, signal, spacing, width, min_length, max_angle, paths=(), dark=False
):
    """Return two supported paths, or abstain and keep the original graph."""
    extent = (np.array(mask.shape) - 1) * spacing
    span = np.linalg.norm(extent)
    if (
        span < max(3 * width, min_length)
        or max_angle <= 0
        or len(paths) > 4
        and sum(
            np.linalg.norm(np.ptp(p, axis=0) * spacing) >= max(width, min_length)
            for p in paths
        )
        > 4
    ):
        return
    # A pair of cylinders fitting in at most ceil(span / width) slabs.
    if mask.sum() > 2 * np.prod(
        1 + 2 * np.floor(0.5 + width / (2 * spacing))
    ) * np.ceil(span / width):
        return
    vox = np.argwhere(mask)
    if len(vox) < 4:
        return
    xyz = vox * spacing
    center = xyz.mean(0)
    xyz -= center
    weights = signal[tuple(vox.T)].astype(float, copy=False)
    if dark:
        weights = -weights
    _, basis = np.linalg.eigh(xyz.T @ xyz)
    axis, normal = basis[:, -1], basis[:, -2]
    axial, lateral = xyz @ axis, xyz @ normal
    span = np.ptp(axial)
    if span < max(3 * width, min_length):
        return
    pitch = np.linalg.norm(spacing * normal)
    a = _arms(xyz, -axial, lateral, pitch, width)
    b = _arms(xyz, axial, lateral, pitch, width)
    if not a or not b:
        return
    first = np.array([x for x, d in a])
    last = np.array([x for x, d in b[::-1]])
    lines = last - first
    along = lines @ axis
    if along.min() < min_length - width or along.min() <= 0:
        return
    if lines[0] @ lines[1] < np.cos(np.deg2rad(max_angle)) * np.prod(
        np.linalg.norm(lines, axis=1)
    ):
        return
    slopes = lines / along[:, None]
    first -= slopes * np.array([d for x, d in a])[:, None]
    last += slopes * np.array([d for x, d in b[::-1]])[:, None]
    intercept = first - (first @ axis)[:, None] * slopes
    denom = (slopes[0] - slopes[1]) @ normal
    if denom <= 0:
        return
    meeting = ((intercept[1] - intercept[0]) @ normal) / denom
    # Two paths already reaching the terminal slabs carry more information
    # than a shape model. They may legitimately continue on the same side.
    endpoints = [(p[[0, -1]] * spacing - center) @ axis for p in paths]
    # A return branch already connects the arms at one end. Splitting
    # their shafts would count a hairpin twice.
    for p, ends in zip(paths, endpoints):
        if ends[0] * ends[1] <= 0:
            continue
        along_path = (p * spacing - center) @ axis
        if (ends[0] > 0 and along_path.min() <= axial.min() + width) or (
            ends[0] < 0 and along_path.max() >= axial.max() - width
        ):
            return
    spanning = [
        p
        for p, q in zip(paths, endpoints)
        if q.min() <= axial.min() + width and q.max() >= axial.max() - width
    ]
    # Independent evidence on both sides of the proposed intersection.
    u = axial - meeting
    waist = np.abs(u) <= width / 2
    if not waist.any() or np.min([-u.min(), u.max()]) <= 1.5 * width:
        return
    # Derive the common curvature from section centroids. Estimate the
    # residual taper in the direction that separates the terminal arms.
    step = np.linalg.norm(axis * spacing)
    if span / step > len(vox):
        # Sampling along the proposed axis is too sparse to check a waist.
        return
    bins = np.rint(u / step).astype(int)
    bins -= bins.min()
    count = np.bincount(bins)
    mean = np.column_stack(
        [
            ndi.gaussian_filter1d(np.bincount(bins, weights=v), width / 2 / step)
            for v in xyz.T
        ]
    )
    denom = ndi.gaussian_filter1d(count.astype(float), width / 2 / step)
    if not denom.all():
        return
    mean /= denom[:, None]
    residual = xyz - mean[bins]
    transverse = residual @ normal
    # Preserve a whole path that already stays on its original side.
    # The other branch may be incompletely traced through a nearby bend.
    same_side = sum(
        np.prod((p[[0, -1]] * spacing - center) @ normal) > 0 for p in spanning
    )
    if same_side < 2:
        ordered = _ordered_pair(
            mask,
            vox,
            xyz,
            center,
            mean,
            axis,
            normal,
            transverse,
            weights,
            spacing,
            pitch,
            width,
            min_length,
            first,
            last,
            meeting,
        )
        if ordered is not None:
            return ordered
    if (
        same_side
        or len(spanning) >= 2
        or not _compatible_arms(
            residual, transverse, u, bins, weights, width, spacing, bool(spanning)
        )
    ):
        return
    variance = np.mean(transverse[waist] ** 2)
    quant = pitch**2 / 12
    for sign in [-1, 1]:
        flank = sign * u
        outer = flank > flank.max() / 2
        inner = (flank > width / 2) & ~outer
        if not (inner.any() and outer.any()):
            return
        if (
            np.mean(transverse[outer] ** 2) <= np.mean(transverse[inner] ** 2) + quant
            or np.mean(transverse[inner] ** 2) <= variance + quant
        ):
            return
        # A superposition should be brighter than either resolved flank.
        if np.max(weights[waist]) <= np.max(weights[outer]):
            return
    # Both modeled tubes follow any shared bend. A separate branch outside
    # both envelopes disqualifies the entire replacement.
    offsets = intercept[:, None] + slopes[:, None] * axial[None, :, None]
    offsets -= offsets.mean(axis=0)
    delta = residual[None, :, :] + (residual @ axis)[None, :, None] * (-axis) - offsets
    gap = np.maximum(0.0, np.abs(delta) - spacing / 2)
    if (np.sum(gap**2, axis=2).min(0) > (width / 2) ** 2).any():
        return
    del gap
    # Reject a broad waist consistent with two resolved, bending ridges.
    # The variance doubles when equally weighted Gaussian peaks of equal
    # width are two standard deviations apart. This is a conservative
    # shape heuristic on a truncated mask, not a PSF resolution estimate.
    flanks = np.abs(u) > np.max(np.abs(u)) / 2
    deviation = np.min(np.abs((offsets @ normal) - transverse[None, :]), axis=0)
    if variance > 2 * np.mean(deviation[flanks] ** 2) + quant:
        return
    for sign in (-1, 1):
        flank = sign * u
        inside = (flank > width / 2) & (flank <= flank.max() / 2)
        predicted = np.mean((offsets[0, inside] @ normal) ** 2)
        if np.mean(transverse[inside] ** 2) + quant < predicted:
            return
    cost = np.sum(delta**2, axis=2)
    owners = cost.argmin(axis=0)
    shared = np.argmin(cost.sum(0))
    pair = []
    for i in (0, 1):
        take = owners == i
        take[shared] = True
        cloud = vox[take]
        tips = []
        for anchor in (first[i], last[i]):
            best = np.sum((xyz[take] - anchor) ** 2, axis=1).argmin()
            tips.append(best)
        if np.linalg.norm((np.subtract(*cloud[tips])) * spacing) < min_length:
            return
        # Penalize distance to a predicted axis in units of sampling
        # variance. Never bridge excluded or missing support.
        path = _route(cloud, 1.0 + cost[i, take] / quant, tips, mask.shape, spacing)
        if path is None:
            return
        pair.append(path)
    return pair
