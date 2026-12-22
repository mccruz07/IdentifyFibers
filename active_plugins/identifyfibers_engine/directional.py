"""Hysteresis along local ridge directions in the planar Sato response."""

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from skimage.filters import threshold_otsu


def _axis(response, sigma):
    """Doubled tangent angles as unnormalized (cos, sin) pairs.

    The major eigenvector of the Hessian follows a bright ridge. Its
    sign is irrelevant. A repeated eigenvalue has no preferred axis.
    """
    smooth = ndi.gaussian_filter(response, sigma, mode="constant")
    second = [1., -2., 1.]
    first = [-.5, 0., .5]
    c = ndi.correlate1d(smooth, second, axis=1, mode="constant")
    c -= ndi.correlate1d(smooth, second, axis=0, mode="constant")
    s = ndi.correlate1d(smooth, first, axis=0, mode="constant")
    ndi.correlate1d(s, first, axis=1, mode="constant", output=s)
    s *= 2
    return c, s


def _has_structure(image, region):
    """Screen for positive spatial correlation within the ROI.

    Under independent zero-mean noise of variance v, the sum over E
    distinct undirected edges of products has mean zero and SD v*sqrt(E).
    Estimate mean and variance inside the ROI and use the same universal
    noise envelope as for the seed contrasts. This field-level diagnostic
    cannot distinguish correlated background from real fibers.
    """
    values = image[region]
    centered = np.where(region, image - values.mean(), 0.)
    variance = values.var()
    if not variance:
        return False
    envelope = variance * np.sqrt(2 * np.log(values.size))
    for left, right in _neighbors():
        pairs = np.count_nonzero(region[left] & region[right])
        if pairs and np.sum(centered[left] * centered[right]) > envelope * np.sqrt(pairs):
            return True
    return False


def _persistent_texture(signal, region, width):
    """Check for repeated spatial support when ridges dominate the contrast MAD.

    Evaluate the covariance one maximum apparent width away on the four
    lattice axes. Count at most one independent observation per width-square
    of support in the same universal envelope as the adjacent-sample test.
    This diagnostic can also respond to structured illumination or stripes.
    It never promotes pixels below the image-derived high cutoff to seeds.
    """
    step = max(1, int(np.ceil(width)))
    # Separate the two samples along the row or column. The two diagonal
    # shifts use the same Euclidean lag rounded to the nearest lattice pair.
    diag = max(1, int(np.rint(width / np.sqrt(2))))
    values = signal[region]
    centered = np.where(region, signal - values.mean(), 0.)
    variance = values.var()
    if variance <= 0:
        return False
    for dy, dx in ((0, step), (step, 0), (diag, diag), (diag, -diag)):
        if dy >= signal.shape[0] or abs(dx) >= signal.shape[1]:
            continue
        left = np.s_[:signal.shape[0]-dy, max(0, -dx):signal.shape[1]-max(0, dx)]
        right = np.s_[dy:, max(0, dx):signal.shape[1]-max(0, -dx)]
        pairs = np.count_nonzero(region[left] & region[right])
        if not pairs:
            continue
        covariance = np.sum(centered[left]*centered[right]) / pairs
        if covariance > variance * np.sqrt(2*np.log(values.size) * step**2 / pairs):
            return True
    return False


def _neighbors():
    return ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1, :], np.s_[1:, :]),
            (np.s_[:-1, :-1], np.s_[1:, 1:]), (np.s_[:-1, 1:], np.s_[1:, :-1]))


