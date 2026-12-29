"""Conservative reassignment at a single, resolved four-arm crossing in 2D.

An X can be stored as two bent tracks or as one complete track and fragments.
Treat all four arms as one decision. Only an unambiguous matching supported by
both the native foreground and the intensity image can change existing paths.
This does not resolve the physical identity of fibers superimposed in depth.
"""
from collections import defaultdict
from itertools import combinations
from math import radians

import numpy as np
from scipy import ndimage as ndi
from skimage.draw import line
from .geometry import forward_aligned


def _cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _geometry(tips, width):
    """Return the diagonals of a convex quadrilateral and its contact zone."""
    delta = tips - tips.mean(axis=0)
    order = np.argsort(np.arctan2(delta[:, 0], delta[:, 1]))
    points = tips[order]
    vec = points[2:] - points[:2]
    lengths = np.linalg.norm(vec, axis=1)
    det = _cross(*vec)
    if det == 0:
        return None
    # Only diagonals can cross strictly inside the four endpoints.
    frac = _cross(points[1] - points[0], vec[::-1]) / det
    # For an angle theta, two axes are one width apart at a distance
    # width / sin(theta) from the crossing, along either axis.
    radius = width * lengths.prod() / abs(det)
    if np.any(np.minimum(frac, 1.0 - frac) * lengths <= radius):
        return None
    center = points[0] + frac[0] * vec[0]
    return order, center, radius, vec / lengths[:, None]


def _tangent(points, count):
    # Least-squares slope over the user-selected number of trace samples.
    index = np.arange(count) - (count - 1) / 2
    vector = index @ points[-count:]
    return vector if vector.any() else None


def _profile(path, first, last, image, region, settings):
    """Require two contrast-bearing exterior arms and no background in between."""
    direction = path[-1].astype(float) - path[0]
    normal = np.array([-direction[1], direction[0]]) / np.linalg.norm(direction)
    # Sample opposite flanks half a maximum width from the putative centerline.
    shift = max(1., settings.max_width / 2) * normal
    shift = np.rint(shift).astype(int)
    sign = -1 if settings.polarity == "dark" else 1
    def sample(q):
        return sign * image[q[:, 0], q[:, 1]].astype(float)
    # Omit the terminal caps. Compare the exterior arms separately, to avoid
    # accepting a crossing supported only by the brighter of its two ends.
    background = []
    n = settings.tangent_points
    for arm in (path[first-n:first], path[last+1:last+1+n]):
        flank = np.concatenate([arm + shift, arm - shift])
        if (np.any(flank < 0) or np.any(flank >= region.shape)
                or not region[flank[:, 0], flank[:, 1]].all()):
            return False
        levels = sample(flank).reshape(2, n)
        medians = np.median(levels, axis=1)
        if not np.median(sample(arm)) > medians.max():
            return False
        background.append(medians.mean())
    signal = sample(path[first:last+1])
    return bool(np.all(signal > np.mean(background)))


