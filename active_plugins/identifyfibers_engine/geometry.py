"""Exclusive, centerline-seeded regions and geometric quality diagnostics.

Independent region partition. Separate path-identity checks use intensity upstream.
"""
import heapq
import colorsys
from math import atan2
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree


def forward_aligned(a, b, limit):
    # Use unnormalized vectors. A zero setting accepts exactly collinear
    # diagonals, independently of the rounding of their Euclidean lengths.
    dot = a @ b
    return dot > 0 and atan2(abs(a[0] * b[1] - a[1] * b[0]), dot) <= limit


def centerline_direction_tensor(fibers, shape, *, target=None):
    """Continuous local tangent information, averaged as axial tensors.

    The tensor is built from entire accepted centerlines, never their centroids.
    Equal competing orthogonal directions cancel the anisotropic term, so an
    unresolved crossing does not arbitrarily inherit the last fiber's direction.
    Nearest-line extension is a direction prior. Propagation stays masked.
    When target is supplied, only the requested sites have defined values.
    """
    lookup, channels = _tangent_sites(fibers, shape)
    if channels is None:
        return tuple(np.zeros(shape, float) for _ in range(3))
    if target is None:
        return _extend(lookup, channels)
    return _target_tensor(lookup, channels, target)


def _tangent_sites(fibers, shape):
    # The dense four-channel accumulator is mostly empty for thin paths.
    # A lookup raster maps supported pixels to their values (row 0 is zero).
    indices, values = [], []
    for fiber in fibers:
        p = np.asarray(fiber.coordinates, dtype=int)
        if len(p) < 2:
            continue
        index = np.arange(len(p))
        tangent = p[np.minimum(index+3, len(p)-1)] - p[np.maximum(index-3, 0)]
        indices.append(np.ravel_multi_index(p.T, shape))
        values.append(tangent)
    if not indices:
        return None, None
    tangent = np.concatenate(values)
    length = np.linalg.norm(tangent, axis=1)
    good = length > 0
    if not good.any():
        return None, None
    ty, tx = (tangent[good]/length[good, None]).T
    pixels, site = np.unique(np.concatenate(indices)[good], return_inverse=True)
    site += 1
    lookup = np.zeros(shape, np.int32 if len(pixels) <= np.iinfo(np.int32).max else np.intp)
    lookup.flat[pixels] = np.arange(1, len(pixels)+1)
    channels = np.zeros((4, len(pixels)+1))
    for dest, data in zip(channels, (ty**2, ty*tx, tx**2, 1.)):
        np.add.at(dest, site, data)
    return lookup, channels


# On the 2D pixel lattice the Euclidean feature transform breaks distance
# ties by column first and row second. Probe nearby sites in precisely that
# order. The radius only changes the cost of the search: remote queries
# always use the complete set of tangent sites.
_NEAR_RADIUS = 6
_OFFSETS = sorted((x*x+y*y, x, y)
                  for x in range(-_NEAR_RADIUS, _NEAR_RADIUS+1)
                  for y in range(-_NEAR_RADIUS, _NEAR_RADIUS+1)
                  if x*x+y*y <= _NEAR_RADIUS**2)


def _nearest_sites(lookup, rows, cols):
    radius = _NEAR_RADIUS
    pad = np.pad(lookup, radius)
    width = pad.shape[1]
    pending = (rows+radius)*width + cols+radius
    index = np.arange(len(rows))
    sites = np.empty(len(rows), lookup.dtype)
    data = pad.ravel()
    for _, dx, dy in _OFFSETS:
        found = data[pending+dy*width+dx]
        hit = found != 0
        if hit.any():
            sites[index[hit]] = found[hit]
            index, pending = index[~hit], pending[~hit]
            if not len(index):
                return sites
    # Prefer a raster transform if a large area is far from any fiber.
    if len(index) > lookup.size//64:
        return None
    points = np.column_stack(np.nonzero(lookup))
    query = np.column_stack((rows[index], cols[index]))
    tree = cKDTree(points)
    dist, nearest = tree.query(query, k=2)
    ids = nearest[:, 0]
    tied = np.flatnonzero(dist[:, 0] == dist[:, 1])
    if len(tied):
        # Query the complete shell, including all equidistant sites.
        radii = np.nextafter(dist[tied, 0], np.inf)
        for i, choices in zip(tied, tree.query_ball_point(query[tied], radii)):
            ids[i] = min(choices, key=lambda j: (points[j, 1], points[j, 0]))
    sites[index] = lookup[tuple(points[ids].T)]
    return sites