def _connected(candidates, seeds, c, s, angle):
    """Keep weak pixels connected to a seed by compatible axial steps."""
    n = int(candidates.sum())
    ids = np.full(candidates.shape, -1, np.int32)
    ids[candidates] = np.arange(n, dtype=np.int32)
    rows, cols = [], []
    # For each undirected lattice edge, the projection of the doubled
    # tangent on the doubled step is c, -c, s or -s. A positive value
    # means the step is closer to the tangent than to the normal.
    for (a, b), field, sign in zip(_neighbors(), (c, c, s, s), (1, -1, 1, -1)):
        allowed = (candidates[a] & candidates[b] & ~(seeds[a] & seeds[b]))
        allowed &= (field[a] > 0) if sign > 0 else (field[a] < 0)
        allowed &= (field[b] > 0) if sign > 0 else (field[b] < 0)
        ia, ib = ids[a][allowed], ids[b][allowed]
        ca, sa = c[a][allowed], s[a][allowed]
        cb, sb = c[b][allowed], s[b][allowed]
        turn = np.arctan2(np.abs(ca*sb - sa*cb), ca*cb + sa*sb)
        keep = turn <= np.deg2rad(2 * angle)
        rows.append(ia[keep])
        cols.append(ib[keep])
    i, j = np.concatenate(rows), np.concatenate(cols)
    edges = coo_matrix((np.ones(len(i), bool), (i, j)), shape=(n, n))
    count, component = connected_components(edges, directed=False)
    found = np.zeros(count, bool)
    found[component[ids[seeds]]] = True
    result = np.zeros_like(seeds)
    result[candidates] = found[component]
    return result


def _contrast_seeds(source, region, seeds, settings):
    """Check seed contrast against field variation at each sampled scale.

    Estimate the variation of the tested quantity itself. The finest
    scale alone can underestimate spatially correlated noise. Absence
    of measurable variation (e.g. sparse binary data) is not evidence
    against a fiber.
    """
    from scipy.special import ndtri
    widths = np.linspace(max(1., settings.min_width), max(1., settings.max_width),
                         settings.num_scales)
    sides = np.unique(2 * np.ceil(widths / 2).astype(int) + 1)
    # Universal threshold over locations and scales, with Gaussian MAD
    # consistency. A noise guard, not a calibrated significance test.
    factor = np.sqrt(2 * np.log(region.sum() * len(sides))) / ndtri(.75)
    a = np.where(region, source, 0).astype(np.float64)
    if not _has_structure(a, region):
        return np.zeros_like(seeds)
    # Remove the baseline before moving sums to avoid cancellation.
    a[region] -= a[region].min()
    if settings.polarity == "dark":
        a *= -1
    supported = np.zeros_like(seeds)
    tested = False

    def sums(data, width):
        box = ndi.uniform_filter(data, width, output=np.float64, mode="constant")
        box *= width**2
        return box

    # For a full rectangular field, counts in any odd square window
    # factor into the two clipped integer spans. Keep filtered counts
    # for arbitrary ROIs.
    rectangular = region.all()

    def counts(side):
        if not rectangular:
            return np.rint(sums(region, side))
        half = side // 2
        extents = []
        for size in region.shape:
            pos = np.arange(size)
            extents.append(np.minimum(size, pos + half + 1) - np.maximum(0, pos - half))
        return np.multiply.outer(*extents, dtype=np.float64)

    # Even a subpixel radius must include its two adjacent samples.
    for side in sides:
        # The surrounding ring has the area of eight neighboring boxes.
        inside = counts(side)
        surround = counts(3*side) - inside
        usable = region & (surround > 0)
        if not usable.any():
            continue
        inner = sums(a, side)
        outer = sums(a, 3*side) - inner
        full = rectangular and usable.all()
        if full:
            # Arrays are private workspaces. Avoid four full-field gathers.
            n, m = inside, surround
            inner /= n
            outer /= m
            inner -= outer
            np.reciprocal(n, out=n)
            np.reciprocal(m, out=m)
            n += m
            np.sqrt(n, out=n)
            inner /= n
            delta = inner.ravel()
        else:
            n, m = inside[usable], surround[usable]
            delta = (inner[usable]/n - outer[usable]/m) / np.sqrt(1/n + 1/m)
        median = np.median(delta)
        mad = np.median(np.abs(delta - median))
        del inside, surround, inner, outer, n, m
        if mad > 0:
            tested = True
            if full:
                supported |= delta.reshape(region.shape) > median + factor * mad
            else:
                supported[usable] |= delta > median + factor * mad
        del delta
    accepted = seeds & supported if tested else seeds
    if (settings.threshold_method == "ridge hysteresis" and not accepted.any()
            and _persistent_texture(a, region, settings.max_width)):
        return seeds
    return accepted


