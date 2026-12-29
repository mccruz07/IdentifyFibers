"""Support isolated fading 3D tubes with an additional, clipped signal test.

No endpoints are extrapolated. The candidate bridge must stay within measured
positive contrast and a positive Sato response. Reuse the angle and single-tube
checks on each proposed path, after excluding preexisting accepted routes.
"""
import numpy as np
from scipy import ndimage as ndi

from .volume_geometry import gaussian_volume
from .volume_ridges import _CONNECTED, acceptable, supported_path
# Preserve the original import paths for the optical and angle audits.
from .volume_ridges import (
    _above_tails as _above_tails,
    allowed_turns as allowed_turns,
    unresolved_notch as unresolved_notch,
)


def _kernel(sigma):
    if sigma == 0:
        return np.ones(1)
    # Match the default finite support used by scipy.ndimage.gaussian_filter.
    r = int(4 * sigma + .5)
    k = np.exp(-.5 * (np.arange(-r, r + 1)/sigma)**2)
    return k / k.sum()


def pooled_support(contrast, valid, floor, spacing, cfg, n):
    """Test local contrast at the middle Sato scale without leaking bright tips.

    Limit positive evidence per sample to the existing contrast floor.
    Propagate the effective scale (cutoff / 3) through the *composed* discrete kernels
    (variance scales with squared kernel norm for independent input noise).
    Clipping only lowers the positive response. This is a screen, not a
    calibrated probability, especially in spatially correlated background.
    """
    small = (cfg.width_min/2) / spacing
    middle = np.sqrt(cfg.width_min * cfg.width_max)/2 / spacing
    extra = np.sqrt(np.maximum(0., middle**2 - small**2))
    sigma = floor/3
    # Effective independent sample count for the normalized smoothing
    # kernel: its summed autocorrelation volume is 1 / ||kernel||^2.
    # Use this proxy for pooled support only. Seeds use the unpooled n.
    resels = float(n)
    for a, b in zip(small, extra):
        k = _kernel(a)
        gain = np.linalg.norm(np.convolve(k, _kernel(b)))
        resels *= gain**2
        sigma *= gain / np.linalg.norm(k)
    if resels < 2:  # Not enough effective samples to support two anchors.
        return np.zeros_like(contrast, dtype=bool)
    clipped = np.minimum(contrast, floor)
    if valid is not None:
        clipped[~valid] = 0.
    gaussian_volume(clipped, extra, mode='constant', output=clipped)
    return clipped > sigma * np.sqrt(2 * np.log(resels))


def link_fades(accepted, routes, contrast, floor, spacing, cfg, n, valid,
               strong, possible, signal, groups, anchors, taken, *, ridge=None):
    """Retry only disjoint groups with two strong, extended original anchors."""
    if floor <= 0 or np.count_nonzero(anchors) < 2:
        return
    extra = (contrast > 0) & ~signal & ~accepted
    # The lower Otsu cutoff can truncate a real signal trough between
    # high-contrast anchors. A positive ridge plus pooled support is
    # required for each extra voxel, even below that cutoff.
    extra &= (ridge > 0) if ridge is not None else possible
    if valid is not None:
        extra &= valid
    if not extra.any():
        return
    extra &= pooled_support(contrast, valid, floor, spacing, cfg, n)
    if not extra.any():
        return
    extra |= accepted | signal
    enlarged, nregions = ndi.label(extra, _CONNECTED)
    del extra
    # Require different bright components. A noise island or a previously
    # reconstructed path cannot act as the second anchor of an extension.
    target = np.zeros(len(anchors), dtype=int)
    target[groups[strong]] = enlarged[strong]
    multiplicity = np.bincount(target[anchors], minlength=nregions+1)
    multiplicity[target[taken]] = 0
    multiplicity[0] = 0
    keys = np.flatnonzero((multiplicity == 2) | (multiplicity == 3))
    if not len(keys):
        return
    boxes = ndi.find_objects(enlarged, max_label=nregions)
    for key in keys:
        box = boxes[key-1]
        component = enlarged[box] == key
        fixed = component & accepted[box]
        # A third independently resolved shaft can touch only the dim
        # support halo. It cannot supply any voxels of the joining path.
        candidate = _lateral(contrast[box], component, fixed, strong[box],
                             spacing, cfg, floor)
        if candidate is not None:
            accepted[box][tuple(candidate.T)] = True
            routes.append(candidate + [s.start for s in box])
            continue
        if multiplicity[key] != 2:
            continue
        path = supported_path(contrast[box], component, fixed, spacing, cfg,
                              floor=floor)
        if path is None or not acceptable(path, contrast[box], floor, spacing, cfg):
            continue
        original = groups[box][tuple(path.T)]
        ends = original[[0, -1]]
        if ends[0] == ends[1] or not anchors[ends].all():
            continue
        # Demand a sustained strong segment at both ends, not a single
        # bright voxel in an otherwise weak candidate.
        bright = strong[box][tuple(path.T)]
        if not all(_extended(path, bright & (original == end), spacing, cfg.width_max)
                   for end in ends):
            continue
        accepted[box][tuple(path.T)] = True
        routes.append(path + [s.start for s in box])


