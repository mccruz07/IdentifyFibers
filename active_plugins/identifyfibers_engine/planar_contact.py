"""Follow two nearly parallel intensity profiles through a local approach.

Use only the opt-in contact check. Require four traced arms at the ends of
one elongated mask component. Distinct Gaussian sources must be supported
at every internal section. An unresolved stem cannot establish identity.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtr
from scipy.spatial import cKDTree

from .planar_neighbors import _frame
from .planar_pairs import _path


_FWHM = np.sqrt(8 * np.log(2.))


def _terminal_width(sections, samples, cfg, half):
    """Estimate the line width from the outer half-heights of four arms."""
    widths = []
    for v, direction in zip(sections, (1, -1)):
        p = v - (v[0] + v[-1]) / 2
        peaks = np.flatnonzero(p[1:-1] > np.maximum(p[:-2], p[2:])) + 1
        if not len(peaks) or peaks[0] >= half or peaks[-1] <= half:
            return
        a = max(peaks[peaks < half], key=p.__getitem__)
        b = max(peaks[peaks > half], key=p.__getitem__)
        if p[a:b].min() >= min(p[a], p[b]):
            return
        # A resolved return in the end cap implies a possible hairpin.
        cap = samples[::direction][:half + 1]
        limit = (min(v[a], v[b]) + v[a:b].min()) / 2
        parts, _ = ndi.label(cap > limit, np.ones((3, 3), bool))
        if (set(parts[:, a]) & set(parts[:, b])) - {0}:
            return
        for peak, step in ((a, -1), (b, 1)):
            q = p[peak::step]
            side = np.flatnonzero(q < q[0] / 2)
            if q[0] <= 0 or not len(side):
                return
            k = side[0]
            half_width = k - 1 + (q[k - 1] - q[0] / 2) / (q[k - 1] - q[k])
            widths.append(2 * half_width)
    width = np.median(widths)
    if cfg.min_width <= width <= cfg.max_width:
        return width


def _pair(sections, x, width, cfg):
    """Compare two shifted line profiles to one of freely varying width.

    Subtract the mean to fit a local offset. For each candidate pair, the
    two amplitudes are obtained directly by solving the two normal equations.
    Reject a pair unless both amplitudes are positive and each cross section
    favors it over a single profile after a BIC-style complexity penalty.
    This is a model selection safeguard, not a calibrated probability.
    """
    n = len(x)
    positions = np.arange(2 * n - 1) / 2 + x[0]
    gap = _FWHM * (positions[:, None] - x)

    def basis(w):
        profiles = np.exp(-.5 * (gap / w)**2)
        profiles -= profiles.mean(axis=1)[:, None]
        lengths = np.linalg.norm(profiles, axis=1)
        return np.divide(profiles, lengths[:, None], out=profiles, where=lengths[:, None] > 0)

    line = basis(width)
    a, b = np.nonzero((positions[:, None] < 0) & (positions[None] > 0))
    corr = (line @ line.T)[a, b]
    if not len(a) or (1 - corr**2 <= n * np.finfo(float).eps).any():
        return
    splits = []
    # Limit simultaneous section-by-pair arrays, even for a long image.
    batch = max(1, (1 << 17) // len(a))
    for start in range(0, len(sections), batch):
        y = sections[start:start + batch]
        y = y - y.mean(axis=1)[:, None]
        power = np.sum(y * y, axis=1)
        dots = y @ line.T
        left, right = dots[:, a], dots[:, b]
        u = (left - corr * right) / (1. - corr**2)
        v = right - corr * u
        fit = np.where((u > 0) & (v > 0), left * u + right * v, -np.inf)
        ids = fit.argmax(axis=1)
        lanes = np.column_stack((positions[a[ids]], positions[b[ids]]))
        # A sampled location must fit between the two estimated centers.
        if (np.diff(lanes, axis=1) < max(cfg.min_width, 2.)).any():
            return
        # Two center positions, two amplitudes and offset versus one
        # center, width, amplitude and offset. The extra BIC cost is log n.
        floor = n * np.finfo(float).eps * power
        residual = np.maximum(floor, power - fit.max(axis=1)) * n**(1. / n)
        # Fit a broadened single source. Include first-order shifts of its
        # center and width to guard against subpixel alignment errors.
        center = positions[dots.argmax(1)]
        spread = np.full(y.shape[0], width)
        best = dots.max(axis=1)
        for w in np.arange(.5, cfg.max_width * 2 + .5, .5):
            single = y @ basis(w).T
            high = single.max(axis=1)
            better = high > best
            center[better] = positions[single[better].argmax(1)]
            spread[better] = w
            best = np.maximum(best, high)
        u = _FWHM * (x - center[:, None]) / spread[:, None]
        g = np.exp(-.5 * u * u)
        columns = np.stack((g, u * g, u * u * g), axis=-1)
        columns -= columns.mean(axis=1, keepdims=True)
        q = np.linalg.qr(columns, mode="reduced")[0]
        fit = (q.transpose(0, 2, 1) @ y[:, :, None])[:, :, 0]
        if np.any(power - (fit * fit).sum(axis=1) <= residual):
            return
        splits.append(lanes)
    return np.vstack(splits)


def _sustained(samples, x, lanes, width):
    """Require intensity on each lane over the entire common interval."""
    shape = np.exp(-4 * np.log(2.) * ((x - lanes[:, :, None]) / width)**2)
    shape -= shape.mean(2)[:, :, None]
    gram = shape @ shape.transpose(0, 2, 1)
    samples = samples - samples.mean(axis=1, keepdims=True)
    values = shape @ samples[:, :, None]
    try:
        amp = np.linalg.solve(gram, values)[:, :, 0]
    except np.linalg.LinAlgError:
        # The two sources cannot be distinguished in the sampled basis.
        return False
    # For a gap one apparent FWHM long, Gaussian image blur followed by a
    # Gaussian average of the same width leaves 2*Phi(-sqrt(log(2))) of
    # the original signal at its center. Compare the midpoint between the
    # gap and the intact reference to the smoothed contribution of each arm.
    smooth = ndi.gaussian_filter1d(amp, width / _FWHM, axis=0)
    gate = .5 + ndtr(-np.sqrt(np.log(2.)))
    median = np.median(smooth, axis=0)
    if (median <= 0).any() or (smooth <= median * gate).any():
        return False
    r = int(np.ceil(width))
    return (smooth[r:-r] > gate * np.minimum(smooth[:-2 * r], smooth[2 * r:])).all()


def resolve(tracks, domain, cfg, image, region):
    """Reassign four supported arms only when two sources persist at contact."""
    width = cfg.max_width
    length = cfg.minimum_length / cfg.pixel_size
    # A two-source model with offset needs more than five samples.
    if width <= 2 or cfg.crossing_max_angle <= 0 or len(tracks) < 2:
        return
    if np.hypot(*domain.shape) < max(4 * width, 2 * length):
        return
    points = np.argwhere(domain)
    if len(points) < 2 * max(2, cfg.minimum_area):
        return
    frame = _frame(points)
    if frame is None:
        return
    center, axis = frame
    normal = axis[::-1] * [1, -1]
    x = (points - center) @ axis
    d = (points - center) @ normal
    # Reserve one width for each of the two end caps and at least as
    # much room for the central interaction. Permit a separation of up
    # to one width plus a full margin of one width on each side.
    if np.ptp(x) < max(4 * width, 2 * length, cfg.tangent_points) or np.ptp(d) > 3 * width:
        return
    half = int(np.ceil(width))
    bins = np.rint(x - x.min()).astype(int)
    signal = image.astype(float, copy=False)
    if cfg.polarity == "dark":
        signal = -signal
    background = signal[region & ~domain]
    if not background.size:
        return
    # Reject clipped fields with a two-by-two saturated plateau.
    top = domain & (signal == signal[domain].max())
    if (top[:-1, :-1] & top[1:, :-1] & top[:-1, 1:] & top[1:, 1:]).any():
        return
    baseline = np.median(background)
    weight = np.maximum(0., signal[tuple(points.T)] - baseline)

    def smooth(w):
        return ndi.gaussian_filter1d(np.bincount(bins, weights=w), cfg.tangent_points)

    mass = smooth(weight)
    if not mass.all():
        return
    off = smooth(weight * d) / mass
    axial = np.arange(len(off))

    def relative(path):
        t = (path - center) @ axis - x.min()
        return t, (path - center) @ normal - np.interp(t, axial, off)

    # Require four terminal arms, no established internal branch or
    # hairpin, and no two paths already confined to the correct sides.
    ends = np.zeros((2, 2), int)
    complete = 0
    for p in tracks:
        t, s = relative(p)
        if np.ptp(t) < width:
            if np.linalg.norm(np.diff(p, axis=0), axis=1).sum() >= length:
                return
            continue
        left, right = t <= half, t >= len(off) - half - 1
        if not (left.any() or right.any()):
            return
        for side, sel in enumerate((left, right)):
            if sel.any():
                if not (sel[0] or sel[-1]):
                    return
                ends[side, int(np.median(s[sel]) > 0)] += 1
        if left.any() and right.any() and (s.min() > 0 or s.max() < 0):
            complete += 1
    if complete == 2 or not (ends == 1).all():
        return

    base = center + (axial + x.min())[:, None] * axis + off[:, None] * normal
    offsets = np.arange(-half, half + 1)
    grid = (base[:, None] + offsets[:, None] * normal).transpose(2, 0, 1)
    samples = ndi.map_coordinates(np.where(region, signal, baseline), grid,
                                  order=1, cval=baseline)
    sections = ndi.gaussian_filter1d(samples, width / _FWHM, axis=0)[half:-half]
    line_width = _terminal_width(sections[[0, -1]], samples, cfg, half)
    if line_width is None:
        return
    # Test the actual observed width to guard short gaps.
    local = ndi.gaussian_filter1d(samples, line_width / _FWHM, axis=0)
    lanes = _pair(local[half:-half], offsets, line_width, cfg)
    if lanes is None:
        return
    lanes = np.pad(lanes, ((half, half), (0, 0)), mode="edge")
    lanes = ndi.gaussian_filter1d(lanes, cfg.tangent_points, axis=0)
    if not _sustained(samples[half:-half], offsets, lanes[half:-half], line_width):
        return
    # The separation must contract by more than the combined one-pixel
    # uncertainty (one half-pixel step for each of the two fitted centers).
    spacing = np.diff(lanes[half:-half], axis=1).ravel()
    if min(spacing[0], spacing[-1]) - spacing.min() <= 1:
        return
    span = cfg.tangent_points
    points = base[:, None, :] + lanes[:, :, None] * normal
    delta = points[span:] - points[:-span]
    dot = np.sum(delta[:, 0] * delta[:, 1], axis=1)
    denom = np.linalg.norm(delta, axis=2).prod(axis=1)
    if (dot < np.cos(np.deg2rad(cfg.crossing_max_angle)) * denom).any():
        return
    result = []
    for sign, lane in zip((-1, 1), lanes.T):
        path = _path(base + lane[:, None] * normal, domain, cfg)
        if path is None or (relative(path)[1] * sign <= 0).any():
            return
        result.append(path)
    return result


def refine_contacts(paths, labels, image, region, cfg):
    """Search within existing components. Neither grow nor bridge masks."""
    groups = {}
    for i, p in enumerate(paths):
        groups.setdefault(labels[tuple(p[0])], []).append(i)
    candidates = [(k, idx) for k, idx in groups.items()
                  if k and 2 <= sum(len(paths[i]) >= cfg.max_width for i in idx) <= 4]
    if not candidates:
        return paths
    boxes = ndi.find_objects(labels)
    changed = {}
    margin = int(np.ceil(cfg.max_width))
    for key, idx in candidates:
        crop = boxes[key - 1]
        if np.linalg.norm([s.stop - s.start for s in crop]) < max(
                4 * cfg.max_width, 2 * cfg.minimum_length / cfg.pixel_size):
            continue
        box = tuple(slice(max(0, s.start - margin), s.stop + margin) for s in crop)
        origin = np.array([s.start for s in box])
        tracks = [paths[i] - origin for i in idx]
        current = labels[box] == key
        allowed = region[box] & ((labels[box] == 0) | current)
        pair = resolve(tracks, current, cfg, image[box], allowed)
        if pair is not None:
            # Protect additional branches. No previous substantial path
            # should be farther than one expected radius from both lanes.
            tree = cKDTree(np.concatenate(pair))
            if any(tree.query(t)[0].max() > cfg.max_width / 2
                   for t in tracks if len(t) >= cfg.max_width):
                continue
            for i in idx:
                changed[i] = []
            changed[idx[0]] = [p + origin for p in pair]
    return [path for i, p in enumerate(paths) for path in changed.get(i, [p])]

def shared_fractions(paths, shape):
    """Fraction of distinct center pixels also traversed by another path.

    Arrays use the current parent coordinate system. Work only on the
    sampled pixels. A path that revisits itself counts once per pixel.
    """
    if len(paths) < 2:
        return np.zeros(len(paths))
    keys = [np.unique(np.ravel_multi_index(path.T, shape)) for path in paths]
    sizes = np.array([len(k) for k in keys])
    _, inverse, counts = np.unique(np.concatenate(keys), return_inverse=True, return_counts=True)
    shared = counts[inverse.ravel()] > 1
    hits = np.bincount(np.repeat(np.arange(len(keys)), sizes), weights=shared,
                       minlength=len(keys))
    return np.divide(hits, sizes, out=np.zeros(len(keys)), where=sizes > 0)
