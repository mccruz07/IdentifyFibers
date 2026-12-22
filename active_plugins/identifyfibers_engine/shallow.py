"""A narrow, isolated crossing can lose its terminal arms during thinning.

Test a pair of continuous tubes directly against transverse sections before
thinning. A positive result is only a geometric interpretation. A constant
shared stem, a persistent central split or missing terminal lobes leave the
component to the standard graph tracer.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree


def _lobes(sections, rows, axis):
    """Find two resolved lobes at one end of an elongated component.

    A disconnected section is direct evidence. For connected lobes, require
    a dip between two maxima of projected occupancy in successive sections.
    """
    previous = None
    for row in rows:
        profile = sections[row].sum(axis=1-axis)
        nz = np.flatnonzero(profile)
        if len(nz) < 2:
            continue
        mid = (nz[0] + nz[-1]) // 2
        a = np.argmax(profile[:mid+1])
        b = mid + 1 + np.argmax(profile[mid+1:])
        if b-a < 2 or min(profile[a], profile[b]) <= profile[a+1:b].min():
            continue
        labels, count = ndi.label(sections[row], np.ones((3, 3)))
        if count > 2:
            continue
        if count == 2:
            p, q = [np.argwhere(labels == k).mean(axis=0) for k in (1, 2)]
            if q[axis] < p[axis]:
                p, q = q, p
        else:
            valley = a + 1 + np.argmin(profile[a+1:b])
            xy = np.argwhere(sections[row])
            p = xy[xy[:, axis] < valley].mean(axis=0)
            q = xy[xy[:, axis] > valley].mean(axis=0)
        if q[axis] - p[axis] < 2:
            continue
        if previous is not None and abs(previous[0] - row) == 1:
            return previous
        if count == 2:
            return row, p, q
        previous = row, p, q


def _sample_pair(sections, rows, pos, axis, transverse):
    """Pick supported cells in transverse order, allowing a true point crossing."""
    targets = np.rint(pos).astype(int)
    if np.any(targets < 0) or np.any(targets >= sections.shape[1:]):
        return
    good = sections[rows, targets[:, :, 0], targets[:, :, 1]].all(axis=0)
    expected = pos[1, :, axis] - pos[0, :, axis]
    good &= (targets[1, :, axis] - targets[0, :, axis])*expected > 0
    for i in np.flatnonzero(~good):
        voxel = np.argwhere(sections[rows[i]])
        delta = np.abs(voxel[None, :, :] - pos[:, i, None, :])
        # Only the corners of the cell containing a proposed center are
        # admissible. This also bounds the joint cost array to 4 x 4.
        candidates = [np.flatnonzero(d.max(axis=1) < 1) for d in delta]
        if not all(len(c) for c in candidates):
            return
        x, y = candidates
        costs = np.sum((delta*transverse)**2, axis=2)
        pair = costs[0, x, None] + costs[1, y]
        if expected[i]:
            order = voxel[y, axis] - voxel[x, axis, None]
            pair[order * expected[i] <= 0] = np.inf
        a, b = np.unravel_index(np.argmin(pair), pair.shape)
        if not np.isfinite(pair[a, b]):
            return
        targets[:, i] = voxel[[x[a], y[b]]]
    if np.max(np.abs(np.diff(targets, axis=1))) <= 1:
        return targets


def _native(mask, spacing, angle_limit, reach):
    """Test for distinct tips, symmetric taper and supported through paths.

    Slice perpendicular to the longest sampled axis. Express variance,
    direction and radial support in physical units. Require room for two
    terminal windows and a central window of one expected width each.
    """
    major = int(np.argmax(mask.shape))
    spacing = np.asarray(spacing)
    span = spacing[major]*(mask.shape[major]-1)
    if span <= 3*reach or angle_limit <= 0 or reach <= 0:
        return
    width = int(np.ceil(reach / spacing[major]))
    sections = np.moveaxis(mask, major, 0)
    n = len(sections)
    j = (n - width) // 2
    if j <= width:
        return
    transverse = np.delete(spacing, major)
    # Two candidate tubes cannot occupy more than their enclosing boxes.
    # Reject crowded networks before allocating coordinates for every voxel.
    radius = np.floor(.5 + reach / (2*transverse))
    counts = np.count_nonzero(sections, axis=(1, 2))
    if not counts.all() or counts.max() > 2*np.prod(2*radius + 1):
        return
    ijk = np.argwhere(sections)
    k = ijk[:, 0]
    centers = np.column_stack([np.bincount(k, weights=b)/counts for b in ijk[:, 1:].T])
    xyz = (ijk[:, 1:] - centers[k])*transverse
    widths = np.column_stack([np.bincount(k, weights=b*b)/counts for b in xyz.T])
    mid = np.median(widths[j:j+width], axis=0)
    change = np.minimum(np.median(widths[:width], axis=0),
                        np.median(widths[-width:], axis=0)) - mid
    axis = int(np.argmax(change))
    if change[axis] <= transverse[axis]**2 / 12:
        return
    left = _lobes(sections, range(width), axis)
    right = _lobes(sections, range(n-1, n-1-width, -1), axis)
    if left is None or right is None:
        return
    start, p, q = left
    end, r, s = right
    # Test a reversal of transverse order. Both sides must agree on the
    # direction of separation, and the two secants must form a shallow X.
    a, b = (q-p)*transverse, (s-r)*transverse
    if a @ b <= 0:
        return
    u = np.r_[(s-p)*transverse, (end-start)*spacing[major]]
    v = np.r_[(r-q)*transverse, (end-start)*spacing[major]]
    if u @ v < np.cos(np.deg2rad(angle_limit))*np.linalg.norm(u)*np.linalg.norm(v):
        return
    lateral = (a+b)/np.linalg.norm(a+b)
    variance = np.bincount(k, weights=(xyz @ lateral)**2)/counts
    # A quantized coordinate has variance pitch^2 / 12. Require growth
    # above this scale from the middle outwards on *both* flanks.
    quant = ((transverse*lateral)**2).sum()/12
    waist = np.median(variance[j:j+width])
    for flank in (variance[start:j], variance[j+width:end][::-1]):
        half = len(flank)//2
        if (not half or np.median(flank) <= waist + quant or
                np.median(flank[:half]) <= np.median(flank[half:]) + quant):
            return
    if _lobes(sections, range(j, j+width), axis) is not None:
        return
    for section in sections[j:j+width]:
        if ndi.label(section, np.ones((3, 3)))[1] != 1:
            return
    # Smooth centroid jitter by one sampled section. The two trajectories
    # follow common bending and reverse order once through the waist.
    rows = np.arange(start, end+1)
    t = np.linspace(0, 1, len(rows))[:, None]
    offset = (1-t)*(q-p)/2 - t*(s-r)/2
    centers[start] = (p+q)/2
    centers[end] = (r+s)/2
    center = ndi.gaussian_filter1d(centers[rows], 1., axis=0, mode="nearest")
    pos = np.stack([center-offset, center+offset])
    targets = _sample_pair(sections, rows, pos, axis, transverse)
    if targets is None:
        return
    # A separate side arm must not be hidden inside this pair. Every
    # measured voxel cell must intersect at least one expected tube.
    along = np.clip(k-start, 0, end-start)
    extras = np.maximum(np.abs(ijk[:, 1:] - targets[:, along]) - .5, 0) * transverse
    outside = np.maximum(np.abs(k-start-along) - .5, 0)*spacing[major]
    if np.max(np.min(np.sum(extras**2, axis=2), axis=0) + outside**2) > (reach/2)**2:
        return
    return [np.insert(tips, major, rows, axis=1) for tips in targets]

def _cap_arms(vox, axial, lateral, pitch, reach):
    """Estimate two distal arm centers and the distance to their rounded ends."""
    cap = np.flatnonzero(axial >= axial.max() - reach)
    # The two tips must be separated by a vacant strip in the distal half.
    distal = cap[axial[cap] >= axial.max() - reach/2]
    y = np.sort(lateral[distal])
    gaps = np.flatnonzero(np.diff(y) > pitch)
    if len(gaps) != 1:
        return
    split = (y[gaps[0]] + y[gaps[0]+1])/2
    centers, shifts = [], []
    for sign in (-1, 1):
        ids = cap[(lateral[cap]-split)*sign > 0]
        tip = axial[ids]
        if np.ptp(tip) < reach/2:
            return
        centers.append(vox[ids].mean(axis=0))
        # The arm centroid lies inside the tube. Extend to one observed
        # transverse radius from its end, along the fitted secant.
        radius = np.ptp(lateral[ids])/2
        shifts.append(max(0., tip.max()-radius-tip.mean()))
    return np.array(centers), np.array(shifts)


def _pinched(axial, lateral, spacing, axis, normal, reach):
    """Require bilateral taper beyond the variance of coordinate rounding."""
    pitch = np.linalg.norm(axis * spacing)
    quant = np.sum((normal * spacing)**2)/12
    k = np.floor(axial/pitch + .5).astype(int)
    k -= k.min()
    count = np.bincount(k)
    if not count.all():
        return False
    average = np.bincount(k, weights=lateral)/count
    var = np.bincount(k, weights=(lateral-average[k])**2)/count
    offset = (np.arange(len(var)) - (len(var)-1)/2)*pitch
    waist = np.abs(offset) < reach/2
    if not waist.any():
        return False
    center = np.median(var[waist])
    # Quantized oblique slices can alternate between thin and thick.
    # Confirm taper independently on all voxels pooled within each zone.
    middle = np.abs(axial) <= reach/2
    if not middle.any():
        return False
    pooled = np.var(lateral[middle])
    length = np.ptp(axial)
    for sign in (-1, 1):
        x = sign * offset
        inner = (x > reach/2) & (x < length/4)
        outer = (x >= length/4) & (x < length/2 - reach/2)
        if not (inner.any() and outer.any()):
            return False
        zone = (sign*axial > reach/2) & (sign*axial < length/4)
        if not zone.any() or np.var(lateral[zone]) <= pooled + quant:
            return False
        inside = np.median(var[inner])
        if inside <= center + quant or np.median(var[outer]) <= inside + quant:
            return False
    return True


def _on_cloud(cloud, spacing, a, b):
    """Rasterize the candidate chord on its own measured voxels only."""

    n = int(np.ceil(np.abs(b-a).max())) + 1
    targets = np.linspace(a, b, n)
    tree = cKDTree(cloud * spacing)
    _, nearest = tree.query(targets * spacing)
    path = cloud[nearest]
    if np.any(np.abs(path-targets) > 1):
        return
    # A diagonal step can miss one occupied cell after rounding. Require
    # an observed common neighbor, otherwise leave the graph unchanged.
    gaps = np.flatnonzero(np.max(np.abs(np.diff(path, axis=0)), axis=1) > 1)
    if len(gaps):
        additions = []
        for j in gaps:
            lo, hi = path[j:j+2]
            mid = (lo+hi)/2
            local = cloud[tree.query_ball_point(mid*spacing, np.linalg.norm(spacing))]
            valid = np.all((np.abs(local-lo) <= 1) & (np.abs(local-hi) <= 1), axis=1)
            if not valid.any():
                return
            target = (targets[j]+targets[j+1])/2
            costs = np.sum(((local[valid]-target)*spacing)**2, axis=1)
            additions.append(local[valid][costs.argmin()])
        path = np.insert(path, gaps+1, additions, axis=0)
    step = np.r_[True, np.any(np.diff(path, axis=0), axis=1)]
    path = path[step]
    if len(path) > 1 and len(np.unique(path, axis=0)) == len(path):
        return path


def _slanted(mask, spacing, angle_limit, reach):
    """Project measured points onto the physical axes of a staggered X."""
    extent = (np.array(mask.shape)-1)*spacing
    # Reject dense components before allocating a coordinate cloud.
    radius = np.floor(.5 + reach/(2*spacing))
    windows = np.ceil(np.linalg.norm(extent)/reach)
    if mask.sum() > 2*np.prod(1+2*radius)*windows:
        return
    vox = np.argwhere(mask)
    if len(vox) < 4:
        return
    xyz = vox*spacing
    xyz -= xyz.mean(axis=0)
    _, basis = np.linalg.eigh(xyz.T @ xyz)
    axis, normal = basis[:, 2], basis[:, 1]
    axial, lateral = xyz @ axis, xyz @ normal
    if np.ptp(axial) < 3*reach:
        return
    axial -= (axial.min()+axial.max())/2
    pitch = np.linalg.norm(spacing*normal)
    left = _cap_arms(vox, -axial, lateral, pitch, reach)
    if left is None:
        return
    right = _cap_arms(vox, axial, lateral, pitch, reach)
    if right is None or not _pinched(axial, lateral, spacing, axis, normal, reach):
        return
    a, left_shift = left
    b, right_shift = (v[::-1] for v in right)
    d = (b-a)*spacing
    limit = np.cos(np.deg2rad(angle_limit))*np.linalg.norm(d[0])*np.linalg.norm(d[1])
    if d[0] @ d[1] < limit:
        return
    slope = (b-a)/(d @ axis)[:, None]
    a -= slope*left_shift[:, None]
    b += slope*right_shift[:, None]

    # A third branch must not disappear into the proposed pair. Each
    # foreground cell must intersect one of the two physical envelopes.
    scores = []
    supported = np.zeros(len(vox), bool)
    for start, delta in zip(a, (b-a)*spacing):
        offset = (vox-start)*spacing
        t = np.clip((offset @ delta)/(delta @ delta), 0, 1)
        dev = offset - t[:, None]*delta
        scores.append((dev**2).sum(axis=1))
        cell = np.maximum(np.abs(dev)-spacing/2, 0)
        supported |= np.sum(cell**2, axis=1) <= (reach/2)**2
    if not supported.all():
        return
    score = np.array(scores)
    owner = score.argmin(axis=0)
    # Only a single crossing voxel may be available to both paths.
    shared = np.argmin(score.sum(axis=0))
    paths = []
    for i in range(2):
        ids = owner == i
        ids[shared] = True
        path = _on_cloud(vox[ids], spacing, a[i], b[i])
        if path is None:
            return
        paths.append(path)
    return paths

def recover(mask, spacing, angle_limit, reach):
    """Oblique traces with room for three windows need tilted sections."""
    spacing = np.asarray(spacing, float)
    if angle_limit <= 0 or reach <= 0:
        return
    extent = (np.asarray(mask.shape)-1)*spacing
    if np.count_nonzero(extent > 3*reach) >= 2:
        return _slanted(mask, spacing, angle_limit, reach)
    return _native(mask, spacing, angle_limit, reach)
