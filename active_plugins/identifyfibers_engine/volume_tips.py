"""Reciprocal local continuation of open branches on an observed 3D foreground.

Only the opt-in continuity mode uses this pass. It runs before the minimum
length filter so a short but resolved arm may contribute to a longer trace.
The component, existing pixels and contrast threshold are held fixed.
"""
from collections import Counter

import numpy as np
from scipy.spatial import cKDTree

from .volume_geometry import _curve_metrics
from .volume_ridges import turn_span, acceptable, unresolved_notch


def _arms(paths, spacing, span, contrast, floor):
    """Return outward directions over the same physical span on both sides."""
    diagonal = np.linalg.norm(spacing)
    for i, p in enumerate(paths):
        if len(p) < 3 or np.array_equal(p[0], p[-1]):
            continue
        if (len(p)-1)*diagonal < span:
            continue
        smooth, length, _ = _curve_metrics(p, spacing, minimum=span)
        if length < span or np.median(contrast[tuple(p.T)]) < floor:
            continue
        dist = np.linspace(0., length, len(smooth))
        for side in (0, 1):
            shaft = smooth[::-1] if side else smooth
            delta = shaft[0] - np.array([np.interp(span, dist, axis) for axis in shaft.T])
            norm = np.linalg.norm(delta)
            if norm > 0:
                yield i, side, p[-side], delta / norm


def _segment(a, b):
    """Shortest digital chord. Rounding a displacement from either end
    would break reciprocity at a half-integer tie."""
    steps = np.max(abs(a-b))
    if not steps:
        return a[None, :]
    t = np.arange(steps+1)[:, None]
    return np.rint(((steps-t)*a + t*b)/steps).astype(int)


def reconnect(paths, mask, contrast, floor, spacing, cfg):
    """Join only unambiguous pairs. Preserve all unmatched paths and cycles."""
    if len(paths) < 2:
        return paths
    arms = list(_arms(paths, spacing, turn_span(cfg, spacing), contrast, floor))
    if len(arms) < 2:
        return paths
    tips = np.asarray([a[2] for a in arms])
    search = cKDTree(tips*spacing)
    cosine = np.cos(np.deg2rad(cfg.max_angle))
    choices = {}
    occupied = None
    for i, (_, _, a, u) in enumerate(arms):
        for j in search.query_ball_point(a*spacing, cfg.width_max):
            if i >= j:
                continue
            first, side, _, _ = arms[i]
            second, other, b, v = arms[j]
            if first == second or -u@v < cosine:
                continue
            delta = (b-a)*spacing
            distance = np.linalg.norm(delta)
            if distance and min(u@delta, -v@delta) < cosine*distance:
                continue
            bridge = _segment(a, b)
            if not mask[tuple(bridge.T)].all():
                continue
            if occupied is None:
                occupied = {tuple(q) for path in paths for q in path}
            if any(tuple(q) in occupied for q in bridge[1:-1]):
                continue
            left = paths[first] if side else paths[first][::-1]
            right = paths[second][::-1] if other else paths[second]
            # Shared shafts or a second contact are not free continuations.
            if set(map(tuple, left[:-1])).intersection(map(tuple, right)) or (
                    distance and np.any((right == a).all(axis=1))):
                continue
            linked = np.vstack([left, bridge[1:], right[1:]])
            signal = contrast[tuple(linked.T)]
            test = np.zeros(len(linked), bool)
            test[len(left)-1:len(left)+len(bridge)-1] = True
            if np.any(signal[test] <= 0) or np.any(signal[test] < floor):
                continue
            if unresolved_notch(signal, linked*spacing, test, cfg.width_max):
                continue
            if not acceptable(linked, contrast, floor, spacing, cfg):
                continue
            choices.setdefault(i, []).append((j, linked))
            choices.setdefault(j, []).append((i, linked[::-1]))
    # Reject ambiguity at either tip. Defer multi-join chains rather than
    # selecting links by index or creating a cycle in a single pass.
    pairs = [(i, other[0][0], other[0][1]) for i, other in choices.items()
             if len(other) == 1 and len(choices[other[0][0]]) == 1 and i < other[0][0]]
    repeated = [arms[k][0] for i, j, _ in pairs for k in (i, j)]
    count = np.bincount(repeated, minlength=len(paths))
    # A new site may not be claimed by two new bridges. Original
    # junction sites remain available to the original through-paths.
    proposed = [set(map(tuple, p)) - occupied for _, _, p in pairs]
    claims = Counter(site for sites in proposed for site in sites)
    result = list(paths)
    for (i, j, linked), sites in zip(pairs, proposed):
        if any(claims[site] > 1 for site in sites):
            continue
        a, b = sorted((arms[i][0], arms[j][0]))
        if count[a] == count[b] == 1:
            result[a], result[b] = linked, None
    return [p for p in result if p is not None]