def foreground_support(signal, region):
    """Find the background population in the original signal, independent of Sato.

    Split the low side of Otsu once more to retain dim extensions. A discrete
    two-level image may have no lower subclass. In that case exclude just
    the background level. A constant field supplies no ridge evidence.
    """
    values = signal[region]
    if not values.size or values.min() == values.max():
        return np.zeros_like(region)
    high = threshold_otsu(values)
    dim = values[values < high]
    floor = threshold_otsu(dim) if dim.size else values.min()
    return region & (signal > floor)


def _ridge_support(signal, region, settings, evidence=None):
    """Reject valley floors using signed curvature at the central width scale.

    Under a locally straight tube model, longitudinal curvature vanishes.
    The Laplacian is then the transverse second derivative. A negative value
    characterizes a bright crest, a positive one the valley between crests.
    Keep zero-curvature plateaus. Normalize smoothing near ROI boundaries.
    """
    sigma = np.sqrt(max(1., settings.min_width)*max(1., settings.max_width))/2
    smooth = ndi.gaussian_filter(signal, sigma)
    if not region.all():
        weight = ndi.gaussian_filter(region.astype(np.float32), sigma)
        np.divide(smooth, weight, out=smooth, where=weight > 0)
    if evidence is not None:
        evidence.update(radius=sigma, smooth=smooth)
    return ndi.laplace(smooth) <= 0


def _weak_neighbors(accepted, possible, domain, settings):
    """Add nearby low-threshold ridges only where raw support persists.

    The search envelope extends one maximum expected width on either side
    of accepted support. Require independent weak evidence in the majority
    of each connected raw crest, meeting the same area limit as the mask.
    This places no seed in a distant component and never fills a valley.
    """
    if not accepted.any():
        return accepted
    radius = int(np.ceil(settings.max_width))
    envelope = ndi.maximum_filter(accepted, 2*radius+1)
    labels, count = ndi.label(domain & envelope, structure=np.ones((3,3), bool))
    total = np.bincount(labels.ravel(), minlength=count+1)
    seen = np.bincount(labels[possible], minlength=count+1)
    use = (seen >= settings.minimum_area) & (2*seen > total)
    use[0] = False
    return accepted | use[labels]


def hysteresis(response, region, settings, source, domain=None, evidence=None):
    """Estimate both thresholds from the ROI. Do not extrapolate past gaps."""
    valid = region & np.isfinite(response) & (response > 0)
    values = response[valid]
    if not values.size:
        return valid
    high = threshold_otsu(values)
    remainder = values[values < high]
    low = threshold_otsu(remainder) if remainder.size else high
    low, high = np.clip(np.array([low, high]) * settings.threshold_correction,
                        settings.threshold_lower, settings.threshold_upper)
    if evidence is not None:
        evidence["low"] = low
    strong = valid & (response >= high)
    strong = _contrast_seeds(source, region, strong, settings)
    possible = valid & (response >= low)
    if domain is not None and domain is not region:
        possible &= domain
        strong &= domain
    if not strong.any() or np.array_equal(strong, possible):
        return strong
    c, s = _axis(np.where(valid, response, 0), max(.5, settings.min_width / 2))
    result = _connected(possible, strong, c, s, settings.crossing_max_angle)
    if settings.threshold_method == "ridge hysteresis" and domain is not None:
        return _weak_neighbors(result, possible, domain, settings)
    return result
