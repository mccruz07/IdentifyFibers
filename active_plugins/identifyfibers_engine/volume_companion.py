"""Test a dim continuation and protect separately resolved neighboring shafts."""

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from .volume_ridges import _CONNECTED, _paired_outliers, acceptable, supported_path
from .volume_profile import _clearance, _preserved, cylindrical_support
from .volume_fade import _extended
from .volume_geometry import OFFSETS
from .volume_trace import _supported_chord


def _axial_valley(upper, lower, contrast, valid, floor):
    """Check an intervening valley in the actual measured axial profiles.

    The two ridges must have a consistent depth order. Require evidence
    on adjacent XY columns so a lone sample cannot imply a crossing.
    """
    overlap = (upper.sum(axis=0) == 1) & (lower.sum(axis=0) == 1)
    y, x = np.nonzero(overlap)
    if len(y) < 2:
        return False
    a = upper[:, y, x].argmax(axis=0)
    b = lower[:, y, x].argmax(axis=0)
    if (a > b).all():
        a, b = b, a
    if np.any(a+1 >= b):
        return False
    z = np.arange(len(contrast))[:, None]
    interval = (z > a) & (z < b)
    saddle = np.where(interval, contrast[:, y, x], np.inf).min(axis=0)
    evidence = np.minimum(contrast[a, y, x], contrast[b, y, x]) - saddle > floor
    if valid is not None:
        evidence &= ~np.any(interval & ~valid[:, y, x], axis=0)
    overlap[y, x] = evidence
    return (overlap[1:] & overlap[:-1]).any() or (overlap[:, 1:] & overlap[:, :-1]).any()


def _depth_pair(core, contrast, valid, floor, pitch, cfg):
    """Two sustained, independently traceable crests may touch near a crossing."""
    peaks = core.copy()
    peaks[[0, -1]] = False
    peaks[1:-1] &= (contrast[1:-1] > contrast[:-2]) & (contrast[1:-1] > contrast[2:])
    if valid is not None:
        peaks[1:-1] &= valid[:-2] & valid[1:-1] & valid[2:]
    if not np.any(peaks.sum(axis=0) >= 2):
        return
    labels, n = ndi.label(peaks, _CONNECTED)
    if n < 2:
        return
    keys, _ = _shafts(labels, peaks, pitch, cfg)
    if len(keys) != 2:
        return
    first, second = labels == keys[0], labels == keys[1]
    if not _axial_valley(first, second, contrast, valid, floor):
        return
    # Temporary partitions guide tracing only. All foreground voxels
    # participate in the normal final object assignment.
    centers = np.argwhere(first | second)
    points = np.argwhere(core)
    nearest = cKDTree(centers*pitch).query(points*pitch)[1]
    side = np.zeros_like(core)
    side[tuple(points.T)] = second[tuple(centers[nearest].T)]
    pair = []
    for shaft in (core & ~side, side):
        if ndi.label(shaft, _CONNECTED)[1] != 1:
            return
        dt = ndi.distance_transform_edt(np.pad(shaft, 1), sampling=pitch)[1:-1, 1:-1, 1:-1]
        route = supported_path(contrast, shaft, shaft, pitch, cfg, distance=dt)
        if route is None or not acceptable(route, contrast, floor, pitch, cfg):
            return
        pair.append(route)
    # The two faces of a hairpin can also form sustained axial peaks.
    # Preserve a turn when the tips connect through measured foreground
    # within one upper width. Include 26-neighbors even on coarse grids.
    a, b = pair
    for left in a[[0, -1]]:
        for right in b[[0, -1]]:
            delta = left - right
            if np.max(np.abs(delta)) <= 1:
                return
            if (np.linalg.norm(delta * pitch) <= cfg.width_max
                    and _supported_chord(left, right, core, pitch) is not None):
                return
    return side, pair


def _depth_split(components, long, boxes, contrast, valid, floor, pitch, cfg):
    """Restrict axial peak checks to the affected core and one plane of context."""
    if pitch[0] <= max(pitch[1:]) or not 1 <= len(long) <= 2:
        return
    result = None
    for key in long:
        z, y, x = boxes[key-1]
        if z.stop-z.start < 3:
            continue
        box = (slice(max(0, z.start-1), min(len(components), z.stop+1)), y, x)
        roi = None if valid is None else valid[box]
        item = _depth_pair(components[box] == key, contrast[box], roi, floor, pitch, cfg)
        if item is None:
            continue
        if result is not None:  # Multiple unresolved crossings in the same region.
            return
        side, pair = item
        result = key, box, side, [p + [b.start for b in box] for p in pair]
    return result


def _shafts(labels, strong, pitch, cfg, boxes=None):
    """Find the sustained bright components, ignoring short dim islands."""
    extent = max(cfg.min_length, cfg.width_max)
    long = []
    centers = []
    if boxes is None:
        boxes = ndi.find_objects(labels)
    for label, region in enumerate(boxes, 1):
        if region is None:
            continue
        dims = np.array([s.stop-s.start-1 for s in region])
        if np.linalg.norm(dims*pitch) < extent:
            continue
        inside = (labels[region] == label) & strong[region]
        p = np.argwhere(inside)
        if len(p) < 2:
            continue
        if np.linalg.norm(np.ptp(p, axis=0)*pitch) >= extent:
            long.append(label)
            if len(long) > 3:
                break
            centers.append((p.mean(axis=0) + [r.start for r in region])*pitch)
    return long, np.asarray(centers)


