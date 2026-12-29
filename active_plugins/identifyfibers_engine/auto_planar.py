"""Survey apparent full widths at half height on the original 2D grid.

Only locally elongated, bright profiles with a visible background on both
sides contribute. This is a scale survey, not a count or a deconvolution.
A merged, single-peaked bundle can still look like a broad fiber.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.special import ndtri


# Sampling budgets, independent of intensities and ground truth. Window
# radii double from one pixel. A single pixel also has its own window.
_MAX_LINES = 128
_MAX_SEEDS = 2048
_WINDOWS = (1, 3, 5, 9, 17, 33, 65)
_GAUSSIAN_MEDIAN = ndtri(0.75)


def _balanced(n, budget):
    """Sample index pairs from opposite edges when the interval exceeds the budget."""
    if n <= budget:
        return np.arange(n)
    count = budget // 2
    first = (2 * np.arange(count) + 1) * n // (4 * count)
    return np.r_[first, n - 1 - first[::-1]]


def _floor(residual, complete, step, width):
    """Estimate a noise envelope for a central band minus its two flanks.

    A linear background cancels in this residual. In dense aligned fields
    even the median may include real stripes. Also estimate variation by
    differencing the same contrast a width away at several candidate
    slopes. The sqrt(2) factor converts differences of independent samples
    back to single-sample units. This screen is not a statistical test.
    """
    values = residual.ravel() if complete is None else residual[complete]
    if not values.size:
        return np.inf
    deviation = np.median(np.abs(values))
    lag = max(1, (width + step - 1) // step)
    shift = step * lag
    height, length = residual.shape
    if deviation > 0 and height > lag and length > 2 * shift:
        # Bound the work spent estimating the background, including when
        # the image contains only noise. Both endpoints must be observed.
        rows = _balanced(height - lag, 16)[:, None]
        for dx in np.unique(np.rint(np.linspace(-shift, shift, 9)).astype(int)):
            # Center the sample on the segment, not on its first point.
            cols = _balanced(length - abs(dx), 256) + max(-dx, 0)
            first, second = (rows, cols), (rows + lag, cols + dx)
            change = residual[first] - residual[second]
            if complete is not None:
                change = change[complete[first] & complete[second]]
            if change.size:
                deviation = min(deviation, np.median(np.abs(change)) / np.sqrt(2))
    return deviation * np.sqrt(2 * np.log(values.size)) / _GAUSSIAN_MEDIAN


def _seeds(image, valid, phase=None, budget=_MAX_SEEDS, full_height=None):
    """Find a central bright band bracketed by two dimmer bands."""
    height, length = image.shape
    step = max(1, (height + _MAX_LINES - 1) // _MAX_LINES)
    rows = (_balanced(height, _MAX_LINES) if phase is None else
            np.arange(phase % step, height, step))
    mask = valid[rows]
    if not mask.any():
        return
    # Advanced indexing creates a copy, including for a float64 input.
    signal = np.asarray(image[rows], dtype=float)
    low = np.min(signal, where=mask, initial=np.inf)
    high = np.max(signal, where=mask, initial=-np.inf)
    if high <= low:
        return
    signal[~mask] = low
    signal -= low
    sums = np.zeros((len(rows), length + 1), dtype=float)
    np.cumsum(signal, axis=1, out=sums[:, 1:])
    holes = None
    if not mask.all():
        holes = np.zeros_like(sums, dtype=np.int32)
        np.cumsum(~mask, axis=1, out=holes[:, 1:])
    best = np.zeros_like(signal)
    size = np.zeros_like(signal, dtype=np.uint8)
    limits = np.zeros(max(_WINDOWS) + 1)
    rounding = (high - low) * (4 * length * np.finfo(float).eps)

    for w in _WINDOWS:
        if min(full_height or height, length) < 4 * w + 1:
            break
        means = (sums[:, w:] - sums[:, :-w]) / w
        center = means[:, w:-w]
        left, right = means[:, :-2*w], means[:, 2*w:]
        contrast = center - np.maximum(left, right)
        ok = None if holes is None else holes[:, 3*w:] == holes[:, :-3*w]
        if ok is not None:
            contrast[~ok] = 0.
        if not (contrast > rounding).any():
            continue
        noise = _floor(center - (left + right) / 2, ok, step, w)
        limits[w] = max(noise, rounding)
        edge = (3 * w - 1) // 2
        previous = best[:, edge:-edge]
        stronger = contrast > previous
        size[:, edge:-edge][stronger] = w
        previous[stronger] = contrast[stronger]

    # Select scale before applying the noise screen. Otherwise a weaker
    # response at a narrower scale can stand in for a rejected broad peak.
    mid = best[:, 1:-1]
    left, right = best[:, :-2], best[:, 2:]
    peaks = ((mid >= left) & (mid >= right) & ((mid > left) | (mid > right)) &
             (best[:, 1:-1] > limits[size[:, 1:-1]]))
    y, x = np.nonzero(peaks)
    x += 1
    if len(x) > budget:
        # Keep stratified sampling, ordering the sites by their distances
        # to both edges. Carry ties as one group, including mirror pairs.
        code = np.minimum(y, len(rows) - 1 - y) * length + np.minimum(x, length - 1 - x)
        keys, inverse, freq = np.unique(code, return_inverse=True, return_counts=True)
        ids = (2 * np.arange(budget) + 1) * len(x) // (2 * budget)
        selected = np.zeros(len(keys), bool)
        selected[np.searchsorted(freq.cumsum(), ids, side="right")] = True
        use = selected[inverse]
        y, x = y[use], x[use]
    widths = size[y, x]
    for w in np.unique(widths):
        w = int(w)
        take = np.flatnonzero(widths == w)
        # Keep the 2D profile arrays small even in very broad textures.
        batch = max(1, 65536 // (6 * w + 1))
        for start in range(0, len(take), batch):
            k = take[start:start+batch]
            yield rows[y[k]], x[k], w, limits[w]


def _scan(image, valid):
    """Survey bands independently and measure profiles on the whole field.

    A sparse regular lattice in a large image can sample the same phase of
    a repeating structure. Offset successive bands and increase the sample
    budget with field width. Cap both factors to bound work on huge planes.
    No image is rescaled. Candidate profiles can cross all band boundaries.
    """
    height, width = image.shape
    block = 4 * _MAX_LINES
    bands = min(4, (height + block - 1) // block)
    density = min(4, (width + block - 1) // block)
    budget = density * _MAX_SEEDS
    for i in range(bands):
        j = min(i, bands - 1 - i)
        a, b = j * height // bands, (j + 1) * height // bands
        mid = i == bands - 1 - i
        if mid:
            b = height - a
        # Scan from the corresponding edge in the opposite half. One
        # common central band, if present, is sampled symmetrically.
        data, permitted = (image, valid) if i == j else (image[::-1], valid[::-1])
        phase = None if mid else j
        for y, x, w, limit in _seeds(data[a:b], permitted[a:b], phase, budget, height):
            yield (y + a if i == j else height - 1 - a - y), x, w, limit


def _strip(image, valid, y, x, offsets):
    cols = x[:, None] + offsets
    inside = (cols >= 0) & (cols < image.shape[1])
    np.clip(cols, 0, image.shape[1] - 1, out=cols)
    mask = valid[y[:, None], cols] & inside
    values = np.asarray(image[y[:, None], cols], dtype=float)
    values[~mask] = 0.
    return values, mask


def _profile(values, mask, w):
    """Measure the contiguous half-height interval around one ridge."""
    n = values.shape[1] // 2
    q = np.arange(len(values))
    # Use the higher of two local troughs as the baseline. A nearby
    # brighter fiber then contributes a valley rather than a distant sky.
    s = (w + 1) // 2
    smooth = ndi.uniform_filter1d(values, s, axis=1)
    trim = s // 2
    # An even box filter lies half a pixel left of the sample index.
    # Offset its right interval accordingly to give both flanks equal weight.
    offset = 1 - s % 2
    bg = np.maximum(smooth[:, trim:n-w//2].min(axis=1),
                    smooth[:, n+w//2+1+offset:values.shape[1]-trim+offset].min(axis=1))
    # Remove isolated shot-noise spikes on broad sections only. Median
    # filtering over a quarter of the band preserves monotone slopes.
    if w >= 9:
        values = ndi.median_filter(values, size=(1, 2*(w//8)+1))
    top = values[:, n-w//2:n+w//2+1].max(axis=1)
    half = (bg + top) / 2
    below = values < half[:, None]
    mid = n + np.sign(values[:, n+1] - values[:, n-1]).astype(int) * (
        values[:, n] < np.maximum(values[:, n-1], values[:, n+1]))
    pos = np.arange(values.shape[1])
    before = np.max(np.where((pos < mid[:, None]) & below, pos, 0), axis=1)
    after = np.min(np.where((pos > mid[:, None]) & below, pos, 2*n), axis=1)
    ok = mask.all(axis=1) & ~below[q, mid] & below[q, before] & below[q, after]

    def crossing(x, y):
        a, b = values[q, x], values[q, y]
        return x + (y - x) * np.divide(half - a, b - a, out=np.zeros_like(half),
                                        where=ok & (a != b))

    lo, hi = crossing(before, before + 1), crossing(after, after - 1)
    return ok, (hi + lo) / 2 - n, hi - lo, top, half


def _sections(image, valid, y, x, h, w):
    """Find the same ridge one survey window away in both directions."""
    offsets = np.arange(-2*w-h, 2*w+h+1)
    pair = []
    for sign in (-1, 1):
        a, mask = _strip(image, valid, y + sign*h, x, offsets * sign)
        means = ndi.uniform_filter1d(a, w, axis=1)
        span = 2*h + 1
        center = means[:, 2*w:2*w+span]
        sides = np.maximum(means[:, w:w+span], means[:, 3*w:3*w+span])
        response = center - sides
        complete = ndi.minimum_filter1d(mask, 4*w+1, axis=1)[:, 2*w:-2*w]
        response[~complete] = -np.inf
        pair.append((a, mask, response))
    # Require support on both sides. Prefer an axial step in a tie.
    score = np.minimum(pair[0][2], pair[1][2])
    order = np.argsort(np.abs(np.arange(-h, h + 1)), kind='stable')
    d = order[np.argmax(score[:, order], axis=1)]
    q = np.arange(len(d))
    ix = (q[:, None], d[:, None] + np.arange(4*w + 1))
    left, right = [_profile(a[ix], m[ix], w) for a, m, _ in pair]
    return score[q, d], d - h, left, right


def _interior(image, valid, y, x, h, left, middle, right, width):
    """Screen for two peaks inside one half-height interval.

    Follow the three measured centers and inspect the two quarter points.
    A sustained valley means that this combined width is ambiguous. Do
    not invent two individual widths from it or assume equal diameters.
    """
    d = np.arange(-h, h+1)
    yy = y[:, None] + d
    center = ((x+middle)[:, None] + np.maximum(-d, 0)*(left-middle)[:, None]/h
              + np.maximum(d, 0)*(right-middle)[:, None]/h)

    def sample(where):
        lo = np.floor(where).astype(int)
        fraction = where - lo
        hi = lo + (fraction > 0)
        inside = (lo >= 0) & (hi < image.shape[1])
        np.clip(lo, 0, image.shape[1]-1, out=lo)
        np.clip(hi, 0, image.shape[1]-1, out=hi)
        mask = inside & valid[yy, lo] & valid[yy, hi]
        a = np.where(mask, image[yy, lo], 0.).astype(float)
        b = np.where(mask, image[yy, hi], 0.).astype(float)
        return a + (b - a)*fraction, mask

    axis, on = sample(center)
    paired = np.ones(len(y), bool)
    for sign in (-1, 1):
        flank, known = sample(center + sign*width[:, None]/4)
        rise = flank - axis
        noise = np.std(rise, axis=1) * np.sqrt(2*np.log(len(d))/len(d))
        paired &= known.all(axis=1) & (np.mean(rise, axis=1) > noise)
    return on.all(axis=1), paired


def _measure(image, valid, y, x, w, limit):
    h = max(w, 2)
    inside = (y >= 2*h) & (y < image.shape[0] - 2*h)
    if not inside.any():
        return
    y, x = y[inside], x[inside]
    a, mask = _strip(image, valid, y, x, np.arange(-2*w, 2*w+1))
    keep, pos, width, top, half = _profile(a, mask, w)
    quality, shift, l, r = _sections(image, valid, y, x, h, w)
    keep &= quality > limit / 2
    left, right = -shift - l[1], shift + r[1]
    slope = (right - left) / (2*h)
    # An end cap or a spot loses contrast on at least one side. Require
    # mutual half-height support, compatible widths and a common axis.
    for side in (l, r):
        keep &= side[0] & (side[3] > half) & (top > side[4])
    keep &= (np.abs(slope) <= 1 + 0.5/h)
    keep &= (np.abs((left + right)/2 - pos) <= 0.5*width)
    widths = np.column_stack((l[2], width, r[2]))
    keep &= np.max(widths, axis=1) <= 2 * np.minimum(w, np.min(widths, axis=1))
    # Check continuity halfway to the flanking profiles and beyond them.
    for gap, radius in ((max(1, round(h/2)), w//4), (2*h, w//2)):
        for sign in (-1, 1):
            c = x + np.rint(pos + sign*gap*slope).astype(int)
            a, m = _strip(image, valid, y + sign*gap, c, np.arange(-radius, radius+1))
            keep &= np.any(m & (a > half[:, None]), axis=1)
    if not keep.any():
        return
    y, x, pos = y[keep], x[keep], pos[keep]
    width = np.median(widths[keep], axis=1)
    ok, paired = _interior(image, valid, y, x, h, left[keep], pos, right[keep], width)
    # Project each scanline measurement onto the normal of the local axis.
    width /= np.hypot(1, slope[keep])
    points = np.column_stack((y, x + np.rint(pos).astype(int)))
    return points[ok], width[ok], quality[keep][ok], paired[ok]


def measure_planar(image, valid):
    """Sample a bright-channel image without changing its data or mask.

    Return transverse widths in pixels and their corresponding integer
    (row, column) centers, the number of censored double peaks and an
    English explanation if no usable sections were found.
    """
    a = np.asarray(image)
    if a.ndim != 2 or np.shape(valid) != a.shape:
        raise ValueError("Planar survey requires a 2D image and matching mask.")
    valid = np.asarray(valid, dtype=bool) & np.isfinite(a)

    def empty(reason, paired=0):
        return dict(widths=np.empty(0), points=np.empty((0, 2), int),
                    paired=paired, reason=reason)

    if not valid.any():
        return empty("No finite pixels in this area.")
    origin = np.zeros(2, int)
    if not valid.all():
        rows = np.flatnonzero(valid.any(axis=1))
        cols = np.flatnonzero(valid.any(axis=0))
        origin = np.array([rows[0], cols[0]])
        crop = np.s_[rows[0]:rows[-1]+1, cols[0]:cols[-1]+1]
        a, valid = a[crop], valid[crop]

    candidates = []
    for axis in (0, 1):
        data = np.moveaxis(a, axis, 0)
        mask = np.moveaxis(valid, axis, 0)
        for args in _scan(data, mask):
            result = _measure(data, mask, *args)
            if result is not None:
                p, width, quality, paired = result
                if len(p):
                    candidates.append((p[:, ::-1] if axis else p, width, quality, paired))
    if not candidates:
        return empty("No complete, sustained transverse profiles.")

    points, widths, quality, paired = [np.concatenate(v) for v in zip(*candidates)]
    # Use a representative section per width along a ridge. Suppress
    # duplicates before censoring ambiguous sections to avoid substituting
    # a nearby lower-quality measurement of the same unresolved bundle.
    tree = cKDTree(points)
    free = np.ones(len(points), bool)
    keep = []
    # Break contrast ties by width and distance from the nearest pair of edges.
    edge = np.minimum(points, np.subtract(a.shape, 1) - points).sum(axis=1)
    for i in np.lexsort((edge, widths, -quality)):
        if free[i]:
            keep.append(i)
            free[tree.query_ball_point(points[i], max(1, widths[i]))] = False
    use = np.array(keep)
    measured = use[~paired[use]]
    if not len(measured):
        return empty("Only double-peaked cross sections were found.", len(use))
    return dict(widths=widths[measured], points=points[measured] + origin,
                paired=len(use)-len(measured), reason="")