def _crossing_evidence(center, directions, region, image, settings):
    """Compare four-arm continuations with touching, curved and broken tracks.

    In oblique coordinates (a, b), the distances to the two extrapolated
    centerlines, an ideal crossing is described by one profile in a and one
    in b. Estimate both profiles *outside* the disputed zone. Compare squared
    residuals inside it, allowing either additive signal or a bright envelope
    for all models. These are geometric model checks, not probabilities.
    """
    width = settings.max_width
    normals = directions[:, ::-1] * (1., -1.)
    if normals[0] @ normals[1] < 0:
        normals[0] *= -1
    sine = abs(_cross(*normals))
    transform = np.linalg.inv(normals).T

    def sample(ab):
        # Require the entire interpolation stencil inside the same parent.
        coord = ab @ transform + center
        low = np.floor(coord).astype(int)
        high = np.ceil(coord).astype(int)
        if np.any(low < 0) or np.any(high >= region.shape):
            return None
        for y in (low[..., 0], high[..., 0]):
            for x in (low[..., 1], high[..., 1]):
                if not region[y, x].all():
                    return None
        # Bilinear interpolation, including half-precision and integer input.
        y, x = np.moveaxis(coord - low, -1, 0)
        left, right = low[..., 1], high[..., 1]

        def row(r):
            return (1. - x) * image[r, left] + x * image[r, right]

        values = (1. - y) * row(low[..., 0]) + y * row(high[..., 0])
        if not np.isfinite(values).all():
            return None
        return values if settings.polarity == "bright" else -values

    # The parameter controlling tangent estimation also sets the number
    # of independent exterior sections. Consecutive sections are 1 px apart
    # along a straight axis, equivalent to sin(theta) in the other coordinate.
    half_width = np.ceil(width / 2)
    grid = np.arange(-half_width, half_width + 1)
    transverse, along = np.meshgrid(grid, width + sine * np.arange(settings.tangent_points))
    sections = sample(np.stack([np.stack((u, v), axis=-1) for u, v in (
        (transverse, along), (transverse, -along),
        (along, transverse), (-along, transverse))]))
    if sections is None:
        return False
    profiles = np.median(sections, axis=1)
    idx = profiles.argmax(axis=1)
    if np.any((idx == 0) | (idx == len(grid) - 1)):
        return False
    # Center each measured profile at its quadratically interpolated peak.
    left, top, right = (profiles[np.arange(4), idx + i] for i in (-1, 0, 1))
    curvature = 2 * top - left - right
    if np.any(curvature <= 0):
        return False
    peaks = grid[idx] + .5 * (right - left) / curvature
    background = np.minimum(profiles[:, 0], profiles[:, -1]).mean()
    profiles -= background

    def pair(i, j, d):
        def prediction(k):
            return np.interp(d + peaks[k], grid, profiles[k], left=0, right=0)
        return (prediction(i) + prediction(j)) / 2

    def residual(value):
        return np.square(observed - value).sum()

    def loss(u, v):
        return min(residual(u + v), residual(np.maximum(u, v)))

    u, v = np.meshgrid(grid, grid)
    ab = np.stack((u, v), axis=-1)
    observed = sample(ab)
    if observed is None:
        return False
    observed -= background
    # Interpolate the measured peak displacement along each axis.
    a = u - peaks[:2].mean() - v * (peaks[0] - peaks[1]) / (2 * along.mean())
    b = v - peaks[2:].mean() - u * (peaks[2] - peaks[3]) / (2 * along.mean())
    p, q = pair(0, 1, a), pair(2, 3, b)
    straight = loss(p, q)
    if not straight < min(residual(p), residual(q)):
        return False

    # The same-side arms can turn back, run side by side or form smooth
    # opposing arcs. Compare separations from zero to a fiber width in
    # native pixels. The parabola interpolates the nearest approach and the
    # separation at the boundary. A tie with another pairing is ambiguous.
    mid, delta = (a + b) / 2, (a - b) / 2
    for gap in range(int(width) + 1):
        near = gap / 2
        arc = near + (half_width - near) * (delta / half_width)**2
        for offset in (np.hypot(delta, near), near, arc):
            if loss(pair(1, 3, mid + offset), pair(0, 2, mid - offset)) <= straight:
                return False

    # A terminated fiber may approach an uninterrupted one. Predict two
    # rounded ends from the same measured profile. A better fit vetoes the
    # join even when the thresholded mask contains an unbroken bridge.
    positions = ab @ transform
    for k, d, other in ((0, a, q), (1, b, p)):
        axial = np.abs(positions @ directions[k])
        for gap in range(1, int(np.ceil(axial.max())) + 1):
            distance = np.hypot(d, np.maximum(gap / 2 - axial, 0))
            ends = pair(2*k, 2*k + 1, np.copysign(distance, d))
            if loss(ends, other) < straight:
                return False
    return True


