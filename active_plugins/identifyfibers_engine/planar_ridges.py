"""Recover isolated fading ridges with independent transverse signal support."""
from collections import defaultdict
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from .geodesic import shortest_path
from .planar_pairs import complete_crossing, separate


def _tube(signal, smooth, valid, core, bg, noise, cfg, radius, tracks):
    """Reconstruct one isolated tube only if the full span has support."""
    yx = np.argwhere(core)
    center = yx.mean(axis=0)
    delta = yx - center
    eigen, axes = np.linalg.eigh(delta.T @ delta)
    # The long axis must have more than twice the transverse RMS extent.
    if eigen[-1] <= 4 * eigen[-2]:
        return
    axis = axes[:, -1]
    t = delta @ axis
    width = cfg.max_width
    if np.ptp(t) < max(cfg.minimum_length / cfg.pixel_size, 2 * width):
        return
    # Retain any existing path that already reaches both tip caps.
    joins = []
    for track in tracks:
        span = (track - center) @ axis
        if span.min() <= t.min() + radius and span.max() >= t.max() - radius:
            return
        if len(track) >= width:
            joins.append(track[[0, -1]])
    # A pair of parallel crests or persistent branches cannot be a single tube.
    cross = np.moveaxis(core, np.argmax(np.abs(axis)), 0)
    pieces = np.count_nonzero(np.diff(np.pad(cross, ((0, 0), (1, 1)))), axis=1)
    if np.count_nonzero(pieces > 2) >= width:
        return

    def tip(x):
        cap = yx[x >= x.max() - radius]
        return tuple(cap[np.argmax(smooth[tuple(cap.T)])])

    first, last = tip(t), tip(-t)
    distance = ndi.distance_transform_edt(np.pad(valid, 1))[1:-1, 1:-1]
    costs = np.full(valid.shape, np.inf)
    support = valid & (smooth > 0)
    costs[support] = 1. / (distance[support] * smooth[support])
    path = shortest_path(costs, first, last)
    if path is None:
        return
    # Measure the distance to the path pixels as unit cells, so that
    # an even-width tube remains admissible on the discrete lattice.
    tree = cKDTree(path)
    nearest = tree.query(yx)[1]
    offset = np.maximum(0., np.abs(path[nearest] - yx) - .5)
    if np.max(np.sum(offset * offset, axis=1)) > (width / 2)**2:
        return
    missed = ~core[tuple(path.T)]
    if missed.any() and not _supported_fade(path, signal, missed, bg, noise, cfg, radius):
        return
    # A fully segmented elbow may be two touching fibers. Test possible
    # joins of established tracks at the configured tangent scale as well
    # as testing weak spans at the physical width scale. End caps are not
    # joins. An endpoint on a missed sample keeps the original fade test.
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    ends = tree.query(np.concatenate(joins))[1]
    interior = (arc[ends] >= width) & (arc[-1] - arc[ends] >= width)
    pos = np.union1d(np.flatnonzero(missed), ends[interior])
    if pos.size:
        reach = np.where(missed[pos], width, cfg.tangent_points)
        left = np.searchsorted(arc, arc[pos] - reach)
        right = np.minimum(len(path) - 1, np.searchsorted(arc, arc[pos] + reach))
        trend = ndi.gaussian_filter1d(path.astype(float), radius, axis=0, mode="nearest")
        u, v = trend[pos] - trend[left], trend[right] - trend[pos]
        scale = np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)
        if np.any(np.sum(u * v, axis=1) < np.cos(np.deg2rad(cfg.crossing_max_angle)) * scale):
            return
    return path


def _supported_fade(path, signal, missed, bg, noise, cfg, radius):
    """Test transverse raw signal along the proposed, unsegmented centerline.

    Use the universal Gaussian noise envelope as a guard, not a calibrated
    probability. If a long weak section falls short at individual samples,
    require positive contrast throughout and support in every sliding window
    as long as the sampled cross section.
    """
    width = cfg.max_width
    pos = np.arange(len(path))
    back = path[np.maximum(0, pos - cfg.tangent_points)]
    ahead = path[np.minimum(len(path) - 1, pos + cfg.tangent_points)]
    tangent = ahead - back
    norms = np.linalg.norm(tangent, axis=1)
    if not norms.all():
        return False
    normal = tangent[:, ::-1] * [1, -1] / norms[:, None]
    shifts = np.arange(-int(np.ceil(radius)), int(np.ceil(radius)) + 1)
    points = path[:, None] + normal[:, None] * shifts[None, :, None]
    section = ndi.map_coordinates(signal, points.T, order=1, mode="constant", cval=bg).T
    strength = (section - bg).sum(axis=1) / np.sqrt(len(shifts))
    gate = noise * np.sqrt(2 * np.log(len(path)))
    bounds = np.flatnonzero(np.diff(np.r_[False, missed, False])).reshape(-1, 2)
    if np.any(strength[missed] <= gate):
        if np.any(strength[missed] <= 0):
            return False
        window = len(shifts)
        for i, j in bounds:
            if strength[i:j].min() > gate:
                continue
            if j - i <= max(width, window):
                return False
            local = np.convolve(strength[i:j], np.ones(window), mode='valid')
            if local.min() <= gate * np.sqrt(window):
                return False
    # A short intensity dip can be optical blur between disconnected
    # ends. Recover only if a trough persists across a full transverse
    # width at half depth relative to both end segments.
    ends = int(np.ceil(width))
    level = min(np.median(strength[:ends]), np.median(strength[-ends:]))
    half = (level + strength.min()) / 2
    low = np.flatnonzero(np.diff(np.r_[False, strength <= half, False])).reshape(-1, 2)
    # A supported fade cannot justify a separate short gap elsewhere.
    qualified = np.zeros_like(missed)
    for i, j in low:
        if j - i >= width:
            qualified[i:j] = True
    return all(qualified[i:j].any() for i, j in bounds)