def _smooth_sites(lookup, channels, sites):
    # Sigma 1, truncate 4, constant zero outside. Preserve SciPy's symmetric
    # summation order, including its intermediate rounding between axes.
    # Only horizontal support around requested sites needs the vertical pass.
    weights = ndi.gaussian_filter1d(np.eye(1, 9, 4)[0], 1., mode='constant')
    needed = np.unique(sites)
    pixels = np.flatnonzero(lookup)[needed-1]
    pad = np.pad(lookup, 4)
    width = pad.shape[1]
    y, x = np.divmod(pixels, lookup.shape[1])
    horizontal = ((y+4)*width+x)[:, None] + np.arange(9)
    index = np.zeros(pad.size, np.int32)
    index[horizontal] = 1
    positions = np.flatnonzero(index)
    index[positions] = np.arange(len(positions))
    horizontal = index[horizontal].T.copy()
    del index
    data = pad.ravel()
    vertical = [data[positions+i*width] for i in range(-4, 5)]

    def convolve(samples, offsets):
        result = samples[offsets[4]] * weights[4]
        for i in range(4):
            result += (samples[offsets[i]] + samples[offsets[8-i]]) * weights[i]
        return result

    smoothed = np.zeros_like(channels)
    for dest, channel in zip(smoothed, channels):
        dest[needed] = convolve(convolve(channel, vertical), horizontal)
    return smoothed, needed


