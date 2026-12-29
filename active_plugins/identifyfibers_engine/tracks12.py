"""Two-dimensional filament tracing in position and axial orientation.

This is a separate detector. The data are sampled at several angles at the
same location. A path may pass through another path without consuming its
orientation node. Only the subsequent region measurement uses exclusive
pixel labels. All calculations here use pixel coordinates.
"""
from functools import lru_cache

import numpy as np
from scipy import fft, ndimage as ndi
from scipy.spatial import cKDTree
from scipy.special import ndtri
from skimage.draw import line

from . import coherence
from .thresholds import threshold_otsu


def geometry(cfg):
    """Transverse FWHM and longitudinal RMS extent of a minimum-length rod."""
    width = np.sqrt(max(1., cfg.min_width)) * np.sqrt(max(1., cfg.max_width))
    fine = width / np.sqrt(8 * np.log(2))
    axial = max(width, cfg.minimum_length / cfg.pixel_size / np.sqrt(12))
    # Sample a transverse sigma or less per bin at one axial sigma.
    # Use complete quadrants, with at least two samples per quadrant.
    if axial > 128 or np.pi * axial / fine > 128:
        raise ValueError("Oriented tracks needs at most 128 angles and 128 pixels "
                         "of axial sigma. Check widths and minimum length.")
    n = 4 * max(2, int(np.ceil(np.pi * axial / (4 * fine))))
    angle = np.arange(n) * np.pi / n
    return width, fine, axial, np.column_stack((np.sin(angle), np.cos(angle)))


def _responses(image, roi, fine, axial, dirs, pad):
    # Symmetric extension at the image edge. We retain only the valid
    # convolution, so the DFT cannot link opposite sides of the image.
    yy, xx = np.mgrid[-pad:pad+1, -pad:pad+1]
    x = np.pad(np.where(roi, image, 0), pad, mode="symmetric")
    h, w = x.shape
    shape = tuple(fft.next_fast_len(a, real=True) for a in (h, w))
    data = fft.rfft2(x, shape)
    valid = None
    if not roi.all():
        valid = fft.rfft2(np.pad(roi.astype(np.float32), pad, mode="symmetric"), shape)

    def apply(kernel):
        spectrum = fft.rfft2((kernel / kernel.sum()).astype(np.float32), shape)
        response = fft.irfft2(data * spectrum, shape)[2*pad:h, 2*pad:w]
        if valid is not None:
            weights = fft.irfft2(valid * spectrum, shape)[2*pad:h, 2*pad:w]
            np.divide(response, weights, out=response, where=roi & (weights > 0))
            response[~roi] = 0
        return response

    peak = np.empty((len(dirs),) + image.shape, np.float32)
    bg = apply(np.exp(-.5 * ((yy / axial)**2 + (xx / axial)**2)))
    for i, (sy, sx) in enumerate(dirs):
        p, q = yy * sy + xx * sx, yy * sx - xx * sy
        peak[i] = apply(np.exp(-.5 * ((p / axial)**2 + (q / fine)**2))) - bg
    # Avoid promoting numerical noise to a ridge on an empty background.
    guard = np.finfo(np.float32).eps * np.ceil(np.log2(h * w)) * x.max()
    peak[peak <= guard] = 0
    return peak


