"""Estimate apparent tube widths on the acquired planes of a calibrated stack.

Estimate a local 3D direction in physical space, then read the perpendicular
profile on an acquired XY plane. This avoids axial interpolation or projection.
The widths include the microscope response. They only guide filter settings.
"""
import math

import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtri


# Work budgets, not thresholds on sample brightness or target diameters.
_LEVEL_SAMPLES = 16384
_TILE_BUDGET = 8192
_PROFILE_BUDGET = 1024
_RAY_PIXELS = 64
_BOX_VOXELS = 128 * 1024
_NEIGHBORS = np.ones((3, 3, 3), bool)


def _floor(plane, valid, envelope):
    """Per-plane location and universal noise envelope in original units."""
    if np.count_nonzero(valid) <= _LEVEL_SAMPLES:
        y, x = np.nonzero(valid)
        offsets = ((1, 0), (0, 1))
    else:
        # Match opposite sampling locations and both neighbor directions.
        # The two halves must give the same background after reflection.
        step = int(math.ceil(math.sqrt(plane.size / _LEVEL_SAMPLES)))

        def grid(n):
            count = max(1, int(math.ceil(n/(2*step))))
            indices = (2*np.arange(count)+1)*n // (4*count)
            return np.unique(np.r_[indices, n-1-indices])

        y, x = np.ix_(grid(plane.shape[0]), grid(plane.shape[1]))
        sel = np.nonzero(valid[y,x])
        y, x = y[sel[0],0], x[0,sel[1]]
        offsets = ((1, 0), (0, 1), (-1, 0), (0, -1))
    if not len(y):
        return None
    a = plane[y, x].astype(float)
    base = float(np.median(a))
    dif = []
    for dy, dx in offsets:
        yy = np.clip(y+dy, 0, plane.shape[0]-1) if dy else y
        xx = np.clip(x+dx, 0, plane.shape[1]-1) if dx else x
        pair = valid[yy, xx] & ((yy != y) | (xx != x))
        dif.append(plane[yy[pair], xx[pair]] - a[pair])
    dif = np.concatenate(dif)
    if not dif.size:
        return None
    # Independent Gaussian neighbors differ by sqrt(2) times the signal
    # noise. Plane dispersion additionally guards against correlated noise.
    spread = max(np.median(np.abs(dif)) / math.sqrt(2), np.median(np.abs(a-base)))
    noise = spread / ndtri(.75)
    return base, base + noise * envelope


def _adjacent(plane, valid, base, envelope):
    """Quantized plateaus can have zero MAD even under sparse shot noise.

    Test centered products between adjacent bright pixels. For B pairs
    the standard deviation under independent Bernoulli sampling is
    p*(1-p)*sqrt(B). This is a spatial screen, not a significance level.
    """
    high = valid & (plane > base)
    p = np.count_nonzero(high) / np.count_nonzero(valid)
    for a, v in ((high, valid), (high.T, valid.T)):
        pairs = np.count_nonzero(v[1:] & v[:-1])
        together = np.count_nonzero(a[1:] & a[:-1])
        sides = (np.count_nonzero(a[1:] & v[:-1]) +
                 np.count_nonzero(v[1:] & a[:-1]))
        if together - p*sides + p*p*pairs > p*(1-p)*math.sqrt(pairs)*envelope:
            return True
    return False