def _candidate(group, ends, region, image, labels, component, settings):
    """Test a terminal assignment without changing the original traces."""
    width = settings.max_width
    tips = np.array([group[i][side] for i, side in ends], dtype=float)
    geometry = _geometry(tips, width)
    if geometry is None:
        return None
    order, center, radius, directions = geometry
    ends = [ends[j] for j in order]
    if all(ends[k][0] == ends[k+2][0] for k in (0, 1)):
        return None  # Both tracks already have the proposed terminal pairs.

    arms, tangents = [], []
    for k, (i, side) in enumerate(ends):
        p = group[i] if side == 0 else group[i][::-1]
        d = p - center
        inside = np.flatnonzero((d * d).sum(axis=1) <= radius * radius)
        if not len(inside) or inside[0] < settings.tangent_points:
            return None
        arm = p[:inside[0]]
        # Preserve the entire exterior arc. Do not fit a chord to a curved
        # or branched object just because its bounding box resembles an X.
        if np.max(np.abs(_cross(d[:len(arm)], directions[k % 2]))) > width / 2:
            return None
        tangent = _tangent(arm, settings.tangent_points)
        if tangent is None:
            return None
        arms.append(arm)
        tangents.append(tangent)

    # No arm, including an unselected spur, may extend outside the contact
    # zone. All old centerline pixels must be explained by one of the axes.
    kept = [[0, 0] for _ in group]
    for (i, side), a in zip(ends, arms):
        kept[i][side] = len(a)
    for p, (front, back) in zip(group, kept):
        residual = p[front:len(p)-back] - center
        if not len(residual) or np.any((residual * residual).sum(axis=1) > radius * radius):
            return None
        offset = np.abs(_cross(residual[:, None, :], directions))
        if np.any(offset.min(axis=1) > width / 2):
            return None

    joined = []
    angle = radians(settings.crossing_max_angle)
    for k in (0, 1):
        left, right = arms[k], arms[k+2]
        u, v = tangents[k], -tangents[k+2]
        a, b = left[-1], right[-1]
        chord = b.astype(float) - a
        if not (forward_aligned(u, v, angle) and forward_aligned(u, chord, angle)
                and forward_aligned(v, chord, angle)):
            return None
        middle = np.column_stack(line(*a, *b))
        y, x = middle.T
        if not (region[y, x] & (labels[y, x] == component)).all():
            return None
        path = np.concatenate((left, middle[1:-1], right[::-1]))
        if not _profile(path, len(left), len(path) - len(right) - 1,
                        image, region, settings):
            return None
        # A through-going arm can already be exact when only its partner
        # is fragmented. Keep its metadata, orientation and array identity.
        if ends[k][0] == ends[k + 2][0]:
            old = group[ends[k][0]]
            if np.array_equal(path, old) or np.array_equal(path[::-1], old):
                path = old
        joined.append(path)
    if _crossing_evidence(center, directions, region, image, settings):
        return joined
    return None


def refine(paths, binary, region, image, settings, components=None):
    """Repair only isolated four-arm crossings in the existing foreground.

    'components' may be the current label map of the 8-connected foreground.
    Rejected proposals return the original array objects, preserving metadata.
    """
    if not settings.reconstruct_crossings or len(paths) < 2:
        return paths
    if components is None:
        components = ndi.label(binary & region, np.ones((3, 3), bool))[0]
    groups = defaultdict(list)
    for i, path in enumerate(paths):
        if len(path):
            label = components[tuple(path[0])]
            if label:
                groups[label].append(i)

    changes = {}
    for component, indices in groups.items():
        group = [paths[i] for i in indices]
        # Four arms from two to four substantial traces. Do not search a
        # complex network for arbitrary subsets that resemble an isolated X.
        eligible = [i for i, p in enumerate(group) if len(p) > settings.tangent_points]
        if not 2 <= len(eligible) <= 4:
            continue
        if any(np.linalg.norm(np.diff(p.astype(float), axis=0), axis=1).sum()
               >= settings.minimum_length / settings.pixel_size
               for p in group if len(p) <= settings.tangent_points):
            continue  # A small track may still be reportable under user settings.
        ends = [(i, side) for i in eligible for side in (0, -1)]
        chosen = None
        for subset in combinations(ends, 4):
            if len({i for i, _ in subset}) != len(eligible):
                continue
            proposal = _candidate(group, subset, region, image, components,
                                  component, settings)
            if proposal is not None:
                if chosen is not None:
                    chosen = None   # Multiple viable assignments. Abstain.
                    break
                chosen = proposal
        if chosen is not None:
            changes[indices[0]] = chosen
            for i in indices[1:]:
                changes[i] = []
    if not changes:
        return paths
    return [p for i, path in enumerate(paths) for p in changes.get(i, (path,))]
