"""Search for a bent, dim continuation beside a separate short shaft."""

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from .volume_ridges import _CONNECTED, acceptable, supported_path
from .volume_profile import _clearance, _preserved, cylindrical_support
from .volume_fade import _extended


def _propose(contrast, core, domain, strong, floor, pitch, cfg):
    """Require two opposed arms and independent support for the bystander."""
    components, count = ndi.label(core, _CONNECTED)
    if count < 3:
        return
    long = []
    centers = []
    for label, region in enumerate(ndi.find_objects(components), 1):
        inside = (components[region] == label) & strong[region]
        p = np.argwhere(inside)
        if len(p) < 2:
            continue
        if np.linalg.norm(np.ptp(p, axis=0)*pitch) >= max(cfg.min_length, cfg.width_max):
            long.append(label)
            if len(long) > 3:
                return
            centers.append((p.mean(axis=0) + [r.start for r in region])*pitch)
    if len(long) != 3:
        return
    xyz = np.array(centers)
    distances = np.linalg.norm(xyz[:, None]-xyz, axis=-1)
    i, j = np.unravel_index(np.argmax(distances), (3, 3))
    if i == j or np.count_nonzero(distances == distances[i, j]) != 2:
        return
    k = 3-i-j
    # Only search outside the side object's immediate neighborhood.
    side = components == long[k]
    fixed = core & ~side
    available = domain & ~ndi.binary_dilation(side, _CONNECTED)
    path = supported_path(contrast, available, fixed, pitch, cfg, floor=floor)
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
    span = _clearance(path, bright, original, contrast, fixed, pitch, floor)
    if span <= 0 or not test.any():
        return
    # The companion must not supply the center of the missing section.
    side_points = np.argwhere(side)*pitch
    if cKDTree(side_points).query(path[test]*pitch)[0].min() <= cfg.width_max/2:
        return
    return path, test, span


def beside(accepted, routes, contrast, floor, pitch, cfg, n, roi, strong, ridge):
    """Bound each search to a connected positive ridge and a single repair.

    No turn or intensity test is relaxed. The third object is protected
    even if its orientation differs from the two candidate arms in depth.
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
    hits = np.flatnonzero(occupied*np.linalg.norm(pitch) >= 3*max(cfg.min_length, cfg.width_max))
    hits = hits[hits > 0]
    if not len(hits):
        return
    # Do not chain repairs or take a component already split into two paths.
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
        item = _propose(contrast[box], accepted[box] & domain, domain, strong[box],
                        floor, pitch, cfg)
        if item is None:
            continue
        path, test, span = item
        path += [b.start for b in box]
        if key in previous and not _preserved(path, routes[previous[key]], pitch):
            continue
        if not cylindrical_support(path, test, pitch, contrast, roi, floor, n, cfg, span):
            continue
        accepted[tuple(path.T)] = True
        if key in previous:
            routes[previous[key]] = path
        else:
            routes.append(path)