def _target_tensor(lookup, channels, target):
    # The sparse plan is bounded in both raster and sample space. Use
    # the tiled plan for densely occupied masks and very large images.
    if (lookup.size <= 8_388_608 and channels.shape[1] <= 262_144
            and np.count_nonzero(target) <= min(524_288, lookup.size//6)):
        rows, cols = np.nonzero(target)
        sites = _nearest_sites(lookup, rows, cols)
        if sites is not None:
            smooth, needed = _smooth_sites(lookup, channels, sites)
            weight = np.maximum(smooth[3, needed], 1e-12)
            a, b, c = smooth[:3, needed] / weight
            trace = a+c
            minor = (trace - np.sqrt((a-c)**2 + 4*b*b))/2
            norm = np.maximum(trace, 1e-12)
            result = tuple(np.zeros(lookup.shape, float) for _ in range(3))
            for dest, response in zip(result, (a-minor, b, c-minor)):
                smooth[0, needed] = response/norm
                dest[rows, cols] = smooth[0, sites]
            return result
    # Use all paths, including nearby undisputed components, as direction
    # evidence. Only pixels of disputed components will be queried.
    # Block size and initial search radius control temporary space and
    # retries only. Neither truncates the search or alters the metric.
    shape = lookup.shape
    result = tuple(np.zeros(shape, float) for _ in range(3))
    block = 192
    for y in range(0, shape[0], block):
        for x in range(0, shape[1], block):
            local = target[y:y+block, x:x+block]
            if not local.any():
                continue
            rows, cols = np.nonzero(local)
            rows += y
            cols += x
            # Keep four more pixels for the full support of sigma=1. Any
            # unseen site must be strictly farther than the accepted radius.
            radius = 8
            while True:
                margin = radius + 4
                i, j = max(0, rows.min()-margin), max(0, cols.min()-margin)
                box = np.s_[i:rows.max()+margin+1, j:cols.max()+margin+1]
                if radius >= block:
                    # Avoid repeated tile expansions across broad foreground.
                    del result
                    return _extend(lookup, channels)
                if lookup[box].any():
                    nearest = ndi.distance_transform_edt(
                        lookup[box] == 0, return_distances=False, return_indices=True)
                    r, c = rows-i, cols-j
                    p, q = nearest[:, r, c]
                    if lookup[box].shape == shape or np.max((p-r)**2 + (q-c)**2) <= radius**2:
                        break
                radius *= 2
            tile = _extend(lookup[box], channels, (p, q))
            for out, values in zip(result, tile):
                out[rows, cols] = values
    return result


def _extend(lookup, channels, nearest=None):
    # Smooth only locally around the paths, then extend their tangent estimates.
    support = lookup > 0

    def smooth(channel):
        return ndi.gaussian_filter(channel[lookup], 1., mode="constant")[support]

    weight = np.maximum(smooth(channels[3]), 1e-12)
    a, b, c = [smooth(t) / weight for t in channels[:3]]
    trace = a + c
    contrast = np.sqrt((a-c)**2 + 4*b*b)
    minor = (trace-contrast)/2
    norm = np.maximum(trace, 1e-12)
    if nearest is None:
        nearest = ndi.distance_transform_edt(~support, return_distances=False, return_indices=True)
    index = np.zeros(support.shape, dtype=lookup.dtype)
    index[support] = np.arange(len(weight))
    site = index[tuple(nearest)]
    return ((a-minor)/norm)[site], (b/norm)[site], ((c-minor)/norm)[site]


def partition_competition(components, lookup, group_sizes, fibers, markers, intensity, weight):
    """Propagate only where multiple paths compete for the same component."""
    grown = lookup[components]
    disputed = (group_sizes > 1)[components]
    tensor = centerline_direction_tensor(fibers, markers.shape, target=disputed) if weight else None
    labels = partition_regions(disputed, markers, intensity, tensor, weight,
                               normalization_mask=grown > 0)
    grown[disputed] = labels[disputed]
    return grown


def partition_regions(mask, markers, intensity, direction_tensor=None, direction_weight=1.,
                      *, normalization_mask=None):
    """Multi-source geodesic Voronoi partition of a foreground mask.

    Every centerline marker is fixed. Eight-connected path cost is Euclidean
    step length multiplied by (1 + 2*absolute normalized intensity change +
    direction_weight*axial tangent penalty). The shared direction field makes
    this a label-independent geodesic metric, so ordinary multi-source Dijkstra
    is valid. Growth along tangents is penalized relative to transverse growth;
    full centerlines already seed the longitudinal dimension of each fiber.
    Ties use object ID deterministically. Unseeded components remain zero.
    No propagation into background; diagonal foreground neighbors are connected.
    """
    if not np.isfinite(direction_weight) or direction_weight < 0:
        raise ValueError("Direction guidance must be finite and nonnegative")
    mask = np.asarray(mask, bool)
    labels = np.zeros(mask.shape, np.int32)
    np.copyto(labels, markers, where=mask, casting="unsafe")
    values = np.asarray(intensity, float)
    # Preserve the same contrast scale across all accepted components.
    finite = (mask if normalization_mask is None else normalization_mask) & np.isfinite(values)
    normalized = np.zeros(mask.shape, float)
    if finite.any():
        lo, hi = np.percentile(values[finite], (1, 99))
        if hi > lo:
            finite &= mask
            normalized[finite] = np.clip((values[finite]-lo)/(hi-lo), 0, 1)
    costs = np.full(mask.shape, np.inf)
    seeds = np.nonzero(labels > 0)
    costs[seeds] = 0
    height, width = mask.shape
    steps = [(dy, dx, np.hypot(dy, dx)) for dy in (-1, 0, 1)
             for dx in (-1, 0, 1) if dy or dx]

    # Centerlines seed the full length of each fiber. Most regions fill in a
    # few transverse steps. Relax many active pixels together, using exactly
    # the scalar cost and tie rule. Every improvement returns to the frontier.
    y, x = seeds
    if len(y) >= 256:
        available = (mask & (markers == 0)).ravel()
        flat_costs, flat_labels = costs.ravel(), labels.ravel()
        norm = normalized.ravel()
        guided = direction_tensor is not None and direction_weight
        if guided:
            a, b, c = (v.ravel() for v in direction_tensor)
    for _ in range(64):
        if len(y) < 256:
            break
        source = y * width + x
        source_cost, owner = flat_costs[source], flat_labels[source]
        changed = []
        for dy, dx, length in steps:
            # A linear step is valid only if it cannot wrap across a row.
            valid = (x > 0 if dx < 0 else x < width-1) if dx else None
            if dy:
                rows = y > 0 if dy < 0 else y < height-1
                valid = rows if valid is None else valid & rows
            k = np.flatnonzero(valid)
            shift = dy*width + dx
            k = k[available[source[k] + shift]]
            if not len(k):
                continue
            # Both penalties are nonnegative. This bound keeps exact ties
            # for the owner comparison and skips already cheaper sites.
            dest = source[k] + shift
            possible = source_cost[k] + length <= flat_costs[dest]
            k, dst = k[possible], dest[possible]
            if not len(k):
                continue
            src = source[k]
            penalty = 0.
            if guided:
                if dy and dx:
                    penalty = ((a[src]+a[dst]) + 2*(b[src]+b[dst])*dy*dx +
                               (c[src]+c[dst]))/(2*length*length)
                else:
                    channel = a if dy else c
                    penalty = (channel[src]+channel[dst])/2.
            candidate = source_cost[k] + length * (
                1 + 2*np.abs(norm[src]-norm[dst]) +
                direction_weight*np.maximum(0., penalty))
            previous = flat_costs[dst]
            better = (candidate < previous) | ((candidate == previous) & (owner[k] < flat_labels[dst]))
            if better.any():
                dst = dst[better]
                flat_costs[dst] = candidate[better]
                flat_labels[dst] = owner[k[better]]
                changed.append(dst)
        if not changed:
            return labels
        y, x = np.divmod(np.unique(np.concatenate(changed)), width)

    # Thin frontiers and unusually wide components finish with the original
    # priority queue. Its initial state includes every outstanding change.
    queue = [(costs[yy, xx], int(labels[yy, xx]), int(yy), int(xx)) for yy, xx in zip(y, x)]
    heapq.heapify(queue)
    while queue:
        cost, owner, y, x = heapq.heappop(queue)
        if cost != costs[y, x] or owner != labels[y, x]:
            continue
        for dy, dx, length in steps:
            yy, xx = y + dy, x + dx
            if not (0 <= yy < height and 0 <= xx < width) or not mask[yy, xx]:
                continue
            if markers[yy, xx] > 0:
                continue
            penalty = 0.
            if direction_tensor is not None and direction_weight:
                a, b, c = direction_tensor
                # Average the tensor at both ends to keep edge costs symmetric.
                penalty = ((a[y,x]+a[yy,xx])*dy*dy +
                           2*(b[y,x]+b[yy,xx])*dy*dx +
                           (c[y,x]+c[yy,xx])*dx*dx)/(2*length*length)
            candidate = cost + length * (1 + 2*abs(normalized[y, x]-normalized[yy, xx]) +
                                          direction_weight*max(0., penalty))
            previous = costs[yy, xx]
            if candidate < previous or (candidate == previous and owner < labels[yy, xx]):
                costs[yy, xx] = candidate
                labels[yy, xx] = owner
                heapq.heappush(queue, (candidate, owner, yy, xx))
    return labels


def coverage_diagnostic(reference_skeleton, accepted_paths, tolerance=2.):
    """Percent of reference skeleton pixels <= tolerance pixels from a path.

    Empty reference is undefined (NaN), not perfect coverage. The reference is
    a skeleton of the segmentation, not biological ground truth.
    """
    reference = np.asarray(reference_skeleton, bool)
    paths = np.asarray(accepted_paths, bool)
    if tolerance == 2.0:
        # Membership of the closed Euclidean disk is exactly the same test
        # as EDT <= 2 on this pixel lattice, without a full distance field.
        y, x = np.ogrid[-2:3, -2:3]
        near = ndi.binary_dilation(paths, structure=(x*x + y*y <= 4))
    else:
        near = ndi.distance_transform_edt(~paths) <= tolerance if paths.any() else np.zeros_like(paths)
    uncovered = reference & ~near
    total = int(reference.sum())
    percentage = 100.*(total-int(uncovered.sum()))/total if total else float('nan')
    return percentage, uncovered


def label_overlay(labels, image=None, alpha=1.):
    """Stable object-ID palette, even when different subsets are displayed."""
    labels = np.asarray(labels, dtype=int)
    palette = np.zeros((int(labels.max(initial=0))+1, 3))
    for number in range(1, len(palette)):
        palette[number] = colorsys.hsv_to_rgb((number*.61803398875) % 1, .85, 1.)
    base = np.zeros(labels.shape) if image is None else np.clip(np.asarray(image, float), 0, 1)
    rgb = np.repeat(base[..., None], 3, axis=2)
    foreground = labels > 0
    rgb[foreground] = (1-alpha)*rgb[foreground] + alpha*palette[labels[foreground]]
    return rgb