def recover(paths, mask, enhanced, region, cfg, evidence, image=None, *, warnings=None):
    """Use existing ridge evidence to reconnect two visible ends across a fade.

    The extra domain is used for searches only. Add only supported center
    pixels from accepted paths to the segmentation. Never expand a supplied
    segmentation mask or cross an ROI boundary.
    """
    if not paths or "low" not in evidence or "signal" not in evidence:
        return paths, False
    radius, smooth = evidence["radius"], evidence["smooth"]
    bg, noise, signal = evidence["bg"], evidence["noise"], evidence["signal"]
    # Match the finite Gaussian kernel used in the original ridge filter.
    # The standard deviation gain for the 2D separable filter is sum(h**2).
    half = int(4 * radius + .5)
    kernel = np.exp(-.5 * (np.arange(-half, half + 1) / radius)**2)
    gain = np.sum((kernel / kernel.sum())**2)
    cutoff = bg + noise * gain * np.sqrt(2 * np.log(region.sum()))
    possible = mask | (region & (signal > bg) & (smooth > cutoff)
                       & (enhanced > 0) & (enhanced >= evidence["low"]))
    domains, _ = ndi.label(possible, np.ones((3, 3), bool))
    boxes = ndi.find_objects(domains)
    groups = defaultdict(list)
    for i, path in enumerate(paths):
        groups[domains[tuple(path[0])]].append(i)
    changed = {}
    review = set()
    # The registered profile can span the full transverse extent of
    # an admissible pair plus one detector pixel for second differences.
    # Halo samples are evidence only, never extra traversable foreground.
    margin = int(np.ceil(3 * cfg.max_width)) + 1
    for key, idx in groups.items():
        if not key:
            continue
        nlong = sum(len(paths[i]) >= cfg.max_width for i in idx)
        if not nlong:
            continue
        tight = boxes[key - 1]
        extent = tuple(s.stop - s.start for s in tight)
        minimum = cfg.minimum_length / cfg.pixel_size
        check_pair = np.hypot(*extent) >= max(minimum + cfg.max_width, 2 * cfg.max_width)
        if not check_pair and nlong < 2:
            continue
        box = tuple(slice(max(0, s.start - margin), min(n, s.stop + margin))
                    for s, n in zip(tight, mask.shape))
        origin = np.array([s.start for s in box])
        valid = domains[box] == key
        tracks = [paths[i] - origin for i in idx]
        # A neighboring domain cannot supply evidence for this one.
        observed = region[box] & (valid | (domains[box] == 0))
        if check_pair:
            domain = valid & (mask[box] | evidence["foreground"][box])
            diagnostic = {}
            pair = separate(signal[box], domain, cfg, noise, tracks, diagnostic=diagnostic,
                            region=observed, extent=extent)
            if pair is None and image is not None:
                pair = complete_crossing(tracks, domain, cfg, mask[box] & valid,
                                         image[box], observed)
            if pair is not None:
                for j in idx:
                    changed[j] = []
                pair = [q + origin for q in pair]
                for q in pair:
                    mask[tuple(q.T)] = True
                changed[idx[0]] = pair
                continue
            if diagnostic.get("unsupported_pair"):
                review.update(idx)
        if nlong < 2:
            continue
        local = np.where(observed, signal[box], bg)
        path = _tube(local, smooth[box], valid, mask[box] & valid,
                     bg, noise, cfg, radius, tracks)
        if path is None:
            continue
        path += origin
        mask[tuple(path.T)] = True
        for i in idx:
            changed[i] = []
        changed[idx[0]] = [path]
    # A group can be replaced by a single tube. Map its warning to the
    # returned indices before short-path rejection and object renumbering.
    output = []
    for i, q in enumerate(paths):
        for p in changed.get(i, [q]):
            if warnings is not None and i in review:
                warnings.add(len(output))
            output.append(p)
    return output, bool(changed)
