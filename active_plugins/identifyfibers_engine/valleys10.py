"""Check a merged elongated 2D region for two locally resolved parallel ridges.

The valley is optical evidence for two centerlines, never a mask cut. Profiles
are registered in the moving frame of the region, so bends and changing peak
separation need not match one fixed pair of transverse offsets.
"""
from collections import defaultdict

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.special import ndtri

from .planar_neighbors import _frame


def _strip(points, cfg):
    """Use both mask edges to register the strip, independent of peak heights."""
    frame = _frame(points)
    if frame is None:
        return
    center, axis = frame
    normal = axis[::-1] * [-1., 1.]
    axial = (points - center) @ axis
    side = (points - center) @ normal
    if np.ptp(axial) < max(cfg.minimum_length / cfg.pixel_size, 2 * cfg.max_width):
        return
    bins = np.rint(axial - axial.min()).astype(int)
    grid = np.arange(bins.max() + 1)
    lo = np.full(len(grid), np.inf)
    hi = -lo.copy()
    np.minimum.at(lo, bins, side)
    np.maximum.at(hi, bins, side)
    # One width for separation, and at most a full width on either side.
    if np.any(hi - lo > 3 * cfg.max_width):
        return
    seen = np.isfinite(lo)
    mid = np.interp(grid, grid[seen], (lo[seen] + hi[seen]) / 2)
    # Estimate tangent on the same longitudinal scale as the branch tracer.
    offset = ndi.gaussian_filter1d(mid, cfg.tangent_points / 2)
    base = center + (grid + axial.min())[:, None] * axis + offset[:, None] * normal
    normals = normal - np.gradient(offset)[:, None] * axis
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    return base, normals


def _trough(profile):
    """Deepest saddle bracketed by measured maxima in each transverse row."""
    pre = np.maximum.accumulate(profile, axis=1)
    post = np.maximum.accumulate(profile[:, ::-1], axis=1)[:, ::-1]
    dip = np.minimum(pre, post) - profile
    valley = np.argmax(dip, axis=1)
    col = np.arange(profile.shape[1])
    left = np.where(col < valley[:, None], profile, -np.inf).argmax(axis=1)
    right = np.where(col > valley[:, None], profile, -np.inf).argmax(axis=1)
    return left, right, valley, dip.max(axis=1)


