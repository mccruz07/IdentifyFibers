"""Confirm a faint parallel ridge independently of its brighter neighbor."""

from collections import defaultdict

import numpy as np
from scipy import ndimage as ndi


def _frame(points):
    """Principal axis of a component with at least twice the transverse RMS extent."""
    center = points.mean(axis=0)
    delta = points - center
    eigen, axes = np.linalg.eigh(delta.T @ delta)
    if eigen[1] <= 4 * eigen[0]:
        return None
    return center, axes[:, 1]


def _paired_axis(first, second, width, length, cosine):
    """Both axes must agree and both objects must span the same interval."""
    f, g = _frame(first), _frame(second)
    if f is None or g is None:
        return None
    if abs(f[1] @ g[1]) < cosine:
        return None
    axis = f[1] + np.copysign(1., f[1] @ g[1]) * g[1]
    axis /= np.linalg.norm(axis)
    normal = axis[::-1] * [1, -1]
    if abs((f[0] - g[0]) @ normal) > width:
        return None
    a, b = first @ axis, second @ axis
    if min(a.max(), b.max()) - max(a.min(), b.min()) < length:
        return None
    return axis


def refine(binary, enhanced, region, cfg, evidence):
    """Restore fragmented or short neighbors inside one raw foreground blob.

    For a straight Gaussian tube of intrinsic sigma r, scale-normalized
    transverse second derivative peaks at s = sqrt(2) * r, maximizing
    s**2 / (r**2 + s**2)**(3/2). Use the nominal central enhancement scale
    s to test crest separation at the corresponding intrinsic radius r.
    Preserve the original segmentation if the two crests touch at either
    scale, if a branch competes, or if both traces are already supported.
    """
    if "low" not in evidence or "signal" not in evidence or not binary.any():
        return
    foreground = evidence["foreground"]
    radius = evidence["radius"] / np.sqrt(2.)
    if radius < .5:
        return
    smooth = ndi.gaussian_filter(evidence["signal"], radius)
    if not region.all():
        weights = ndi.gaussian_filter(region.astype(np.float32), radius)
        np.divide(smooth, weights, out=smooth, where=weights > 0)
    fine = foreground & (ndi.laplace(smooth) <= 0)
    del smooth
    # The union forbids joining a primary and secondary across an
    # already connected crest. Only a persistent fine ridge may expand.
    neighbors = np.ones((3, 3), bool)
    combined, n = ndi.label(binary | fine, neighbors)
    if n < 2:
        return
    sizes = np.bincount(combined.ravel(), minlength=n + 1)
    seen = np.bincount(combined[fine & (enhanced >= evidence["low"])], minlength=n + 1)
    # Same majority rule and area requirement as _weak_neighbors.
    eligible = np.flatnonzero((seen >= cfg.minimum_area) & (2 * seen > sizes))
    if len(eligible) < 2:
        return
    raw_labels, _ = ndi.label(foreground, neighbors)
    parent = np.zeros(n + 1, np.int32)
    parent[combined[fine]] = raw_labels[fine]
    del raw_labels, fine
    groups = defaultdict(list)
    for k in eligible:
        groups[parent[k]].append(k)
    boxes = ndi.find_objects(combined)
    length = cfg.minimum_length / cfg.pixel_size
    cosine = np.cos(np.deg2rad(cfg.crossing_max_angle))

    def coords(k):
        box = boxes[k - 1]
        return np.argwhere(combined[box] == k) + [s.start for s in box]

    for pair in groups.values():
        if len(pair) != 2:
            continue
        first, second = map(coords, pair)
        axis = _paired_axis(first, second, cfg.max_width, length, cosine)
        if axis is None:
            continue
        repairs = []
        for k, q in zip(pair, (first, second)):
            box = boxes[k - 1]
            labels, parts = ndi.label(binary[box] & (combined[box] == k), neighbors)
            if parts == 0:
                break
            full = q @ axis
            projected = full[binary[tuple(q.T)]]
            short = (np.ptp(projected) < length or projected.min() - full.min() > cfg.max_width
                     or full.max() - projected.max() > cfg.max_width)
            if parts > 1:
                # Two substantial, longitudinally overlapping fragments
                # cannot represent a unique continuation along this axis.
                ids = labels[labels > 0]
                lo = np.full(parts + 1, np.inf)
                hi = np.full(parts + 1, -np.inf)
                np.minimum.at(lo, ids, projected)
                np.maximum.at(hi, ids, projected)
                order = np.argsort(lo[1:]) + 1
                if np.any(hi[order[:-1]] - lo[order[1:]] >= cfg.min_width):
                    break
            if parts > 1 or short:
                repairs.append(q)
        else:
            # Require a complete companion as independent evidence.
            if len(repairs) == 1:
                binary[tuple(repairs[0].T)] = True