def _intervals(n, side):
    """Mirror tile boundaries about the acquired center, including odd extents."""
    count = (n + side - 1) // side
    if n % 2 and count % 2 == 0:
        count += 1
    edges = [(2 * n * i + count) // (2 * count) for i in range(count // 2 + 1)]
    edges += [n - v for v in reversed(edges[:(count + 1) // 2])]
    return tuple(zip(edges, edges[1:]))


def _site_key(point, shape):
    """Distances to opposite faces survive Z reversal and XY exchange."""
    z, y, x = point
    nz, ny, nx = shape
    horizontal = (nx, min(x, nx-1-x))
    vertical = (ny, min(y, ny-1-y))
    return min(z, nz-1-z), min(horizontal, vertical), max(horizontal, vertical)


def _seeds(raw, mask):
    """Spatially stratified bright samples. No projections or resampling."""
    n = np.count_nonzero(mask)
    if not n:
        return []
    # Universal noise threshold for the total number of sampled voxels.
    envelope = math.sqrt(2 * math.log(n))
    side = max(4, int(math.ceil(math.sqrt(raw.size / _TILE_BUDGET))))
    candidates = []
    rows = _intervals(raw.shape[1], side)
    cols = _intervals(raw.shape[2], side)
    for z, (plane, valid) in enumerate(zip(raw, mask)):
        valid = np.isfinite(plane) & valid
        levels = _floor(plane, valid, envelope)
        if levels is None:
            continue
        base, cutoff = levels
        if not valid.all():
            plane = np.where(valid, plane, -np.inf)
        if plane.max() <= cutoff:
            continue
        if cutoff == base and not _adjacent(plane, valid, base, envelope):
            continue
        ny, nx = plane.shape
        for y, end_y in rows:
            for x, end_x in cols:
                tile = plane[y:end_y, x:end_x]
                dy, dx = divmod(int(tile.argmax()), tile.shape[1])
                yy, xx = y+dy, x+dx
                peak = float(plane[yy, xx])
                if peak <= cutoff:
                    continue
                if np.count_nonzero(tile == peak) > 1:
                    # Place a tied seed near the center of its plateau.
                    tied = np.argwhere(tile == peak)
                    offset = tied * len(tied) - tied.sum(axis=0)
                    dist = np.einsum("ij,ij->i", offset, offset)
                    if dist.min() == 0:
                        dy, dx = tied[dist.argmin()]
                    else:
                        dy, dx = min(tied[dist == dist.min()],
                                     key=lambda v: _site_key((z, y+v[0], x+v[1]), raw.shape))
                    yy, xx = y+dy, x+dx
                if not 0 < yy < ny-1 or not 0 < xx < nx-1:
                    continue
                near = plane[yy-1:yy+2, xx-1:xx+2]
                if near.max() > peak or np.count_nonzero(near > cutoff) < 2:
                    continue
                candidates.append(((z, yy, xx), peak, base))
    if len(candidates) > _PROFILE_BUDGET:
        # Sample across the full contrast distribution. Taking every nth
        # seed in storage order makes reversing a stack change its scale.
        candidates.sort(key=lambda q: (q[1]-q[2], q[1], _site_key(q[0], raw.shape)))
        ids = np.linspace(0, len(candidates)-1, _PROFILE_BUDGET, dtype=int)
        return [candidates[i] for i in ids]
    return candidates


def _crossings(profile, known, half):
    """Return both half-height crossing distances in sample steps."""
    seen = (profile <= half) | ~known
    if not seen.any(axis=1).all():
        return None
    k = seen.argmax(axis=1)
    i = np.arange(2)
    if not k.all() or not known[i, k].all():
        return None
    above = profile[i, k-1]
    below = profile[i, k]
    return (k-1) + (above - half) / (above - below)


def _diameter(raw, valid, point, pitch, half):
    """First XY chord, an upper bound for centering the physical 3D window."""
    z, y, x = point
    width = np.inf
    for line, allowed, c, step in (
        (raw[z, y, :], valid[z, y, :], x, pitch[2]),
        (raw[z, :, x], valid[z, :, x], y, pitch[1]),
    ):
        reach = min(c, len(line)-1-c, _RAY_PIXELS)
        indices = c + np.array([[-1], [1]]) * np.arange(reach+1)
        samples = line[indices].astype(float)
        pair = _crossings(samples, allowed[indices] & np.isfinite(samples), half)
        if pair is not None:
            width = min(width, pair.sum()*step)
    return width


def _tangent(raw, valid, point, pitch, diameter, half, peak):
    """Use the long axis of a connected, locally elongated half-height core."""
    reach = np.minimum(np.ceil(2*diameter / pitch), raw.shape).astype(int)
    lo, hi = np.maximum(0, point-reach), np.minimum(raw.shape, point+reach+1)
    if np.prod(hi-lo) > _BOX_VOXELS:
        return None
    box = tuple(slice(a, b) for a, b in zip(lo, hi))
    part = raw[box]
    keep = (part > half) & valid[box] & np.isfinite(part)
    regions, _ = ndi.label(keep, structure=_NEIGHBORS)
    home = point-lo
    if not keep[tuple(home)]:
        return None
    connected = regions == regions[tuple(home)]
    # Reject a single-slice core if the local neighborhood contains
    # disconnected bright structures on adjacent planes.
    if (connected[home[0]].sum() == connected.sum() and
            keep[home[0]].sum() < keep.sum()):
        return None
    # Ignore defocused copies below half the local contrast maximum.
    if part[connected].max() - peak > 2 * (peak-half):
        return None
    cloud = (np.argwhere(connected) - home) * pitch
    if len(cloud) < 3:
        return None
    centroid = cloud.mean(axis=0)
    centered = cloud-centroid
    values, vectors = np.linalg.eigh(centered.T @ centered)
    # A tube must be elongated by a factor of two in spatial spread
    # relative to the second principal axis. Exclude blobs and sheets.
    if values[-1] <= 4 * values[-2]:
        return None
    tangent = vectors[:, -1]
    extent = cloud @ tangent
    if np.linalg.norm(centroid - tangent*(centroid @ tangent)) > diameter/2:
        return None
    # Less than one observed lateral pixel of drift cannot define an angle.
    if np.all(np.ptp(extent) * np.abs(tangent[1:]) < pitch[1:]):
        tangent = np.array([1., 0., 0.])
    return tangent, min(-extent.min(), extent.max())


def _measure(raw, valid, point, pitch, tangent, half, extent):
    """Width on one XY plane normal to the estimated 3D axis."""
    normal = np.array([tangent[2], -tangent[1]])
    if not normal.any():
        # An axial tube has no unique lateral normal. For square pixels,
        # require two resolved chords and use the area-equivalent width
        # of the ellipse with those diameters. Never break a tie by axis order.
        if pitch[1] == pitch[2]:
            a = _chord(raw, valid, point, pitch, np.array([1., 0.]), half, extent)
            b = _chord(raw, valid, point, pitch, np.array([0., 1.]), half, extent)
            return None if a is None or b is None else math.sqrt(a*b)
        normal[int(pitch[2] < pitch[1])] = 1.
    return _chord(raw, valid, point, pitch, normal, half, extent)


def _chord(raw, valid, point, pitch, normal, half, extent):
    z, y, x = point
    normal /= np.linalg.norm(normal)
    delta = normal / pitch[1:]
    step = 1. / np.max(np.abs(delta))
    reach = min(_RAY_PIXELS, int(np.ceil(extent/step))+1)
    ray = np.arange(reach+1) * np.array([[-1], [1]])
    coordinates = np.array([y, x])[:, None, None] + (step * delta)[:, None, None] * ray
    low = np.maximum(point[1:]-reach, 0)
    patch = (z,) + tuple(slice(a, b+reach+1) for a, b in zip(low, point[1:]))
    coordinates -= low[:, None, None]
    allowed = valid[patch] & np.isfinite(raw[patch])
    data = np.where(allowed, raw[patch], 0.).astype(float, copy=False)
    profile = ndi.map_coordinates(data, coordinates, order=1, prefilter=False)
    weight = ndi.map_coordinates(allowed, coordinates, order=1, output=float,
                                 mode="constant", cval=0., prefilter=False)
    measured = weight >= 1 - 4*np.finfo(float).eps
    pair = _crossings(profile, measured, half)
    if pair is None:
        return None
    width = pair.sum() * step
    # At least two directional samples across the profile and one width
    # of longitudinal support on either side of the candidate.
    if width > extent or width < 2*np.linalg.norm(normal*pitch[1:]):
        return None
    # Both flanks must be observed. A border, masked hole or second peak
    # within one diameter makes the local calibration ambiguous.
    test = int(math.ceil(width/step))
    if test > reach or not measured[:, :test+1].all():
        return None
    bright = profile[:, :test+1] > half
    if np.any(bright[:, 1:] & ~bright[:, :-1]):
        return None
    return width


def measure_volume(image, valid, spacing):
    """Estimate representative lateral full widths at half height, in µm.

    Parameters are ordered Z,Y,X, with finite positive physical spacing.
    The input is a bright-on-dark Z,Y,X stack with an aligned valid mask.
    The returned points are the corresponding integer Z,Y,X voxel indices.
    Empty measurements include an explanatory reason.
    """
    image, valid = np.asarray(image), np.asarray(valid, bool)
    pitch = np.asarray(spacing, float)
    if image.ndim != 3 or valid.shape != image.shape:
        raise ValueError("Expected a Z,Y,X volume and a matching analysis mask.")
    if pitch.shape != (3,) or not np.isfinite(pitch).all() or np.any(pitch <= 0):
        raise ValueError("Specify positive finite Z,Y,X voxel sizes in micrometers.")
    if image.shape[0] < 2 or min(image.shape[1:]) < 3:
        seeds = []
    else:
        seeds = _seeds(image, valid)
    widths, points = [], []
    for seed, peak, base in seeds:
        point = np.array(seed)
        half = base + .5 * (peak-base)
        if not peak > half:
            continue
        diameter = _diameter(image, valid, point, pitch, half)
        if not np.isfinite(diameter) or diameter < 2 * pitch[1:].min():
            continue
        fit = _tangent(image, valid, point, pitch, diameter, half, peak)
        if fit is None:
            continue
        tangent, extent = fit
        width = _measure(image, valid, point, pitch, tangent, half, extent)
        if width is not None:
            widths.append(width)
            points.append(seed)
    if not seeds:
        reason = "No bright spatially supported peaks in the volume."
    elif not widths:
        reason = "No resolved lateral profile with a supported 3D axis."
    else:
        reason = ""
    return dict(widths=np.asarray(widths, float),
                points=np.asarray(points, int).reshape(-1, 3),
                reason=reason, candidates=len(seeds))