def _lanes(raw, sigma, shifts, cfg, noise):
    """Require both global contrast and local support for the two lobes."""
    n, size = raw.shape
    grid = np.arange(n)
    cap = int(np.ceil(cfg.max_width / 2))
    body = raw[cap:n-cap]
    # At least two sections in each alternating group are needed for variance.
    if len(body) < max(4, cfg.tangent_points):
        return
    a, b, m, _ = _trough(body.mean(axis=0, keepdims=True))
    if not shifts[a[0]] < 0 < shifts[b[0]]:
        return
    # Raw peak-to-valley differences must exceed longitudinal fluctuations.
    # The universal Gaussian envelope guards against searching across bins.
    # Correlated samples preclude interpreting this as a significance test.
    contrast = body[:, [a[0], b[0]]] - body[:, m]
    spread = np.maximum(contrast.std(axis=0), noise * np.sqrt(2))
    if np.any(contrast.mean(axis=0) <= spread * np.sqrt(2 * np.log(size) / len(body))):
        return
    # On a noisy clipped plateau, searching all shifts for maxima and
    # then testing them on the same pixels biases apparent dip strength.
    # Choose locations on alternating sections and verify them on the
    # complementary set, in both directions.
    for train, check in ((body[::2], body[1::2]), (body[1::2], body[::2])):
        left, right, mid, _ = _trough(train.mean(axis=0, keepdims=True))
        diff = check[:, [left[0], right[0]]] - check[:, mid]
        observed = np.maximum(diff.std(axis=0), noise * np.sqrt(2))
        if np.any(diff.mean(axis=0) <= observed * np.sqrt(2 * np.log(size) / len(check))):
            return

    # Smooth only longitudinally. Two neighboring maxima can momentarily
    # become a shoulder. Require convex signal between two concave crests
    # where the brightness difference alone is weak. Sampled second
    # differences use offsets of a whole pixel on a half-pixel grid.
    local = ndi.gaussian_filter1d(raw, sigma, axis=0)
    gate = noise * np.sqrt(2 * np.log(size) / (np.sqrt(np.pi) * sigma))
    a, b, _, depth = _trough(local)
    peaks = (depth > gate) & (a > 0) & (b < size - 1)
    peaks &= (shifts[a] < 0) & (shifts[b] > 0)
    curvature = 2 * local[:, 2:-2] - local[:, 4:] - local[:, :-4]
    col = np.arange(curvature.shape[1])
    left = np.where(shifts[2:-2] < 0, curvature, -np.inf).argmax(axis=1)
    right = np.where(shifts[2:-2] > 0, curvature, -np.inf).argmax(axis=1)
    between = (col > left[:, None]) & (col < right[:, None])
    saddle = np.where(between, curvature, np.inf).min(axis=1)
    shoulder = (curvature[grid, left] > gate) & (curvature[grid, right] > gate) & (saddle < 0)
    peak_pair = np.column_stack((shifts[a], shifts[b]))
    crest_pair = np.column_stack((shifts[left + 2], shifts[right + 2]))
    offsets = np.where(shoulder[:, None], crest_pair, peak_pair)
    gap = offsets[:, 1] - offsets[:, 0]
    ok = (peaks | shoulder) & (gap >= cfg.min_width) & (gap <= cfg.max_width)
    ok[:cap] = ok[-cap:] = False
    # Never extrapolate across an unsupported interval longer than one
    # radius. The rasterizer separately checks every foreground pixel.
    if not ok.any() or np.max(np.diff(np.r_[cap, grid[ok], n - cap - 1])) > cfg.max_width / 2:
        return
    lanes = np.stack([np.interp(grid, grid[ok], p[ok]) for p in offsets.T])
    lanes = ndi.gaussian_filter1d(lanes, sigma, axis=1)

    # Longitudinal averaging can hide a brief crossing. Recheck the raw
    # midpoint against the brighter of both proposed peaks. Estimate the
    # fluctuation of this difference from successive sections, including
    # intensity-dependent shot noise. A reversed, bright midpoint vetoes
    # the split even if the surrounding sections have two strong peaks.
    cols = np.rint((lanes - shifts[0]) * 2).astype(int)
    center = np.rint(cols.mean(axis=0)).astype(int)
    reversal = (raw[grid, center] - raw[grid, cols].max(axis=0))[cap:n-cap]
    sigma_diff = np.median(np.abs(np.diff(reversal))) / (np.sqrt(2) * ndtri(.75))
    if reversal.max() > max(noise * np.sqrt(2), sigma_diff) * np.sqrt(2 * np.log(len(body))):
        return
    return lanes


def _rasterize(curve, domain, cfg):
    """Sample in arc order so neither axis jumps over a detector cell."""
    arc = np.r_[0., np.cumsum(np.abs(np.diff(curve, axis=0)).max(axis=1))]
    t = np.linspace(0., arc[-1], int(np.ceil(arc[-1])) + 1)
    q = np.column_stack([np.interp(t, arc, x) for x in curve.T])
    p = np.rint(q).astype(int)
    valid = np.all((p >= 0) & (p < domain.shape), axis=1)
    valid[valid] = domain[tuple(p[valid].T)]
    ids = np.flatnonzero(valid)
    if not len(ids):
        return
    first, last = ids[[0, -1]]
    if max(first, len(p) - 1 - last) > cfg.max_width or not valid[first:last+1].all():
        return
    p = p[first:last+1]
    steps = np.abs(np.diff(p, axis=0)).max(axis=1)
    p = p[np.r_[True, steps > 0]]
    if len(p) < 2 or np.linalg.norm(p[0] - p[-1]) < cfg.minimum_length / cfg.pixel_size:
        return
    if np.any(steps > 1) or len(np.unique(p, axis=0)) != len(p):
        return
    return p