def _nodes(response, dirs, threshold, box):
    """Quadratic interpolation at maxima in angle and across the ridge.

    Rows contain subpixel y,x, tangent dy,dx, strength and integer y,x.
    Keep different angular peaks at the same pixel. The half-open tests
    admit one sample on a two-pixel plateau.
    """
    points = []
    n = len(dirs)
    for i, (sy, sx) in enumerate(dirs):
        im = response[i]
        field = (im >= threshold) & (im > 0)
        field &= im > response[i-1]
        field &= im >= response[(i+1) % n]
        axis = int(abs(sy) > abs(sx))
        sig, test = [np.moveaxis(ar, axis, 0) for ar in (im, field)]
        test[1:] &= sig[1:] > sig[:-1]
        test[:-1] &= sig[:-1] >= sig[1:]
        y, x = np.nonzero(field[box])
        if not len(y):
            continue
        y += box[0].start
        x += box[1].start
        a, b = (x, y) if axis else (y, x)
        m = im[y, x]
        left = sig[np.maximum(a-1, 0), b]
        right = sig[np.minimum(a+1, len(sig)-1), b]
        denom = (m-left) + (m-right)
        interior = (a > 0) & (a < len(sig)-1)
        da = np.divide(.5 * (right-left), denom, out=np.zeros_like(m), where=interior)
        ll, rr = response[i-1, y, x], response[(i+1) % n, y, x]
        angle = (i + .5 * (rr-ll) / ((m-ll) + (m-rr))) * np.pi / n
        pos = np.column_stack((y, x)).astype(float)
        pos[:, axis] += da
        points.append(np.column_stack((pos, np.sin(angle), np.cos(angle), m, y, x)))
    return np.vstack(points) if points else np.empty((0, 7))


def _cutoffs(v, cfg):
    # A robust universal noise scale for the peak image, combined with
    # nested Otsu splits. This is an effect-size rule, not a p-value.
    m = np.median(v)
    sd = np.median(abs(v - m)) / ndtri(.75)
    universal = m + sd * np.sqrt(2 * np.log(len(v)))
    split = threshold_otsu(v)
    lower = v[v < split]
    low = threshold_otsu(lower) if len(lower) > 0 else split
    cuts = np.array([max(low, universal / 2), max(universal, split)])
    return np.clip(cuts * cfg.threshold_correction, cfg.threshold_lower, cfg.threshold_upper)


def _detect(image, roi, cfg, tile=None, cut_log=None):
    """Bound angular memory. All tiles share thresholds and a single graph."""
    width, fine, axial, dirs = geometry(cfg)
    pad = int(np.ceil(4 * axial))
    # Budget ~64 MiB for the interior orientation stack. Include a halo
    # for the angular kernels and one more pixel for spatial peak finding.
    if tile is None:
        tile = int(np.sqrt((64 * 1024**2) / (4 * len(dirs))))
    h, w = image.shape
    area = np.zeros_like(roi)
    enhanced = np.zeros_like(image, dtype=np.float32)
    single = max(h, w) <= tile

    def windows():
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                target = (slice(y, min(h, y+tile)), slice(x, min(w, x+tile)))
                if not roi[target].any():
                    continue
                outer = tuple(slice(max(a.start-pad-1, 0), min(a.stop+pad+1, size))
                              for a, size in zip(target, image.shape))
                inside = tuple(slice(a.start-b.start, a.stop-b.start)
                               for a, b in zip(target, outer))
                yield target, outer, inside

    for target, outer, inside in windows():
        stack = _responses(image[outer], roi[outer], fine, axial, dirs, pad)
        enhanced[target] = stack[(slice(None),) + inside].max(axis=0)
        if not single:
            del stack
    scale = enhanced.max()
    if not scale or np.ptp(enhanced[roi]) == 0:
        return enhanced, area, np.empty((0, 7)), 0., width
    enhanced /= scale
    low, high = _cutoffs(enhanced[roi], cfg)
    if cut_log is not None:
        cut_log.append((float(low), float(high)))
    area = (enhanced > 0) & (enhanced >= low) & roi
    candidates = []
    for target, outer, inside in windows():
        if not single:
            stack = _responses(image[outer], roi[outer], fine, axial, dirs, pad)
        local = _nodes(stack, dirs, low * scale, inside)
        del stack
        for offset in (0, 5):
            local[:, offset] += outer[0].start
            local[:, offset+1] += outer[1].start
        candidates.append(local)
    p = np.concatenate(candidates)
    # Scan by image position, independent of the order of tiles.
    return enhanced, area, p[np.lexsort((p[:, 6], p[:, 5]))], high, width


