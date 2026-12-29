"""Resolve two sustained crests in a single 3D hysteresis group.

The moving frame suggests candidate voxels, never a measured arc. The
path search is confined to native positive-signal, positive-ridge samples.
There is no training data, optical calibration or reference count here.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.special import ndtri

from .geodesic import shortest_path
from .volume_fade import _kernel
from .volume_geometry import OFFSETS
from .volume_ridges import _ends, acceptable, allowed_turns, turn_span


def _refine(a, points):
    """Local quadratic maximum, used only to locate the transverse frame."""
    result = points.astype(float)
    top = a[tuple(points.T)]
    for j in (1, 2):
        d = np.eye(3, dtype=int)[j]
        lo = a[tuple(np.maximum(points-d, 0).T)]
        hi = a[tuple(np.minimum(points+d, np.array(a.shape)-1).T)]
        curve = (top-lo) + (top-hi)
        result[:, j] += np.divide(.5*(hi-lo), curve, out=np.zeros_like(top),
                                  # A boundary peak has no second neighbor.
                                  # Retain its observed coordinate.
                                  where=(curve > 0) & (points[:, j] > 0)
                                  & (points[:, j] < a.shape[j]-1))
    return result[:, 1:]


def _converging(idx, base):
    """Veto a common intersection within the unresolved interval.

    In the cross-section frame, the displacement of an X approaches zero
    from each side. Compute its joint least-squares minimum, allowing for
    one half voxel of positional uncertainty for each crest.
    """
    split = 1 + np.argmax(np.diff(idx))
    left, right = idx[split-1:split+1]
    if right-left <= 1 or min(split, len(idx)-split) < 2:
        return False
    delta = base[:, 1]-base[:, 0]
    time = idx-left
    lines = [np.polyfit(time[part], delta[part], 1)
             for part in (slice(split), slice(split, None))]
    slopes, offsets = np.concatenate(lines, axis=1)
    power = slopes @ slopes
    if power == 0:
        return False
    t = -(slopes @ offsets)/power
    if 0 <= t <= right-left and np.max(abs(slopes*t+offsets)) <= 1:
        return True
    # Independent predictions may cross at different positions inside
    # the same unresolved interval when the two flanks bend.
    m, b = slopes.reshape(2, 2), offsets.reshape(2, 2)
    denom = (m*m).sum(1)
    if np.any(denom == 0):
        return False
    times = -(m*b).sum(1)/denom
    return (np.all((0 <= times) & (times <= right-left))
            and np.max(abs(m*times[:, None]+b)) <= 1)


def _outside(points, tracks, pitch, width):
    """Test both envelopes in physical space, including neighboring planes."""
    delta = points[:, 1:] - tracks[:, points[:, 0]]
    outside = np.maximum(0., abs(delta)-.5) * pitch[1:]
    far = np.min(np.sum(outside**2, axis=2), axis=0) > (width/2)**2
    if far.any():
        near = np.column_stack((np.tile(np.arange(tracks.shape[1]), 2),
                                tracks.reshape(-1, 2)))
        tree = cKDTree(near*pitch)
        p = points[far]
        match = near[tree.query(p*pitch)[1]]
        offset = np.maximum(0., abs(p-match)-.5)*pitch
        if np.any(np.sum(offset**2, axis=1) > (width/2)**2):
            return True
    return False


def _return_at_tip(a, core, observed, idx, weaker, valley, scale):
    """Recognize a U-turn by its bridge at only one end of the pair.

    Inspect the upper level set halfway from the local saddle to the less
    bright crest. Both sides must remain separate near the center. A return
    in one terminal half favors the existing connected tracing.
    """
    level = (np.median(weaker) + max(0., np.median(valley))) / 2
    mid = (idx[0]+idx[-1])/2
    keep = core & (a >= level)

    def bridge(first, last):
        first = max(0, int(np.ceil(first)))
        last = min(len(a)-1, int(np.floor(last)))
        use = np.flatnonzero((idx >= first) & (idx <= last) & (weaker >= level))
        if not len(use):
            return None
        pos = observed[use[np.argmin(abs(idx[use]-mid))]].copy()
        pos[:, 0] -= first
        ids = ndi.label(keep[first:last+1], np.ones((3, 3, 3), bool))[0]
        left, right = ids[tuple(pos.T)]
        return bool(left and left == right)

    if bridge(mid-scale/2, mid+scale/2) is not False:
        return False
    front, back = bridge(0, mid), bridge(mid, len(a)-1)
    # Require the bridge to be local to the tip. A chance contact
    # somewhere in the long proximal arm is not a return.
    return (front is not None and back is not None and front != back
            and bridge(0, idx[0]+scale) == front
            and bridge(idx[-1]-scale, len(a)-1) == back)


def _tracks(a, core, spacing, step, cfg):
    """Estimate two local axes, retaining their transverse order.

    Require a stable pair over at least half the observed span, with
    samples near both ends. Reject flat plateaus and collapsing pairs.
    Local sampling, rather than an intensity split, sets spatial precision.
    """
    first, last = np.flatnonzero(core.any(axis=(1, 2)))[[0, -1]]
    span = last-first+1
    peaks = core & (a == ndi.maximum_filter(a, (1, 3, 3)))
    idx = np.flatnonzero(peaks.sum((1, 2)) >= 2)
    if len(idx)*2 < span or len(idx) < 2:
        return
    pts = np.argwhere(peaks)
    pts = pts[np.lexsort((-a[tuple(pts.T)], pts[:, 0]))]
    start = np.searchsorted(pts[:, 0], idx)
    observed = pts[start[:, None] + np.arange(2)]
    diff = observed[:, 1, 1:] - observed[:, 0, 1:]
    axis = np.argmax(np.median(abs(diff), axis=0))
    reverse = diff[:, axis] < 0
    observed[reverse] = observed[reverse, ::-1]
    diff[reverse] *= -1
    delta = np.median(diff, axis=0)
    error = np.linalg.norm((diff-delta)*spacing[1:], axis=1)
    distance = np.linalg.norm(delta*spacing[1:])
    stable = (diff[:, axis] >= 2) & (error <= max(distance/2, max(spacing[1:])))
    idx = idx[stable]
    observed = observed[stable]
    scale = cfg.width_max/step
    if (len(idx)*2 < span or len(idx) < 2 or idx[-1]-idx[0] < scale
            or max(idx[0]-first, last-idx[-1]) > 2*scale):
        return
    # A flat ribbon must not be cut into strips by ordered maxima.
    weaker = np.min(a[tuple(observed.transpose(2, 0, 1))], axis=1)
    valley = weaker.copy()
    # Endpoints can be unequal. Test the lowest interior sample instead
    # of assuming that the saddle is precisely at the midpoint.
    extent = np.max(abs(diff[stable]), axis=1)
    for j in range(1, int(extent.max())):
        take = extent > j
        point = (observed[take, 0] + (observed[take, 1]-observed[take, 0])
                 * (j/extent[take])[:, None])
        valley[take] = np.minimum(valley[take], ndi.map_coordinates(a, point.T, order=1))
    if np.median(weaker-valley) <= 0:
        return

    base = _refine(a, observed.reshape(-1, 3)).reshape(len(idx), 2, 2)
    if _converging(idx, base) or _return_at_tip(a, core, observed, idx, weaker, valley, scale):
        return
    grid = np.arange(len(a))
    tracks = np.empty((2, len(a), 2))
    for k in (0, 1):
        for j in (0, 1):
            line = np.interp(grid, idx, base[:, k, j])
            for mask, ends in ((grid < idx[0], idx <= idx[0]+scale),
                               (grid > idx[-1], idx >= idx[-1]-scale)):
                if ends.sum() >= 2:
                    line[mask] = np.polyval(np.polyfit(idx[ends], base[ends, k, j], 1),
                                            grid[mask])
            tracks[k, :, j] = line

    # Follow common motion through loss of contrast on one side. Estimate
    # its displacement from pairs within one width on either flank.
    high = pts[np.r_[True, np.diff(pts[:, 0]) != 0]]
    plane = high[:, 0]
    pos = _refine(a, high)
    residual = pos - tracks[:, plane]
    closest = np.argmin(np.linalg.norm(residual*spacing[1:], axis=2), axis=0)
    shift = residual[closest, np.arange(len(plane))]
    missed = ~np.isin(plane, idx)
    for left, right in zip(idx[:-1], idx[1:]):
        if right == left+1:
            continue
        subset = (plane > left) & (plane < right)
        if not subset.any():
            continue
        flank = (idx >= left-scale) & (idx <= right+scale)
        displacement = np.median(base[flank, 1]-base[flank, 0], axis=0)
        tracks[1, plane[subset]] = tracks[0, plane[subset]] + displacement
        side = int(np.median(closest[subset]))
        shift[subset] = pos[subset] - tracks[side, plane[subset]]
    tracks[:, plane[missed]] += shift[missed]
    # Middle physical width is the FWHM of the guide, not a recovered path.
    sigma = np.sqrt(cfg.width_min*cfg.width_max/(8*np.log(2)))/step
    tracks = ndi.gaussian_filter1d(tracks, sigma, axis=1, mode="nearest")
    return tracks, idx


def _interpolation_gain(points, pitch, cfg):
    """Variance ratio of a bilinear reading after the small Gaussian."""
    ratio = np.ones(len(points))
    for u, dx in zip(points.T, pitch[1:]):
        weights = _kernel(cfg.width_min/(2*dx))
        rho = (weights[1:] @ weights[:-1]) / (weights @ weights)
        w = u-np.floor(u)
        ratio *= 1-2*w*(1-w)*(1-rho)
    return ratio


def _runs(signal, roi, offset, guide, other, idx, step, pitch, cfg, floor, n, radius):
    """Test a weak shaft against the far flank of the brighter neighbor.

    Sample the outward voxel face and reflect across the companion. A
    symmetric optical tail cancels in this contrast. Propagate the small
    Gaussian kernel through a one-width average and account for two noisy
    samples. This is a conservative screen, not a confidence interval.
    """
    x = np.arange(len(guide))

    def read(q):
        where = np.column_stack([x, q]) + offset
        obs = ndi.map_coordinates(signal, where.T, order=1, cval=np.nan)
        if roi is not None:
            inside = ndi.map_coordinates(roi, where.T, order=1, output=float)
            obs[inside < 1-np.finfo(float).eps] = np.nan
        return obs

    intensity = read(guide)
    threshold = np.median(intensity[idx]) / 2
    if not threshold > 0:
        return None, []
    weak = ~(intensity >= threshold)
    between = (x >= idx[0]) & (x <= idx[-1])
    whole = [(0, len(x)-1)]
    if not np.any(weak & between):
        return threshold, whole
    delta = guide-other
    offset_face = delta / (2*np.maximum(1., abs(delta).max(axis=1, keepdims=True)))
    near = read(guide+offset_face)
    far = read(other-delta-offset_face)
    # An acquisition edge can truncate the mirror. Only allow a missing
    # control if the tail at the largest nominal width is below the floor.
    r2 = np.sum(((delta+offset_face)*pitch[1:])**2, axis=1)
    wing = np.maximum(0., read(other)) * np.exp(-4*np.log(2)*r2/cfg.width_max**2)
    mirror = other-delta-offset_face + offset[1:]
    outside = ((mirror < 0) | (mirror > np.array(signal.shape[1:])-1)).any(axis=1)
    missing = outside & np.isnan(far) & (wing <= floor)
    far[missing] = wing[missing]
    residual = near-far
    residual[~np.isfinite(residual)] = 0.
    length = 2*int(cfg.width_max/(2*step))+1
    kernel = _kernel(cfg.width_min/(2*pitch[0]))
    gain = np.linalg.norm(np.convolve(np.ones(length)/length, kernel)) / np.linalg.norm(kernel)
    # Bilinear interpolation pools adjacent noisy samples. Its variance
    # depends on phase and on the small kernel's unit-lag correlation.
    # A predicted upper bound at a clipped edge is not a second reading.
    variance = _interpolation_gain(guide+offset_face, pitch, cfg)
    variance += _interpolation_gain(other-delta-offset_face, pitch, cfg) * ~missing
    std = np.sqrt(ndi.uniform_filter1d(variance, length))
    cutoff = floor/3 * std*gain*np.sqrt(2*np.log(n))
    low = ndi.uniform_filter1d(residual, length) <= cutoff
    empty = (low | ~np.isfinite(intensity)) & weak & between
    # A halo from two bright tips may look like a filled short gap. Keep
    # only the plateau beyond both modeled half-line tails for the test.
    # Use the actual median inradius of observed crests as a blur proxy.
    sigma = 2*radius / np.sqrt(8*np.log(2.))
    if 0 < floor < 2*threshold:
        reach = -sigma * ndtri(floor/(4*threshold))
    else:
        reach = cfg.width_max/2
    for i, stop in np.flatnonzero(np.diff(np.r_[False, weak, False])).reshape(-1, 2):
        if i <= idx[0] or stop > idx[-1] or empty[i:stop].any():
            continue
        left = i - (threshold-intensity[i]) / (intensity[i-1]-intensity[i])
        right = stop - (intensity[stop]-threshold) / (intensity[stop]-intensity[stop-1])
        inside = (x >= left+reach/step) & (x <= right-reach/step)
        size = int(inside.sum())
        if size >= length:
            continue
        if size:
            noise = floor/3 * np.sqrt(variance[inside].mean()*2*np.log(n))
            gain = np.linalg.norm(np.convolve(np.ones(size)/size, kernel)) / np.linalg.norm(kernel)
            if residual[inside].mean() > noise*gain:
                continue
        empty[i:stop] = True
    if not empty.any():
        return threshold, whole
    # Give both surviving pieces their own length and ownership test.
    ids = ndi.label(weak)[0]
    keep = ~np.isin(ids, np.unique(ids[empty]))
    bounds = np.nonzero(np.diff(np.r_[0, keep, 0]))[0].reshape(-1, 2)
    return threshold, [(a, b-1) for a, b in bounds if a < idx[-1] and b > idx[0]]


def _touches_other(path, core, groups, key, start):
    """Reject an added sample if it attaches a new, separate branch."""
    new = path[~core[tuple(path.T)]] + start
    if not len(new):
        return False
    for d in OFFSETS:
        points = new + d
        inside = np.all((points >= 0) & (points < groups.shape), axis=1)
        neighbor = groups[tuple(points[inside].T)]
        if np.any((neighbor != 0) & (neighbor != key)):
            return True
    return False


def _confirm_pair(raw, roi, core, pitch, step, cfg):
    """Check a double ridge on alternating cross sections.

    The first dimension is longitudinal. Peak locations are estimated
    without blurring along that axis. Odd planes predict peak locations on
    even ones, and vice versa. On the unfiltered image each predicted side
    must exceed its common midpoint on average in both directions. Initial
    support and axis selection are shared, so this is a consistency check,
    not independent validation or a statistical test.
    """
    valid = np.isfinite(raw)
    if roi is not None:
        valid &= roi
    sigma = np.minimum(.5, cfg.width_min / (2 * pitch))
    sigma[0] = 0.
    samples = np.where(valid, raw, 0.).astype(float, copy=False)
    image = ndi.gaussian_filter(samples, sigma, mode="constant")
    weight = ndi.gaussian_filter(valid.astype(float), sigma, mode="constant")
    np.divide(image, weight, out=image, where=weight > 0)
    image[~valid] = -np.inf
    peaks = core & valid & (image == ndi.maximum_filter(image, (1, 3, 3)))
    idx = np.flatnonzero(peaks.sum((1, 2)) >= 2)
    if len(idx) < 4:
        return False
    pts = np.argwhere(peaks)
    pts = pts[np.lexsort((-image[tuple(pts.T)], pts[:, 0]))]
    base = pts[np.searchsorted(pts[:, 0], idx)[:, None] + np.arange(2), 1:].astype(float)
    del peaks, image, weight
    batches = []
    for parity in (0, 1):
        train = idx % 2 == parity
        x, z = idx[train], base[train]
        if len(x) < 2:
            return False
        # Identify the common transverse ordering on training planes only.
        d = z[:, 1] - z[:, 0]
        axis = np.argmax(np.median(abs(d), axis=0))
        reverse = d[:, axis] < 0
        z[reverse] = z[reverse, ::-1]
        d[reverse] *= -1
        delta = np.median(d, axis=0)
        error = np.linalg.norm((d-delta) * pitch[1:], axis=1)
        keep = ((d[:, axis] >= 1) &
                (error <= max(np.linalg.norm(delta*pitch[1:])/2, max(pitch[1:]))))
        x, z = x[keep], z[keep]
        if len(x) < 2:
            return False
        # Only interpolate bracketed planes. Do not estimate across a
        # long gap or rely on just one test plane per parity.
        test = np.arange(x[0]+1, x[-1], 2)
        right = np.searchsorted(x, test)
        narrow = (x[right]-x[right-1])*step <= max(cfg.width_max, 2*step)
        test, right = test[narrow], right[narrow]
        if len(test) < 2:
            return False
        alpha = ((test-x[right-1])/(x[right]-x[right-1]))[:, None, None]
        sides = (1-alpha)*z[right-1] + alpha*z[right]
        loc = np.concatenate((sides, sides.mean(axis=1, keepdims=True)), axis=1)
        coords = np.column_stack((test.repeat(3), loc.reshape(-1, 2))).T
        usable = ndi.map_coordinates(valid, coords, order=1, output=float)
        full = (usable.reshape(-1, 3) >= 1-np.finfo(float).eps).all(axis=1)
        if full.sum() < 2:
            return False
        profile = ndi.map_coordinates(samples, coords, order=1).reshape(-1, 3)[full]
        difference = profile[:, :2]-profile[:, 2:]
        batches.append(difference)
        if not np.all(difference.mean(axis=0) > 0):
            return False
    # Require improvement over a zero-mean contrast after one extra
    # parameter for the positive difference on each side (BIC penalty).
    # Correlated samples and conditional selection preclude a p-value.
    delta = np.concatenate(batches)
    n = len(delta)
    return bool(np.all(np.mean(delta**2, axis=0) >
                       np.var(delta, axis=0) * np.exp(np.log(n)/n)))


def _fine_signal(raw, roi, box, pitch, cfg):
    """Read the actual exposure with at most half a voxel of extra blur.

    The ordinary small-scale contrast can fuse two peaks in an oversampled
    direction. Propose guides at the sampling scale, with the full filter
    halo and normalized weights across the boundary of the parent object.
    These samples do not replace the contrast or the original intensities.
    """
    sigma = np.minimum(.5, cfg.width_min / (2 * pitch))
    halo = np.floor(4 * sigma + .5).astype(int)
    outer = tuple(slice(max(0, b.start-h), min(nx, b.stop+h))
                  for b, h, nx in zip(box, halo, raw.shape))
    inner = tuple(slice(b.start-o.start, b.stop-o.start) for b, o in zip(box, outer))
    values = raw[outer]
    valid = np.isfinite(values)
    if roi is not None:
        valid &= roi[outer]
    # Local affine normalization gives equivalent peak positions and does
    # not let intensities in another ROI enter the convolution.
    if not valid.any():
        return None
    lo = float(values[valid].min())
    hi = float(values[valid].max())
    if not hi > lo:
        return None
    scaled = np.zeros(values.shape, np.float32)
    scaled[valid] = (values[valid].astype(float)-lo)/(hi-lo)
    smooth = ndi.gaussian_filter(scaled, sigma, mode='constant')
    weight = ndi.gaussian_filter(valid.astype(np.float32), sigma, mode='constant')
    np.divide(smooth, weight, out=smooth, where=weight > 0)
    smooth[~valid] = 0
    return smooth[inner]


def recover_pair(contrast, core, spacing, cfg, floor, n, box, roi, ridge, groups, key, *, raw=None):
    """Propose disjoint paths only for a well-supported longitudinal pair."""
    if ridge is None or core.sum() < 4:
        return
    points = np.argwhere(core)
    xyz = points*spacing
    xyz -= xyz.mean(0)
    eigen, axes = np.linalg.eigh(xyz.T @ xyz)
    if eigen[-1] <= 4*eigen[-2]:
        return
    direction = axes[:, -1]
    if np.ptp(xyz @ direction) < max(cfg.min_length, 2*cfg.width_max):
        return
    axis = int(np.argmax(abs(direction/spacing)))
    order = [axis]+[j for j in range(3) if j != axis]
    step = spacing[axis]/abs(direction[axis])
    pitch = spacing[order]
    a = contrast[box].transpose(order)
    c = core.transpose(order)

    def checked(paths):
        if not cfg.continuity or paths is None:
            return paths
        domain = None if roi is None else roi[box].transpose(order)
        if raw is not None and _confirm_pair(raw[box].transpose(order), domain, c,
                                             pitch, step, cfg):
            return paths
        return None

    frame = _tracks(a, c, pitch, step, cfg)
    if frame is not None:
        old = _follow(frame, contrast, core, cfg, floor, n, box, roi, ridge,
                      groups, key, order, step, pitch, direction, fine=False)
        if old is not None:
            return checked(old)
    if not cfg.continuity or raw is None:
        return
    detail = _fine_signal(raw, roi, box, spacing, cfg)
    if detail is None:
        return
    frame = _tracks(detail.transpose(order), c, pitch, step, cfg)
    if frame is not None:
        return checked(_follow(frame, contrast, core, cfg, floor, n, box, roi, ridge,
                       groups, key, order, step, pitch, direction, fine=True))


def _follow(frame, contrast, core, cfg, floor, n, box, roi, ridge, groups,
            key, order, step, pitch, direction, *, fine):
    tracks, idx = frame
    a = contrast[box].transpose(order)
    c = core.transpose(order)
    local = groups[box].transpose(order)
    mask = (a > 0) & (ridge[box].transpose(order) > 0) & ((local == key) | (local == 0))
    if roi is not None:
        mask &= roi[box].transpose(order)
    candidates = np.argwhere(mask | c)
    plane = candidates[:, 0]
    difference = candidates[:, 1:] - tracks[:, plane]
    if fine:
        # Resolve the competing guides in physical space, in units of
        # the finer transverse sample. Preserve legacy index weights
        # for the original search.
        distance = np.sum((difference * pitch[1:] / min(pitch[1:]))**2, axis=2)
    else:
        distance = np.sum(difference**2, axis=2)
    owner = np.argmin(distance, axis=0)
    strong = c[tuple(candidates.T)]
    # A third arm beyond both physical envelopes vetoes the pair.
    if fine:
        # Two measurement cells may touch even when their centers are apart.
        # Test distance to the centerline before testing for a third distal support.
        span = np.maximum(abs(difference[:, strong]) - 1, 0.) * pitch[1:]
        distal = np.min(np.sum(span**2, axis=2), axis=0) > (cfg.width_max/2)**2
    else:
        distal = slice(None)
    if _outside(candidates[strong][distal], tracks, pitch, cfg.width_max):
        return
    offset = np.array([sl.start for sl in box])[order]
    edt = ndi.distance_transform_edt(np.pad(c, 1), sampling=pitch)[1:-1, 1:-1, 1:-1]
    paths = []
    for k in (0, 1):
        sites = np.rint(tracks[k, idx]).astype(int)
        pos = np.column_stack((idx, sites))
        if np.any(pos < 0) or np.any(pos >= edt.shape):
            return
        radius = np.median(edt[tuple(pos.T)])
        if radius <= 0:
            return
        scale, runs = _runs(contrast.transpose(order),
                            None if roi is None else roi.transpose(order), offset,
                            tracks[k], tracks[1-k], idx, step, pitch, cfg, floor, n, radius)
        if not runs:
            return
        for left, right in runs:
            # The regular search uses one transverse voxel diagonal.
            # The fine search allows the width envelope to reach the
            # voxel face. Each sample still belongs to just one side.
            if fine:
                offset_um = np.maximum(abs(difference[k]) - .5, 0.) * pitch[1:]
                inside = np.sum(offset_um**2, axis=1) <= (cfg.width_max/2)**2
            else:
                inside = distance[k] <= 2
            within = (owner == k) & (plane >= left) & (plane <= right) & inside
            cap = candidates[within & strong]
            if len(cap) < 2:
                return
            first, last = _ends(cap, (cap*pitch) @ direction[order], a,
                                np.sqrt(cfg.width_min*cfg.width_max)/2)
            cost = np.full(a.shape, np.inf)
            pos = tuple(candidates[within].T)
            # Saturate the preference for brightness at the contrast
            # floor. Otherwise a weak arm drifts onto the neighbor's halo.
            cost[pos] = 1 + distance[k, within]
            if floor > 0:
                cost[pos] /= np.minimum(1., a[pos].astype(float)/floor)
            path = shortest_path(cost, first, last, pitch)
            if path is None:
                return
            if not acceptable(path, a, floor, pitch, cfg):
                return
            extra = ~c[tuple(path.T)]
            if extra.any():
                # Test deflection of the subvoxel frame over the supported
                # arc. One oblique Z step is not a biological turn.
                planes = np.arange(path[:, 0].min(), path[:, 0].max()+1)
                guide = np.column_stack((planes, tracks[k, planes]))
                weak = np.isin(planes, path[extra, 0])
                if not allowed_turns(guide, guide*pitch, pitch, weak,
                                     turn_span(cfg, pitch) if fine else cfg.width_max,
                                     cfg.max_angle):
                    return
            native = path[:, np.argsort(order)]
            if _touches_other(native, core, groups, key, [sl.start for sl in box]):
                return
            paths.append(native)
    return paths
