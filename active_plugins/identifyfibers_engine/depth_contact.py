"""Reconsider a dim tube suppressed by a stronger neighbor across Z."""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from .volume_ridges import _CONNECTED, acceptable, supported_path


def _straddles(p, q):
    """Ends on opposite sides of a projected secant, invariant to XY pitch."""
    d = p[-1, 1:] - p[0, 1:]
    rel = q[[0, -1], 1:] - p[0, 1:]
    turn = d[0]*rel[:, 1] - d[1]*rel[:, 0]
    return turn[0]*turn[1] < 0


def _overpass(primary, passage, path):
    """A projected intersection in the missing interval with distinct depths."""
    if not (_straddles(path, primary) and _straddles(primary, path)):
        return False
    distance, near = cKDTree(primary[:, 1:]).query(passage[:, 1:], p=np.inf)
    overlap = distance <= 1  # XY cells touching, including by a corner
    if not overlap.any():
        return False
    dz = primary[near[overlap], 0] - passage[overlap, 0]
    return np.all(dz > 0) or np.all(dz < 0)



def _independent(primary, path, missing, signal, floor, spacing, width, roi):
    """Screen visible spillover of the brighter tube at the crossing.

    Estimate the fraction of its contrast present at the candidate Z offset
    on both sides, between one radius and one width away. Test the residual
    against the original half-height notch rule with the measured noise
    margin. This is a veto only. Measured intensities are never corrected.
    """
    passage = path[missing]
    d, nearest = cKDTree(primary[:, 1:]*spacing[1:]).query(passage[:, 1:]*spacing[1:])
    i = np.argmin(d)
    j = nearest[i]
    dz = passage[i, 0] - primary[j, 0]
    if not dz:
        return False
    axis = np.linalg.norm((primary-primary[j])*spacing, axis=1)
    axis *= np.sign(np.arange(len(primary))-j)
    spill = 0.
    for sign in (-1, 1):
        p = primary[(axis*sign >= width/2) & (axis*sign <= width)]
        q = p.copy()
        q[:, 0] += dz
        valid = (q[:, 0] >= 0) & (q[:, 0] < len(signal))
        p, q = p[valid], q[valid]
        if roi is not None:
            valid = roi[tuple(q.T)]
            p, q = p[valid], q[valid]
        if not len(p):
            return False
        source, adjacent = signal[tuple(p.T)], signal[tuple(q.T)]
        if not (np.all(source > 0) and np.isfinite(source).all()
                and np.isfinite(adjacent).all()):
            return False
        spill = max(spill, np.median(adjacent/source))
    near, far = missing[0], missing[-1]+1
    values = signal[tuple(path.T)]
    base = min(np.median(values[:near]), np.median(values[far:]))
    residual = signal[tuple(passage[i])] - spill*signal[tuple(primary[j])]
    return residual > floor + base/2