def _extended(path, mask, spacing, width):
    """A continuous strong arm must extend by one physical width."""
    runs = np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)
    return any(np.linalg.norm((path[b-1] - path[a]) * spacing) >= width
               for a, b in runs)


def _lateral(signal, domain, core, strong, spacing, cfg, floor):
    """Check whether two disjoint shafts flank a separate lateral neighbor."""
    labels, count = ndi.label(core, _CONNECTED)
    if count < 3:
        return
    # Label only once, including short pieces. Scan strong support boxes in
    # linear time and stop on ambiguous neighborhoods with more than three
    # sustained shafts. Never select a target count from the output.
    extent = max(cfg.min_length, cfg.width_max)
    boxes = ndi.find_objects(np.where(strong, labels, 0), max_label=count)
    shafts = []
    for key, box in enumerate(boxes, 1):
        if box is None:
            continue
        span = np.array([s.stop-s.start-1 for s in box]) * spacing
        if np.linalg.norm(span) >= extent:
            shafts.append(key)
            if len(shafts) > 3:
                return
    if len(shafts) != 3:
        return
    points = [np.argwhere((labels == k) & strong) * spacing for k in shafts]
    means = np.array([x.mean(0) for x in points])
    # The outer ends must be ordered with an open longitudinal gap.
    # The remaining shaft must lie alongside it with a compatible axis.
    distances = np.linalg.norm(means[:, None, :]-means[None, :, :], axis=2)
    i, j = np.unravel_index(np.argmax(distances), distances.shape)
    if i == j:
        return
    k = 3-i-j
    axis = (means[j]-means[i]) / distances[i, j]
    low, high = (points[i] @ axis).max(), (points[j] @ axis).min()
    if not low < means[k] @ axis < high:
        return
    offsets = points[k]-means[k]
    vals, vecs = np.linalg.eigh(offsets.T @ offsets)
    if vals[-1] <= vals[-2] or abs(vecs[:, -1] @ axis) < np.cos(np.deg2rad(cfg.max_angle)):
        return
    # The exclusion here only defines the path search. No observation is
    # dropped from the accepted mask, intensity or volume measurements.
    side = labels == shafts[k]
    fixed = core & ~side
    allowed = domain & ~ndi.binary_dilation(side, _CONNECTED)
    path = supported_path(signal, allowed, fixed, spacing, cfg, floor=floor)
    if path is None or not acceptable(path, signal, floor, spacing, cfg):
        return
    at = tuple(path.T)
    if set(labels[at][[0, -1]]) != {shafts[i], shafts[j]}:
        return
    if any(not _extended(path, strong[at] & (labels[at] == shafts[x]),
                         spacing, cfg.width_max) for x in (i, j)):
        return
    # Keep a full measured radius beyond the side core in the weak neck.
    radius = ndi.distance_transform_edt(np.pad(side, 1), sampling=spacing).max()
    clearance = ndi.distance_transform_edt(~side, sampling=spacing)[at]
    if np.any(clearance[~fixed[at]] <= radius):
        return
    return path