def _pair(domain, observed, raw, background, tracks, cfg):
    frame = _strip(np.argwhere(domain), cfg)
    if frame is None:
        return
    base, normals = frame
    # Preserve existing full tracks that never trade sides.
    tree = cKDTree(base)
    sides = set()
    spanning = 0
    for p in tracks:
        at = tree.query(p)[1]
        if np.ptp(at) < len(base) - 1 - cfg.max_width:
            continue
        spanning += 1
        lateral = np.sum((p - base[at]) * normals[at], axis=1)
        if lateral.min() > 0 or lateral.max() < 0:
            sides.add(np.sign(lateral[0]))
    if len(sides) == 2 or spanning > 2:
        return

    reach = int(np.ceil(cfg.max_width))
    shifts = np.arange(-2 * reach, 2 * reach + 1) / 2.
    query = (base[:, None] + shifts[:, None] * normals[:, None]).transpose(2, 0, 1)
    # Treat another foreground region, an ROI boundary or a missing sample
    # as unknown. None is a valid measurement of a darker valley.
    support = ndi.map_coordinates(observed, query, order=1, output=float)
    if not np.allclose(support, 1., rtol=0., atol=np.spacing(1.)):
        return
    profiles = ndi.map_coordinates(raw, query, order=1, output=float)
    if cfg.polarity == "dark":
        profiles *= -1
    noise = np.std(raw[background], dtype=float) if background.any() else 0.
    lanes = _lanes(profiles, cfg.tangent_points / 2, shifts, cfg, noise)
    if lanes is None:
        return
    pair = [_rasterize(base + d[:, None] * normals, domain, cfg) for d in lanes]
    if any(p is None for p in pair):
        return
    if cKDTree(pair[0]).query(pair[1])[0].min() < 1:
        return
    # Do not remove an off-axis branch to obtain two simpler trajectories.
    old = np.concatenate(tracks)
    if cKDTree(np.concatenate(pair)).query(old)[0].max() > cfg.max_width / 2:
        return
    return pair


def refine(paths, binary, region, image, settings, components=None, evidence=None):
    """Replace only supported pairs. Keep the segmented pixel set unchanged."""
    if not paths or settings.max_width < 2:
        return paths
    if components is None:
        components = ndi.label(binary & region, np.ones((3, 3), bool))[0]
    foreground = binary if not evidence else evidence.get("foreground", binary)
    groups = defaultdict(list)
    for i, p in enumerate(paths):
        if len(p):
            key = components[tuple(p[0])]
            if key:
                groups[key].append(i)
    boxes = ndi.find_objects(components)
    changes = {}
    margin = int(np.ceil(settings.max_width)) + 1
    length = max(settings.minimum_length / settings.pixel_size, 2 * settings.max_width,
                 settings.tangent_points)
    for key, ids in groups.items():
        box = boxes[key - 1]
        extent = tuple(s.stop - s.start for s in box)
        if np.hypot(*extent) < length:
            continue
        box = tuple(slice(max(0, s.start - margin), min(n, s.stop + margin))
                    for s, n in zip(box, binary.shape))
        origin = np.array([s.start for s in box])
        domain = components[box] == key
        # A candidate strip must fit two ridges throughout its length.
        # Skip dense networks before forming their coordinate arrays.
        diagonal = np.sqrt(2.)
        area = domain.sum()
        if (area < 2 * settings.minimum_area or
                area > (np.hypot(*extent) + diagonal) * (3 * settings.max_width + diagonal)):
            continue
        observed = region[box] & np.isfinite(image[box]) & (domain | ~binary[box])
        if not observed[domain].all():
            continue
        tracks = [paths[i] - origin for i in ids]
        pair = _pair(domain, observed, image[box], observed & ~foreground[box], tracks, settings)
        if pair is not None:
            changes.update((i, []) for i in ids)
            changes[ids[0]] = [p + origin for p in pair]
    if not changes:
        return paths
    return [q for i, p in enumerate(paths) for q in changes.get(i, [p])]
