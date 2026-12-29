"""Recover two planar crests or a dim crossing on isolated, supported fields.

A single transverse shoulder on its own cannot justify an extra path. Require
two persistent concave ridges separated by convex signal in registered
profiles. A dim crossing has different evidence, two independently segmented
arms on opposite sides of a complete path. Both tests operate in pixel units.
"""

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.draw import line

from .planar_neighbors import _frame


def _crests(profiles, offsets, noise, cfg):
    """Locate two sustained peaks of negative transverse curvature."""
    # Centered second differences one detector pixel apart, evaluated on
    # the half-pixel grid to avoid discarding an even-width ridge.
    response = 2 * profiles[:, 2:-2] - profiles[:, :-4] - profiles[:, 4:]
    mean = response.mean(axis=0)
    # Universal noise envelope across the transverse bins, using the
    # observed longitudinal variation with the background SD as a floor.
    # Spatial samples are correlated. This is a guard, not a p-value.
    level = np.sqrt(2 * np.log(len(mean)) / len(response))
    level *= np.maximum(response.std(axis=0), noise)
    bands = np.flatnonzero(np.diff(np.r_[False, mean > level, False])).reshape(-1, 2)
    if len(bands) != 2:
        return
    a, b = (i + np.argmax(mean[i:j]) for i, j in bands)
    locations = offsets[[a + 2, b + 2]]
    if not cfg.min_width <= locations[1] - locations[0] <= cfg.max_width:
        return
    saddle = a + np.argmin(mean[a:b])
    if mean[saddle] >= -level[saddle]:
        return
    # A broad flat top has no sign reversal. Require both crests and the
    # intervening convexity in each longitudinal block, not only on average.
    length = max(1, int(np.ceil(cfg.minimum_length / cfg.pixel_size)))
    for block in np.array_split(response, max(1, len(response) // length)):
        left, mid, right = block[:, [a, saddle, b]].mean(axis=0)
        if left <= 0 or mid >= 0 or right <= 0:
            return
    return locations


def _inside(points, domain):
    valid = np.all((points >= 0) & (points < domain.shape), axis=1)
    valid[valid] = domain[tuple(points[valid].T)]
    return valid


def _path(curve, domain, cfg):
    """Rasterize in longitudinal order, keeping every step in the support."""
    axis = int(np.argmax(np.ptp(curve, axis=0)))
    if curve[0, axis] > curve[-1, axis]:
        curve = curve[::-1]
    if np.any(np.diff(curve[:, axis]) <= 0):
        return
    t = np.arange(np.ceil(curve[0, axis]), np.floor(curve[-1, axis]) + 1)
    s = np.interp(t, curve[:, axis], curve[:, 1 - axis])
    q = np.column_stack((t, s) if axis == 0 else (s, t)).round().astype(int)
    steps = np.max(np.abs(np.diff(q, axis=0)), axis=1)
    if np.any(steps > 2):
        return
    # Add an intermediate cell where the minor coordinate changes faster.
    ids = np.flatnonzero(steps > 1)
    if ids.size:
        mid = np.rint((q[ids] + q[ids + 1]) / 2).astype(int)
        q = np.insert(q, ids + 1, mid, axis=0)
    ok = _inside(q, domain)
    # If rounding falls off the crest, try a supported neighbor in the same
    # cross-section only. Never move the tips or fill an unsupported gap.
    interior = np.maximum.accumulate(ok) & np.maximum.accumulate(ok[::-1])[::-1]
    for move in (-1, 1):
        ids = np.flatnonzero(~ok & interior)
        if not ids.size:
            break
        candidate = q[ids].copy()
        candidate[:, 1 - axis] += move
        valid = _inside(candidate, domain)
        q[ids[valid]] = candidate[valid]
        ok[ids[valid]] = True
    bounds = np.flatnonzero(np.diff(np.r_[False, ok, False])).reshape(-1, 2)
    for i, j in bounds:
        if j - i < 2 or i > cfg.max_width or len(q) - j > cfg.max_width:
            continue
        if np.linalg.norm(q[j - 1] - q[i]) < cfg.minimum_length / cfg.pixel_size:
            continue
        jumps = np.max(np.abs(np.diff(q[i:j], axis=0)), axis=1)
        if np.all(jumps == 1):
            return q[i:j]


def separate(signal, domain, cfg, noise, tracks, *, diagnostic=None,
             region=None, extent=None):
    """Follow a common bend using a local intensity centroid and two offsets."""
    width = cfg.max_width
    length = cfg.minimum_length / cfg.pixel_size
    # Restrict to a close pair. The transverse extent is bounded by one
    # width of separation plus one full width on either side. The diagonal
    # of a unit cell allows for discretization of an oblique bounding box.
    area = int(domain.sum())
    diagonal = np.sqrt(2.)
    if extent is None:
        extent = domain.shape
    if area < max(2, 2 * cfg.minimum_area) or area > (
            np.hypot(*extent) + diagonal) * (3 * width + diagonal):
        return
    points = np.argwhere(domain)
    frame = _frame(points)
    if frame is None:
        return
    center, axis = frame
    normal = np.array([-axis[1], axis[0]])
    t = (points - center) @ axis
    d = (points - center) @ normal
    if np.ptp(t) < max(length + width, 2 * width, cfg.tangent_points) or np.ptp(d) > 3 * width:
        return
    # Register the raw profiles without smoothing across the two ridges.
    bins = np.rint(t - t.min()).astype(int)
    mass = signal[tuple(points.T)]

    def smooth(values):
        binned = np.bincount(bins, weights=values)
        return ndi.gaussian_filter1d(binned, cfg.tangent_points)

    norm = smooth(mass)
    tip = int(np.ceil(width / 2))
    if not norm.all() or len(norm) <= 2 * tip:
        return
    offset = smooth(mass * d) / norm
    grid = np.arange(len(offset))
    base = center + (grid + t.min())[:, None] * axis + offset[:, None] * normal
    span = int(np.ceil(abs(d - offset[bins]).max())) + 1
    offsets = np.arange(-span, span + .5, .5)
    query = (base[tip:-tip, None] + offsets[:, None] * normal).transpose(2, 0, 1)
    # An unknown flank at an ROI boundary is not a measured intensity
    # drop. Require all bilinear samples to belong to this observation.
    if region is not None:
        support = ndi.map_coordinates(region, query, order=1, output=float)
        if not np.allclose(support, 1., rtol=0., atol=np.spacing(1.)):
            return
    profiles = ndi.map_coordinates(signal, query, order=1)
    peaks = _crests(profiles, offsets, noise, cfg)
    if peaks is None:
        return
    # Retain two full-length trajectories that never change sides.
    sides = set()
    for track in tracks:
        u = (track - center) @ axis
        if np.ptp(u) < np.ptp(t) - width:
            continue
        off = (track - center) @ normal - peaks.mean() - np.interp(u - t.min(), grid, offset)
        if off.min() > 0 or off.max() < 0:
            sides.add(np.sign(off[0]))
    if len(sides) == 2:
        return
    pair = [_path(base + lane * normal, domain, cfg) for lane in peaks]
    if any(path is None for path in pair):
        # A second ridge can survive the transverse contrast test even
        # when the pixel support cannot sustain two continuous traces.
        if diagnostic is not None:
            diagnostic["unsupported_pair"] = True
        return
    # Distinct lanes must not share a pixel even after lattice snapping.
    flat = [np.ravel_multi_index(path.T, domain.shape) for path in pair]
    if not np.intersect1d(*flat).size:
        return pair


def _opposite(p, q, a, b):
    normal = (b - a)[::-1] * [1., -1.]
    return ((p - a) @ normal) * ((q - a) @ normal) < 0


def _resolved_line(path):
    # The proposed crossing needs two straight trajectories to within the
    # precision of the raster, with RMS transverse error <= half a pixel.
    delta = path - path.mean(axis=0)
    return np.linalg.eigvalsh(delta.T @ delta)[0] <= .25 * len(path)


def complete_crossing(tracks, domain, cfg, segmented, image, region):
    """Reconnect two dim arms on opposite sides of an independent fiber."""
    if len(tracks) != 3 or min(map(len, tracks)) < cfg.tangent_points:
        return
    # A connected split, fork or more complex network is not a candidate.
    parts, count = ndi.label(segmented, np.ones((3, 3), bool))
    if count != 3 or len({parts[tuple(p[0])] for p in tracks}) != 3:
        return
    cosine = np.cos(np.deg2rad(cfg.crossing_max_angle))
    candidates = []
    for i, main in enumerate(tracks):
        if np.linalg.norm(main[-1] - main[0]) < cfg.minimum_length / cfg.pixel_size:
            continue
        left, right = tracks[(i + 1) % 3], tracks[(i + 2) % 3]
        delta = left[[0, -1], None] - right[None, [0, -1]]
        a, b = np.unravel_index(np.argmin(np.sum(delta**2, axis=-1)), (2, 2))
        if a == 0:
            left = left[::-1]
        if b == 1:
            right = right[::-1]
        start, end = left[-1], right[0]
        if not (_opposite(left[0], right[-1], main[0], main[-1]) and
                _opposite(main[0], main[-1], start, end)):
            continue
        gap = end - start
        first = start - left[-cfg.tangent_points]
        last = right[cfg.tangent_points - 1] - end
        if any(u @ v < cosine * np.linalg.norm(u) * np.linalg.norm(v)
               for u, v in ((first, gap), (gap, last), (first, last))):
            continue
        bridge = np.column_stack(line(*start, *end))
        if not domain[tuple(bridge.T)].all():
            continue
        # Touch the interior of the main track, allowing a lattice crossing
        # in which adjacent diagonal edges intersect between pixel centers.
        contacts = cKDTree(main).query(bridge)[0]
        mid = int(np.argmin(contacts))
        if contacts[mid] > 1:
            continue
        joint = bridge[mid]
        if any(np.linalg.norm(pt - joint) < cfg.max_width
               for pt in (left[0], right[-1], main[0], main[-1])):
            continue
        joined = np.vstack((left, bridge[1:-1], right))
        if len(np.unique(joined, axis=0)) != len(joined):
            continue
        if (_resolved_line(main) and _resolved_line(joined)
                and _radiometric_support(image, region, main, joined, cfg)):
            candidates.append([main, joined])
    if len(candidates) == 1:
        return candidates[0]


def _radiometric_support(image, region, main, secondary, cfg):
    """Compare an additive crossing to an optically blurred interruption.

    The two empirical line profiles are measured away from the joint. A
    central interruption extending half a secondary FWHM is projected with
    that profile as an approximation of the line spread. Its tails can
    still illuminate a true gap. Require the continuous prediction to fit
    better than the interrupted one beyond observed profile fluctuations.
    This assumes an approximately linear detector and an isolated pair.
    """
    def fit(path):
        center = path.mean(axis=0)
        delta = path - center
        return center, np.linalg.eigh(delta.T @ delta)[1][:, -1]

    a, u = fit(main)
    b, v = fit(secondary)
    n = u[::-1] * [1., -1.]
    m = v[::-1] * [1., -1.]
    sine = abs(u @ m)
    radius = cfg.max_width / 2
    if not sine or radius < 1:
        return False
    joint = a + u * (((b - a) @ m) / (u @ m))
    offsets = np.arange(-np.floor(2 * radius), np.floor(2 * radius) + 1) / 2

    def sample(points):
        coords = points.transpose(2, 0, 1)
        support = ndi.map_coordinates(region, coords, order=1, output=float)
        if not np.allclose(support, 1., rtol=0., atol=np.spacing(1.)):
            return
        values = ndi.map_coordinates(image, coords, order=1, output=float)
        if np.isfinite(values).all():
            return -values if cfg.polarity == "dark" else values

    def reference(path, heading, normal):
        span = (path - joint) @ heading
        # Require observed samples on both sides, excluding the end caps
        # and the strip occupied by the second centerline.
        start = radius / sine
        if min(-span.min(), span.max()) <= start + radius:
            return
        t = np.r_[-np.arange(start, -span.min() - radius),
                  np.arange(start, span.max() - radius)]
        if len(t) < cfg.tangent_points:
            return
        centers = joint + t[:, None] * heading
        values = sample(centers[:, None] + normal * offsets[:, None])
        if values is None:
            return
        return np.median(values, axis=0), np.median(values.std(axis=0))

    primary = reference(main, u, n)
    other = reference(secondary, v, m)
    if primary is None or other is None:
        return False
    signal = other[0]
    background = np.mean(signal[[0, -1]])
    spread = np.maximum(0., signal - background)
    if not spread.max():
        return False
    # Each transverse sample spans half a detector pixel.
    half = .25 * np.count_nonzero(spread > .5 * spread.max())
    if half < .5:
        return False
    # Even a subpixel half-width needs the adjacent detector samples.
    # Otherwise the patch contains only the joint and log(size) = 0
    # erases the observed noise penalty. Keep the measured optical width
    # for the interruption model, independent of the sampling window.
    reach = max(1, int(np.floor(half)))
    t = np.arange(-reach, reach + 1)
    patch = t[:, None, None] * v + t[None, :, None] * m
    observed = sample(joint + patch)
    if observed is None:
        return False
    base = np.interp(patch @ n, offsets, primary[0])
    branch = np.interp(t, offsets, spread)
    leak = ((abs(t[:, None] - offsets) > half / 2) @ spread) / spread.sum()
    interrupted = base + leak[:, None] * branch
    difference = (1. - leak[:, None]) * branch
    energy = np.sum(difference**2)
    if energy <= 0:
        return False
    # Comparing squared residuals is equivalent to projecting the observed
    # signal on the model difference and testing its halfway point.
    advantage = np.sum((observed - interrupted) * difference) - .5 * energy
    noise = max(primary[1], other[1])
    return advantage > noise * np.sqrt(2 * np.log(observed.size) * energy)