def recover_depth(signal, valid, core, spacing, cfg, floor, roi=None):
    """Require two independent tubes from exactly three extended components.

    valid is an existing Sato/contrast group. Every added voxel must pass its
    existing thresholds and the local bright-side rule in its own plane.
    A brighter competing tube in the original Z neighborhood must account
    for the missing support. No path may reuse another tube's core.
    """

    if spacing[0] <= min(spacing[1:]) or not np.any(valid & ~core):
        return
    labels, count = ndi.label(core, _CONNECTED)
    if count < 3:
        return
    long = []
    for index, box in enumerate(ndi.find_objects(labels), 1):
        extent = np.array([b.stop-b.start-1 for b in box])*spacing
        if np.linalg.norm(extent) >= cfg.width_max:
            long.append(index)
            if len(long) > 3:
                return
    if len(long) != 3:
        return

    radius = np.sqrt(cfg.width_min*cfg.width_max)/2
    size = 2*np.ceil(radius/spacing).astype(int)+1
    xy = (1, *size[1:])
    if roi is not None and not roi.all():
        high = ndi.maximum_filter(np.where(roi, signal, -np.inf), size=xy)
        low = ndi.minimum_filter(np.where(roi, signal, np.inf), size=xy)
    else:
        high = ndi.maximum_filter(signal, size=xy)
        low = ndi.minimum_filter(signal, size=xy)
    extra = valid & ~core & ((high-signal) <= (signal-low))
    if not extra.any():
        return
    solution = None
    for i in long:
        j, k = (b for b in long if b != i)
        rest = (labels == j) | (labels == k)
        path = supported_path(signal, rest | extra, rest, spacing, cfg, floor=floor)
        if path is None or not acceptable(path, signal, floor, spacing, cfg):
            continue
        missing = np.flatnonzero(~rest[tuple(path.T)])
        if not len(missing) or missing[-1]-missing[0]+1 != len(missing):
            continue
        passage = path[missing]
        other = labels == i
        maximum = ndi.maximum_filter(np.where(other, signal, -np.inf), size=size)
        if not np.all(maximum[tuple(passage.T)] > signal[tuple(passage.T)]):
            continue
        distance = ndi.distance_transform_edt(np.pad(other, 1), sampling=spacing)
        primary = supported_path(signal, other, other, spacing, cfg,
                                 distance=distance[1:-1, 1:-1, 1:-1])
        if primary is None or not acceptable(primary, signal, floor, spacing, cfg):
            continue
        if (_overpass(primary, passage, path)
                and _independent(primary, path, missing, signal, floor, spacing,
                                 cfg.width_max, roi)):
            if solution is not None:  # Competing explanations remain ambiguous.
                return
            solution = [primary, path]
    return solution


def crossed_cores(mask, contrast, floor, spacing, cfg):
    """Recheck two resolved bright lobes behind a single 3D contact."""
    # Half-height classifies the bright cores only. Retain the entire
    # foreground for the eventual intensity/volume partition.
    core = mask & (contrast >= contrast[mask].max()/2)
    labels, count = ndi.label(core, _CONNECTED)
    if count != 2:
        return
    pair = []
    for index in (1, 2):
        tube = labels == index
        distance = ndi.distance_transform_edt(np.pad(tube, 1), sampling=spacing)
        path = supported_path(contrast, tube, tube, spacing, cfg,
                              distance=distance[1:-1, 1:-1, 1:-1])
        if path is None or not acceptable(path, contrast, floor, spacing, cfg):
            return
        pair.append(path)
    p, q = pair
    if not (_straddles(p, q) and _straddles(q, p)):
        return
    # Both projected tips must lie outside the overlap along each path.
    for x,y in ((p,q),(q,p)):
        distance, near = cKDTree(y[:,1:]).query(x[:,1:],p=np.inf)
        if np.any(distance[[0,-1]] <= 1):
            return
        common = distance <= 1
        if not common.any():  # Intersecting secants alone do not imply a contact.
            return
        gap = x[common,0] - y[near[common],0]
        if not (np.all(gap>0) or np.all(gap<0)):
            return
    # Do not turn an actual side arm into part of the two cores.
    if not _within_envelope(np.concatenate(pair), np.argwhere(mask), spacing, cfg.width_max):
        return
    return pair


def _within_envelope(path, point, spacing, width):
    """A recorded boundary cell must intersect the physically allowed tube.

    Check distances from cells to centerline samples. Near the sampling
    limit a point on the continuous centerline could lie anywhere in its
    voxel. For this ambiguity use the minimum distance between calibrated
    cells, a half-pitch allowance for each side. Check all nearby samples
    since minimum center-to-center and cell-to-cell distances may differ.
    """
    curve = path * spacing
    xyz = point * spacing
    index = cKDTree(curve)
    _, nearest = index.query(xyz)
    delta = np.maximum(0., np.abs(xyz-curve[nearest]) - spacing)
    radius = width / 2
    outside = np.einsum("ij,ij->i", delta, delta) > radius**2
    for row in xyz[outside]:
        near = index.query_ball_point(row, radius + np.linalg.norm(spacing))
        if not near:
            return False
        dist = np.maximum(0., np.abs(row-curve[near]) - spacing)
        if np.min(np.einsum("ij,ij->i", dist, dist)) > radius**2:
            return False
    return True