def _touches_branch(path, test, components, fixed, pitch, width):
    """Veto an additional branch touching the proposed dim continuation.

    Check the full support of the contacted components. The distance
    between calibrated voxel cells allows a half pitch at either end.
    """
    near = (path[test, None, :] + OFFSETS).reshape(-1, 3)
    inside = np.all((near >= 0) & (near < components.shape), axis=1)
    keys = np.unique(components[tuple(near[inside].T)])
    keys = keys[keys > 0]
    if not len(keys):
        return False
    available = np.zeros(components.max()+1, dtype=bool)
    available[keys] = True
    points = np.argwhere(available[components] & ~fixed)
    if len(points) < 2:
        return False
    curve = path*pitch
    xyz = points*pitch
    nearest = cKDTree(curve).query(xyz)[1]
    delta = np.maximum(0., abs(xyz-curve[nearest]) - pitch)
    stray = points[np.sum(delta*delta, axis=1) > (width/2)**2]
    return _paired_outliers(stray)


def _propose(contrast, components, domain, strong, floor, pitch, cfg, long, xyz, split):
    """Use sustained shafts as anchors and test the full dim interval."""
    if not 2 <= len(long) <= 3:
        return
    distances = np.linalg.norm(xyz[:, None]-xyz, axis=-1)
    i, j = np.unravel_index(np.argmax(distances), distances.shape)
    if i == j or np.count_nonzero(distances == distances[i, j]) != 2:
        return
    if split and (len(long) != 3 or long[3-i-j] not in split):
        return
    side = components == long[3-i-j] if len(long) == 3 else None
    fixed = (components == long[i]) | (components == long[j])
    if np.any(fixed & ~strong):
        # Do not anchor a new bridge at the dim tail of a partial repair.
        bright_arms, _ = ndi.label(fixed & strong, _CONNECTED)
        keys, _ = _shafts(bright_arms, strong, pitch, cfg)
        if len(keys) == 2:
            fixed = (bright_arms == keys[0]) | (bright_arms == keys[1])
    if side is None:
        available = domain
    else:
        available = fixed | (domain & ~ndi.binary_dilation(side, _CONNECTED))
    path = supported_path(contrast, available, fixed, pitch, cfg,
                          floor=floor, axial_refine=True)
    if path is None or not acceptable(path, contrast, floor, pitch, cfg):
        return
    at = tuple(path.T)
    original = components[at]
    if set(original[[0, -1]]) != {long[i], long[j]}:
        return
    bright = strong[at] & fixed[at]
    if any(not _extended(path, bright & (original == long[arm]), pitch, cfg.width_max)
           for arm in (i, j)):
        return
    test = ~fixed[at]
    if not test.any():
        return
    span = _clearance(path, bright, original, contrast, fixed, pitch, floor)
    if not span > 0:
        return
    if side is not None:
        side_points = np.argwhere(side)*pitch
        if cKDTree(side_points).query(path[test]*pitch)[0].min() <= cfg.width_max/2:
            return
    if _touches_branch(path, test, components, fixed, pitch, cfg.width_max):
        return
    return path, test, span


def beside(accepted, routes, contrast, floor, pitch, cfg, n, roi, strong, ridge):
    """Bound each search to a connected positive ridge and a single repair.

    Use the same angular and photometric tests on weak spans. A third
    shaft can participate only in a separately supported depth split.
    """
    if ridge is None or floor <= 0:
        return
    positive = (ridge > 0) & (contrast > 0)
    if roi is not None:
        positive &= roi
    positive |= accepted
    groups, count = ndi.label(positive, _CONNECTED)
    del positive
    occupied = np.bincount(groups[strong & accepted], minlength=count+1)
    hits = np.flatnonzero(occupied*np.linalg.norm(pitch) >= 2*max(cfg.min_length, cfg.width_max))
    hits = hits[hits > 0]
    if not len(hits):
        return
    # Protect groups already assigned multiple routes.
    previous = {}
    for i, route in enumerate(routes):
        key = groups[tuple(route[0])]
        previous[key] = None if key in previous else i
    keys = np.zeros(count+1, groups.dtype)
    keys[hits] = np.arange(1, len(hits)+1)
    for plane in groups:
        plane[:] = keys[plane]
    for number, (key, box) in enumerate(zip(hits, ndi.find_objects(groups)), 1):
        if key in previous and previous[key] is None:
            continue
        domain = groups[box] == number
        core = accepted[box] & domain
        components, count = ndi.label(core, _CONNECTED)
        boxes = ndi.find_objects(components)
        long, xyz = _shafts(components, strong[box], pitch, cfg, boxes)
        if not long or len(long) > 3:
            continue
        split = {}
        offset = np.array([b.start for b in box])
        if key in previous:
            taken = components[tuple(routes[previous[key]][0] - offset)]
            free = [label for label in long if label != taken]
        else:
            free = long
        valid = None if roi is None else roi[box]
        contact = _depth_split(components, free, boxes, contrast[box], valid, floor, pitch, cfg)
        if contact:
            # Keep both paths even when the test for a dim bridge fails.
            shaft, region, side, pair = contact
            components[region][side] = count + 1
            split = {shaft: pair[0], count+1: pair[1]}
            long, xyz = _shafts(components, strong[box], pitch, cfg)
        item = _propose(contrast[box], components, domain, strong[box], floor, pitch, cfg,
                        long, xyz, split)
        if item is not None:
            path, test, span = item
            endpoints = components[tuple(path[[0, -1]].T)]
            path += offset
            keep = key not in previous or _preserved(path, routes[previous[key]], pitch)
            if keep and cylindrical_support(path, test, pitch, contrast, roi, floor, n, cfg, span):
                accepted[tuple(path.T)] = True
                if key in previous:
                    routes[previous[key]] = path
                else:
                    routes.append(path)
                for label in endpoints:
                    split.pop(label, None)
        routes.extend(path + offset for path in split.values())