def _chains(p, cfg):
    """Mutually preferred oriented neighbors on the 8-connected grid."""
    a, b = cKDTree(p[:, :2]).query_pairs(np.sqrt(5), output_type="ndarray").T
    d = p[b, :2] - p[a, :2]
    u, v = p[a, 2:4], p[b, 2:4]
    dot = np.abs((u * v).sum(1))
    f, g = (d * u).sum(1), (d * v).sum(1)
    dist = (d * d).sum(1)
    # Residual squared transverse error at the two ends, with an
    # angular mismatch penalty. One pixel is the sampling uncertainty.
    cost = (dist - f*f + dist - g*g) + (1-dot)
    ok = (dot >= np.cos(np.deg2rad(cfg.crossing_max_angle))) & (cost <= 1.)
    ok &= np.minimum(abs(f), abs(g)) >= .5
    ok &= np.max(abs(p[a, 5:] - p[b, 5:]), axis=1) <= 1
    a, b = (2*a + (f < 0))[ok], (2*b + (g > 0))[ok]
    score = np.tile((cost + dist)[ok], 2)
    ends, partners = np.r_[a, b], np.r_[b, a]
    best = np.full(2 * len(p), np.inf)
    np.minimum.at(best, ends, score)
    good = score == best[ends]
    n = np.bincount(ends[good], minlength=len(best))
    good &= n[ends] == 1
    mate = np.full(len(best), -1, int)
    mate[ends[good]] = partners[good]
    keep = (mate[a] == b) & (mate[b] == a)
    mate.fill(-1)
    mate[a[keep]], mate[b[keep]] = b[keep], a[keep]
    return [np.asarray(items) // 2 for items in _walk(mate) if len(items) > 1]


def _walk(mate):
    """Open paths first, then cyclic paths. The opposite end is i XOR 1."""
    seen = np.zeros(len(mate) // 2, bool)
    for i in np.r_[np.flatnonzero(mate < 0), np.arange(0, len(mate), 2)]:
        if seen[i // 2]:
            continue
        part = []
        while i >= 0 and not seen[i // 2]:
            part.append(i)
            seen[i // 2] = True
            i = mate[i ^ 1]
        yield part


def _consensus(group, neighbors):
    """Only edges common to all maximum-weight solutions survive.

    A tip is allowed to remain free. Tips do not have a natural left/right
    partition, so ordinary bipartite assignment need not solve this problem.
    """
    @lru_cache(maxsize=None)
    def solve(tokens):
        if not tokens:
            return 0., frozenset()
        h, rest = tokens[0], tokens[1:]
        best, common = solve(rest)
        for k in rest:
            if k not in neighbors[h]:
                continue
            score, pairs = solve(tuple(q for q in rest if q != k))
            score += neighbors[h][k]
            pairs = pairs | {(h, k)}
            if score > best:
                best, common = score, pairs
            elif score == best:
                common = common & pairs
        return best, common

    _, chosen = solve(tuple(sorted(group)))
    solve.cache_clear()
    return chosen


def _pair_graph(n, edges):
    """Bound the exact solver by component. Abstain in crowded components."""
    neighbors = {}
    for i, j, weight in edges:
        neighbors.setdefault(i, {})[j] = weight
        neighbors.setdefault(j, {})[i] = weight
    mate = np.full(n, -1, int)
    done = set()
    skipped = 0
    for i in neighbors:
        if i in done:
            continue
        todo, group = {i}, set()
        while todo:
            j = todo.pop()
            group.add(j)
            todo.update(neighbors[j].keys() - group)
        done.update(group)
        # Safety budget 2**16 subsets per ambiguous neighborhood.
        # This bound never promotes a lower-quality match.
        if len(group) > 16:
            skipped += 1
            continue
        chosen = [sorted(group)] if len(group) == 2 else _consensus(group, neighbors)
        for h, k in chosen:
            mate[h], mate[k] = k, h
    return mate, skipped


def _assemble(p, chains, cfg, support, net, width):
    if len(chains) < 2 or not cfg.reconstruct_crossings:
        return chains, 0
    tips = np.array([[ch[0], ch[-1]] for ch in chains]).ravel()
    v = p[tips, :2]
    other = np.array([[ch[min(cfg.tangent_points, len(ch)-1)],
                       ch[-min(cfg.tangent_points+1, len(ch))]] for ch in chains]).ravel()
    uv = p[tips, 2:4]
    uv = uv * np.where(((v - p[other, :2]) * uv).sum(1) > 0, 1, -1)[:, None]
    radius = min(cfg.max_width, cfg.minimum_length / cfg.pixel_size) if cfg.minimum_length else width
    a, b = cKDTree(v).query_pairs(radius, output_type="ndarray").T
    d = v[b] - v[a]
    dist = np.linalg.norm(d, axis=1)
    da, db = (uv[a] * d).sum(1), (-uv[b] * d).sum(1)
    cos = -(uv[a] * uv[b]).sum(1)
    # Both rays must face the gap. Compare their *directions* independently
    # of a one-pixel offset in the short chord that connects them.
    ok = (a // 2 != b // 2) & (cos >= np.cos(np.radians(cfg.crossing_max_angle)))
    ok &= (dist > 0) & (np.minimum(da, db) >= 0)
    miss = np.maximum(dist**2 - .5 * (da*da + db*db), 0.)
    ok &= miss <= (width / 2)**2
    edges = []
    coords = p[tips, 5:].astype(int)
    for i in np.flatnonzero(ok):
        q, r = a[i], b[i]
        ij = line(*coords[q], *coords[r])
        if not support[ij].all():
            continue
        if len(ij[0]) > 2 and not (net[ij][1:-1] > 0).any():
            continue
        gain = cos[i] * np.exp(-.5 * (miss[i] / (width / 2)**2 + (dist[i]/radius)**2))
        edges.append((q, r, gain))
    mate, skipped = _pair_graph(len(tips), edges)
    output = []
    for walk in _walk(mate):
        parts = [chains[i // 2][::1 if i % 2 == 0 else -1] for i in walk]
        output.append(np.concatenate(parts))
    return output, skipped


def _densify(coords):
    jumps = np.flatnonzero(np.max(abs(np.diff(coords, axis=0)), axis=1) > 1)
    if not len(jumps):
        return coords
    now, parts = 0, []
    for k in jumps:
        parts.append(coords[now:k+1])
        parts.append(np.stack(line(*coords[k], *coords[k+1]), axis=1)[1:-1])
        now = k+1
    parts.append(coords[now:])
    return np.concatenate(parts)


def _valley(pts, source, roi, width, cfg, noise):
    """Rescue a track if a parallel neighbor occupies a nominal flank.

    Locate troughs on the median normal profile. Require both sides to
    fall and at least one side to rise again. Use the same offsets along
    the whole path so random per-sample minima cannot create a valley.
    """
    span = cfg.tangent_points
    t = np.arange(len(pts))
    tangent = pts[np.minimum(t+span, t[-1])] - pts[np.maximum(0, t-span)]
    normal = tangent[:, ::-1] * np.array([1., -1.])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1.)
    radii = np.arange(1, int(np.ceil(1.5 * width)) + 1)
    offset = np.r_[0, radii, -radii]
    q = (pts[:, None, :] + normal[:, None, :] * offset[None, :, None]).transpose(2, 0, 1)
    valid = ndi.map_coordinates(roi, q, order=1, output=np.float32, mode="constant") >= 1.
    samples = ndi.map_coordinates(source, q, order=1, mode="constant")
    points = samples[valid.all(1)]
    if not len(points):
        return False
    avg = np.median(points, axis=0)
    l, r = np.split(avg[1:], 2)
    a, b = np.argmin(l), np.argmin(r)
    if min(avg[0]-l[a], avg[0]-r[b]) <= noise:
        return False
    if max(max(l[a:])-l[a], max(r[b:])-r[b]) <= noise:
        return False
    left, right = points[:, a+1], points[:, b+1+len(l)]
    center = points[:, 0]
    delta = center - (left+right) / 2
    return np.median(center - np.maximum(left, right)) > np.hypot(noise, np.std(delta))


def _local_excess(img, roi, width):
    def filt(sigma):
        smoothed = ndi.gaussian_filter(img, sigma)
        if not roi.all():
            weight = ndi.gaussian_filter(roi.astype(np.float32), sigma)
            np.divide(smoothed, weight, out=smoothed, where=roi)
        return smoothed

    # RMS radial distances of half a diameter and two diameters.
    return filt(width / np.sqrt(8.)) - filt(width * np.sqrt(2.))


def _supported_runs(points, net, width, image, roi, noise):
    """Cut internal runs without local contrast spanning a full diameter.

    The elongated filter alone can interpolate over a break. Use a distinct,
    short-range signal test before counting length. Brief negative fluctuations
    remain tolerable, but a missing run cannot promote two short objects.
    """
    excess = net[tuple(points.T)]
    unsupported = excess <= 0
    cuts = np.flatnonzero(np.diff(np.r_[False, unsupported, False])).reshape(-1, 2)
    start = 0
    for left, right in cuts:
        if right - left < width / np.sqrt(2):
            continue
        delta = np.diff(points[left:right], axis=0)
        if 1 + np.hypot(delta[:, 0], delta[:, 1]).sum() < width:
            continue
        # A bright transverse fiber can depress the *isotropic* local
        # excess of a weaker one. Verify the suspected gap against two
        # flanks perpendicular to this path before splitting it.
        v = points[right-1] - points[left]
        norm = np.hypot(*v)
        if norm:
            q = points[left:right]
            normal = np.array([v[1], -v[0]]) * width / norm
            side = np.array([q + normal, q - normal]).transpose(2, 0, 1)
            valid = ndi.map_coordinates(roi, side, order=1, output=np.float32)
            if (valid >= 1).all():
                flanks = ndi.map_coordinates(image, side, order=1)
                if np.median(image[tuple(q.T)] - flanks.max(0)) > noise:
                    continue
        yield start, left
        start = right
    yield start, len(points)


def _empty_strips(image):
    """An empty transverse cut is never evidence for a connector."""
    empty = image == 0
    if not empty.any():
        return empty
    # Classify an exact-zero sample only when its immediate flank samples
    # are also blank along a grid direction. Preserve isolated dropouts.
    return (ndi.minimum_filter1d(empty, 3, axis=0) |
            ndi.minimum_filter1d(empty, 3, axis=1))


def trace(image, roi, cfg, cut_log=None):
    enhanced, support, p, upper, width = _detect(np.sqrt(image), roi, cfg, cut_log=cut_log)
    if not len(p):
        return enhanced, np.zeros_like(roi), [], 0
    blank = _empty_strips(image)
    support &= ~blank
    p = p[support[p[:, 5].astype(int), p[:, 6].astype(int)]]
    if not len(p):
        return enhanced, np.zeros_like(roi), [], 0
    net = _local_excess(image, roi, width)
    chains, skipped = _assemble(p, _chains(p, cfg), cfg, support, net, width)
    coords = p[:, 5:7].astype(np.int32)
    paths = []
    noise = coherence.fluctuation(image, roi)
    for ids in chains:
        points = _densify(coords[ids])
        if not support[tuple(points.T)].all():
            continue
        # The angular filter may extend beyond a physical endpoint.
        for start, end in _supported_runs(points, net, width, image, roi, noise):
            part = points[start:end]
            positive = np.flatnonzero(net[tuple(part.T)] > noise)
            if len(positive) < 2:
                continue
            part = part[positive[0]:positive[-1]+1]
            if np.max(enhanced[tuple(part.T)]) < upper:
                continue
            if (not coherence.contrast_support(part, image, roi, noise, cfg)[0]
                    and not _valley(part, image, roi, width, cfg, noise)):
                continue
            paths.append(part)
    track = np.zeros_like(roi)
    if paths:
        track[tuple(np.vstack(paths).T)] = True
    mask = (support | ((net > noise) & roi)) & ((net > 0) | track) & ~blank
    mask &= ndi.binary_dilation(track, iterations=int(np.ceil(width)), structure=np.ones((3, 3)))
    components, _ = ndi.label(mask, structure=np.ones((3, 3)))
    keep = np.bincount(components.ravel()) >= cfg.minimum_area
    keep[0] = False
    paths = [q for q in paths if keep[components[tuple(q[0])]]]
    return enhanced, keep[components], paths, skipped
