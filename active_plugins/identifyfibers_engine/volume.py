"""Calibrated Sato enhancement, 3D centerlines and exclusive voxel ownership."""

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtri

from . import binary_contacts, volume_parallel, crossing, volume_tips
from .testcache11 import reuse_sato
from .thresholds import threshold_otsu
from .depth_contact import crossed_cores, recover_depth
from .volume_companion import beside
from .volume_fade import _lateral, link_fades
from .volume_geometry import (
    _MIN_WAVE, _curve_metrics, assign, component_distance, gaussian_volume, half_height_length, normalize,
)
from .volume_profile import extend
from .volume_ridges import (
    _CONNECTED, acceptable, separate_contact, spatial_support, supported_path,
)
from .volume_trace import traces, covered_return


@dataclass(frozen=True)
class Settings3D:
    width_min: float = 0.5
    width_max: float = 2.0
    min_length: float = 3.0
    correction: float = 1.0
    max_angle: float = 35.0
    hysteresis: bool = False
    ridge_hysteresis: bool = False
    continuity: bool = False
    depth_correction: bool = False


@dataclass
class VolumeResult:
    """Volume outputs. An external binary segmentation has no Sato response."""

    labels: np.ndarray
    centers: np.ndarray
    enhanced: Optional[np.ndarray]
    fibers: list


def _derivative(a, axis, kernel):
    """Three-tap reflect stencil with SciPy's double intermediate arithmetic."""
    if a.dtype != np.float32 or tuple(kernel) not in ((1, -2, 1), (-.5, 0, .5)):
        return ndi.correlate1d(a, kernel, axis, mode="reflect")
    v = np.moveaxis(a, axis, 0)
    if len(v) < 2:
        return np.zeros_like(a)
    result = np.empty(a.shape, dtype=float)
    dst = np.moveaxis(result, axis, 0)
    op = np.add if kernel[1] else np.subtract
    op(v[2:], v[:-2], out=dst[1:-1], dtype=float)
    # Half-sample reflection repeats the edge plane.
    op(v[1:2], v[:1], out=dst[:1], dtype=float)
    op(v[-1:], v[-2:-1], out=dst[-1:], dtype=float)
    if kernel[1]:
        result -= np.multiply(a, 2, dtype=float)
    else:
        result *= .5
    return result.astype(np.float32)


# Bound the two main work arrays independently. A Gaussian pass needs a
# several-sigma halo, whereas Hessian blocks need only one adjacent plane.
_SMOOTH_VOXELS = 12_000_000
_HESSIAN_VOXELS = 180_000


def _negative_pair(h):
    """First two float32 eigenvalues of small symmetric Hessians.

    For long batches, propose roots via the trigonometric cubic. Use each
    proposal only after checking that the first two exact roots lie in
    disjoint intervals rounding to the respective float32 values. Small
    batches, unresolved signs, near-coincident roots, poorly conditioned
    Hessians and coefficients near a rounding boundary use LAPACK.
    """
    if len(h) < 2048 or h.dtype != np.float32:
        return np.linalg.eigvalsh(h)[:, :2]
    # A provisional root can overflow, or step into the subnormal range.
    # Such cases are screened before returning. Let LAPACK handle ties.
    with np.errstate(invalid="ignore", divide="ignore", over="ignore", under="ignore"):
        values, safe = _rounded_roots(h)
    if not safe.all():
        values[~safe] = np.linalg.eigvalsh(h[~safe])[:, :2]
    return values


def _rounded_roots(h):
    """Propose the smallest two roots, then check both rounding bins."""
    a, b, c, d, e, f = [h[:, i, j].astype(float) for i, j in
                         ((0, 0), (1, 1), (2, 2), (1, 0), (2, 0), (2, 1))]
    trace = a + b + c
    mean = trace / 3.
    x, y, z = a - mean, b - mean, c - mean
    dd, ee, ff, twice = d*d, e*e, f*f, 2*d*e*f
    off = dd + ee + ff
    q = np.sqrt((x*x + y*y + z*z + 2*off)/6.)
    det0 = x*y*z + twice - x*ff - y*ee - z*dd
    theta = np.arccos(np.clip(det0 / (2*q*q*q), -1., 1.)) / 3.
    lo = mean + (2*q)*np.cos(theta + 2*np.pi/3)
    mid = trace - lo - (mean + (2*q)*np.cos(theta))
    values = np.column_stack([lo, mid]).astype(np.float32)
    del x, y, z, det0, lo, mid, q, theta

    # det(t I - H). Signs (-,+) then (+,-) on *ordered* intervals
    # enclose the two lowest roots of a monic cubic. Each endpoint must
    # be a safe distance from a float32 rounding midpoint, and the computed
    # polynomial must be separated from zero by more than its roundoff.
    s = np.abs(a)
    for v in (b, c, d, e, f):
        np.maximum(s, np.abs(v), out=s)
    quad = a*b + a*c + b*c - off
    det = a*b*c + twice - a*ff - b*ee - c*dd
    eps = np.finfo(float).eps
    margin = s * (64 * eps)
    # |t| <= 4s. The expanded cubic is bounded in absolute-term sum by
    # (4^3 + 3*4^2 + 6*4 + 6)s^3. Fewer than 32 rounding steps per term.
    guard = (32 * (64 + 48 + 24 + 6) * eps) * s*s*s
    # The sign of an exact zero cannot be inferred from an enclosure.
    safe = (values[:, 0] < values[:, 1]) & (values[:, 0] != 0) & (values[:, 1] != 0)

    def poly(t):
        return ((t - trace)*t + quad)*t - det

    for i in (0, 1):
        v = values[:, i]
        t = v.astype(float)
        left = .5*(np.nextafter(v, np.float32(-np.inf)) + t) + margin
        right = .5*(np.nextafter(v, np.float32(np.inf)) + t) - margin
        safe &= (left < right) & (left >= -4*s) & (right <= 4*s)
        if i == 0:
            safe &= (poly(left) < -guard) & (poly(right) > guard)
        else:
            safe &= (poly(left) > guard) & (poly(right) < -guard)
    return values, safe


def _sato_block(smooth, crop, sigma, spacing, valid, out):
    if not valid.any() or not smooth.any():
        return
    # Store each symmetric entry once. The contiguous planes avoid
    # strided reductions over every full Hessian before candidate selection.
    diag = []
    cross = []
    for i in range(3):
        diag.append(_derivative(smooth, i, [1, -2, 1])[crop] * (sigma / spacing[i]) ** 2)
        if i:
            first = _derivative(smooth, i, [-0.5, 0, 0.5])
            for j in range(i):
                v = _derivative(first, j, [-0.5, 0, 0.5])[crop]
                cross.append(v * sigma**2 / (spacing[i] * spacing[j]))

    # Sparse backgrounds produce many all-zero Hessians. Their response
    # is exactly zero; gather occupied samples before the double-precision
    # curvature tests when this saves work.
    selected = None
    domain = valid
    reference = out
    if np.count_nonzero(smooth != 0) < smooth.size // 2:
        keep = diag[0] != 0
        for entry in diag[1:] + cross:
            keep |= entry != 0
        keep &= valid
        selected = np.flatnonzero(keep)
        if not len(selected):
            return
        diag = [x.ravel()[selected] for x in diag]
        cross = [x.ravel()[selected] for x in cross]
        domain = True
        reference = out.ravel()[selected]

    a, b, c = [x.astype(float) for x in diag]
    d, e, f = [x.astype(float) for x in cross]
    size = np.abs(a)
    for x in (b, c, d, e, f):
        np.maximum(size, np.abs(x), out=size)
    margin = size * (64 * np.finfo(float).eps)
    candidate = domain & (size > 0)
    # Interlacing: a positive definite leading 2x2 block rules out two
    # negative eigenvalues. A negative leading minor guarantees a positive
    # eigenvalue, so a negative determinant then means exactly one negative.
    # Never use det < 0 alone: a negative definite Hessian shares this sign.
    #
    # With s=max|entry|, the 2x2 and 3x3 spectral norms are at most 2s
    # and 3s. Use (2s)*margin on the minor and (4s)^2*margin on the
    # determinant. Solve unresolved cases with LAPACK.
    minor = a*b - d*d
    minor_margin = 2 * size * margin
    candidate &= ~((a > margin) & (minor > minor_margin))
    det = c*minor + f*(2*d*e - a*f) - b*e*e
    # A positive diagonal also certifies a positive Rayleigh quotient.
    # In either case a strictly negative determinant excludes a second
    # negative eigenvalue. Leave the same rounding guard on the diagonal.
    positive = (minor < -minor_margin) | (a > margin) | (b > margin) | (c > margin)
    candidate &= ~(positive & (det < -8 * size * minor_margin))
    del minor, minor_margin, det

    # AM-GM gives sqrt(lambda1 * lambda2) <= (lambda3 - trace)/2
    # when the lower two eigenvalues are negative. Bound lambda3 by its
    # mean plus sqrt(2) standard deviations and skip scales provably
    # dominated by the accumulated response. Avoid cancellation by
    # evaluating the variance as a sum of squares.
    if out.any():
        disc = ((a-b)**2 + (b-c)**2 + (c-a)**2) / 2 + 3 * (d*d + e*e + f*f)
        upper = (np.sqrt(disc) - (a + b + c)) / 3
        # Compare using the same float32 product and square root as below,
        # including the subnormal range. The eigenvalues returned by
        # eigvalsh are cast from double precision to float32.
        upper = np.maximum(upper + margin, 0.) * (1 + np.finfo(np.float32).eps)
        upper = np.nextafter(upper.astype(np.float32), np.float32(np.inf))
        candidate &= (np.sqrt(upper * upper) > reference)
    if candidate.any():
        index = np.flatnonzero(candidate)
        h = np.empty((len(index), 3, 3), np.float32)
        for i, x in enumerate(diag):
            h[:, i, i] = x.ravel()[index]
        for (i, j), x in zip(((1, 0), (2, 0), (2, 1)), cross):
            h[:, i, j] = h[:, j, i] = x.ravel()[index]
        eigen = _negative_pair(h)
        value = np.sqrt(np.maximum(-eigen[:, 0], 0) * np.maximum(-eigen[:, 1], 0))
        # Reuse the selected indices where the output has a flat view.
        if selected is not None:
            index = selected[index]
        if out.flags.c_contiguous:
            flat = out.ravel()
            flat[index] = np.maximum(flat[index], value)
        else:
            out.flat[index] = np.maximum(out.flat[index], value)


def tubeness(image, valid, spacing, settings):
    """Multiscale Sato tubular response from a physical-coordinate Hessian."""
    original = normalize(image, valid)
    out = np.zeros_like(original)
    if not original.any():
        return out
    nz, ny, nx = image.shape
    block = max(1, _SMOOTH_VOXELS // (ny * nx))
    # Keep full X rows and balance Y and Z to reduce the fraction of
    # repeated halo work. One-plane tiles otherwise use three Z planes
    # for every derivative. Keep the original workspace bound.
    budget = max(1, _HESSIAN_VOXELS // nx)
    rows = min(ny, int(np.sqrt(budget)))
    depth = min(block, budget // rows)
    rows = budget // depth
    for sigma in np.unique(
        np.geomspace(settings.width_min / 2, settings.width_max / 2, 3)
    ):
        scales = sigma / spacing
        halo = int(4 * scales[0] + 0.5) + 1
        for start in range(0, nz, block):
            stop = min(nz, start + block)
            lo, hi = max(0, start - halo), min(nz, stop + halo)
            # Extending the physical field with zero adds two artificial
            # negative curvatures along a bright volume edge. Reflect at
            # acquisition faces. Normalize over known samples near holes
            # or parent boundaries so missing pixels are not dark samples.
            smooth = gaussian_volume(original[lo:hi], scales, mode="reflect")
            if not valid[lo:hi].all():
                weight = gaussian_volume(valid[lo:hi].astype(np.float32), scales,
                                             mode="reflect")
                np.divide(smooth, weight, out=smooth, where=weight > 0)
                del weight
            for z in range(start, stop, depth):
                end = min(stop, z + depth)
                z0, z1 = max(0, z - 1), min(nz, end + 1)
                for y in range(0, ny, rows):
                    bottom = min(ny, y + rows)
                    y0, y1 = max(0, y - 1), min(ny, bottom + 1)
                    region = np.s_[z:end, y:bottom]
                    crop = np.s_[z - z0:end - z0, y - y0:bottom - y0]
                    _sato_block(
                        smooth[z0 - lo:z1 - lo, y0:y1],
                        crop,
                        sigma,
                        spacing,
                        valid[region],
                        out[region],
                    )
            del smooth
    return normalize(out, valid)


def _contrast_floor(contrast, valid, independent):
    """Guard against correlated fluctuations remaining after filtering.

    Neighbor differences alone underestimate the variance of a spatially
    smooth background. Measure it at the scale actually used for tracing.
    For Gaussian background, either half of the interquartile range is
    sigma * Phi^-1(0.75). The narrower side limits inflation from one-sided
    contamination by bright tubes or the dark halos of broad structures.
    A tied quartile gives no new noise estimate (e.g. sparse counts).
    """
    sample = contrast.ravel() if valid.all() else contrast[valid]
    if not sample.size:
        return independent
    lower, center, upper = np.percentile(sample, (25, 50, 75))
    sigma = min(center - lower, upper - center) / ndtri(0.75)
    if sigma <= 0:
        return independent
    return max(independent, center + 3 * sigma)


def _face_weights(shape, scales):
    """Blur a full validity mask with zero padding at lower cost.

    Before each separable pass the mask is constant on that axis. Each
    output depends only on distance to the nearer face, capped at the
    kernel radius. Keep a single representative of each distance. Using
    the original SciPy passes in axis order retains float32 rounding
    between axes even at corners of small stacks.
    """
    weights = np.ones((1,) * len(shape), np.float32)
    indices = []
    for axis, (n, sigma) in enumerate(zip(shape, scales)):
        pos = np.arange(n)
        radius = int(4 * sigma + .5)  # SciPy's default finite Gaussian support
        near = np.minimum(np.minimum(pos, n - 1 - pos), radius)
        indices.append(near)
        if radius == 0:
            continue
        extent = list(weights.shape)
        extent[axis] = min(n, 2 * radius + 1)
        weights = ndi.gaussian_filter1d(np.broadcast_to(weights, extent),
                                        sigma, axis=axis, mode="constant")
        keep = [slice(None)] * len(shape)
        keep[axis] = slice(near.max() + 1)
        weights = weights[tuple(keep)]
    return weights, indices


def _full_gaussian_weights(shape, scales):
    weights, indices = _face_weights(shape, scales)
    return weights[np.ix_(*indices)]


def _normalize_faces(blurred, scales):
    """Normalize independent XY planes in place without expanding a Z stack."""
    weights, (z, y, x) = _face_weights(blurred.shape, scales)
    np.maximum(weights, 1e-7, out=weights)
    # Cache the most recent face distance. All interior planes share it.
    last = None
    for plane, k in zip(blurred, z):
        if last != k:
            divisor = weights[k, y[:, None], x]
            last = k
        plane /= divisor


def _contrast_evidence(raw, valid, spacing, cfg, *, include_noiseless=False):
    """Estimate local bright-ridge contrast and the noise of its small-scale average."""
    signal = normalize(raw, valid)
    estimates = []
    complete = valid.all()
    for axis in range(3):
        a = np.moveaxis(signal, axis, 0)
        differences = a[1:] - a[:-1]
        if not complete:
            domain = np.moveaxis(valid, axis, 0)
            differences = differences[domain[1:] & domain[:-1]]
        if differences.size >= 16:
            # A strict majority of exact zeros makes both medians zero.
            if np.count_nonzero(differences != 0) * 2 < differences.size:
                estimates.append(0.)
                del differences
                break
            median = np.median(differences, overwrite_input=True)
            np.subtract(differences, median, out=differences)
            np.abs(differences, out=differences)
            mad = np.median(differences, overwrite_input=True)
            estimates.append(mad / 0.95387255)
            if estimates[-1] <= 0:
                del differences
                break
        del differences
    noise = min(estimates, default=0.)
    if noise <= 0 and not include_noiseless:
        return None
    small = (cfg.width_min / 2) / spacing
    large = (2 * cfg.width_max) / spacing

    def mean(sigma):
        blurred = gaussian_volume(signal, sigma, mode="constant")
        if complete:
            _normalize_faces(blurred, sigma)
        else:
            weight = gaussian_volume(valid.astype(np.float32), sigma, mode="constant")
            np.maximum(weight, 1e-7, out=weight)
            blurred /= weight
        return blurred

    center = mean(small)
    contrast = mean(large)
    np.subtract(center, contrast, out=contrast)
    gain = 1.0
    for sigma in small:
        radius = int(4 * sigma + 0.5)
        x = np.arange(-radius, radius + 1)
        kernel = np.exp(-0.5 * (x / sigma) ** 2)
        gain *= np.linalg.norm(kernel) / kernel.sum()
    independent = 3 * noise * gain
    if not include_noiseless:
        return contrast, independent
    floor = _contrast_floor(contrast, valid, independent)
    # A diffuse field can have larger fluctuations than a faint tube.
    # Compare cutoff / predicted on-axis response for two background
    # scales. A Gaussian cylinder of transverse variance r2 retains
    # r2/(r2 + s^2) of its peak after isotropic Gaussian blur of scale s.
    # The median scale in log width gives a single nominal radius.
    r2 = cfg.width_min * cfg.width_max / 4
    at_small = r2 / (r2 + (cfg.width_min/2)**2)
    at_large = r2 / (r2 + (2*cfg.width_max)**2)
    ratio = (at_small - .5) / (at_small - at_large)
    # Require the extra scale to clear the same field-size envelope used
    # for raw signal seeds. Skip its filter if it cannot improve contrast.
    envelope = max(1., np.sqrt(2*np.log(np.count_nonzero(valid)))/3)
    if floor * ratio > independent * envelope:
        local = mean(np.sqrt(r2)/spacing)
        np.subtract(center, local, out=local)
        cutoff = _contrast_floor(local, valid, independent) * envelope
        if 0 < cutoff < floor * ratio:
            return local, cutoff
    return contrast, floor


def _box_envelope(values, domain, size, upper):
    """Separable extrema by combining overlapping shifted intervals.

    The original filter uses half-sample reflection. For a centered
    max/min box, simply truncating the support at an image face gives
    exactly the same set of distinct samples.
    """
    op = np.maximum if upper else np.minimum
    source = values.copy()
    if not domain.all():
        source[~domain] = -np.inf if upper else np.inf
    target = np.empty_like(source)
    for axis, width in enumerate(size):
        reach = 0
        radius = min(width // 2, source.shape[axis] - 1)
        while reach < radius:
            # At a face, the center must already cover every sample
            # between it and a shifted center outside the volume.
            step = min(radius - reach, reach + 1)
            a, b = np.moveaxis(source, axis, 0), np.moveaxis(target, axis, 0)
            b[:step] = a[:step]
            op(a[step:], a[:-step], out=b[step:])
            op(b[:-step], a[step:], out=b[:-step])
            source, target = target, source
            reach += step
    return source


def _bright_side(contrast, floor, valid, spacing, cfg):
    """Constrain 3D growth to locally brighter sides of raw contrast edges.

    A high Sato response alone may identify an entire halo of a blurred
    tube. Use the central physical scale sampled by tubeness(), including
    the adjacent voxel along each axis. In this box, the side closer to
    the local contrast maximum belongs to the bright tube. Exclude holes
    from both envelopes. Keep supported bright plateaus and reject the
    nonpositive background even when noise cannot be estimated.
    """
    radius = np.sqrt(cfg.width_min * cfg.width_max) / 2
    size = 2 * np.ceil(radius / spacing).astype(int) + 1
    support = valid & (contrast > 0) & (contrast >= floor)
    nz, ny, nx = valid.shape
    depth = max(1, _SMOOTH_VOXELS // (ny * nx))
    halo = int(size[0] // 2)
    for z in range(0, nz, depth):
        end = min(nz, z + depth)
        if not support[z:end].any():
            continue
        lo, hi = max(0, z - halo), min(nz, end + halo)
        domain = valid[lo:hi]
        values = contrast[lo:hi]
        high = _box_envelope(values, domain, size, True)
        low = _box_envelope(values, domain, size, False)
        high -= values
        np.subtract(values, low, out=low)
        inner = slice(z - lo, end - lo)
        support[z:end] &= high[inner] <= low[inner]
        del high, low
    return support


def _assign(mask, paths, image, spacing):
    """Keep the wave-size override used by the heap equivalence audit."""
    return assign(mask, paths, image, spacing, min_wave=_MIN_WAVE)


def _recover(strong, possible, support, contrast, floor, spacing, cfg, n, *, roi=None, ridge=None, raw=None):
    """Return the retained foreground and supported single-tube reconstructions."""
    # One third of the contrast cutoff is an effective noise scale.
    # The empirical guard can include an offset from the local background.
    # Dual seeds must exceed both the local floor and a field-size envelope.
    sigma = floor / 3
    signal = possible & (contrast > max(floor, sigma * np.sqrt(2 * np.log(n))))
    strong = strong & support
    seeds = strong | (signal & support)
    core = ndi.binary_propagation(seeds, structure=_CONNECTED, mask=possible & support)
    if not strong.any():
        return core, []
    # The looser domain proposes transitions only. Do not flood the entire
    # support, which would fill dark valleys separating neighboring tubes.
    groups, count = ndi.label(core | signal, _CONNECTED)
    eligible = np.bincount(groups[strong], minlength=count+1)
    accepted = core.copy()
    routes = []
    anchors = np.zeros(count+1, bool)
    taken = np.zeros(count+1, bool)
    step = np.linalg.norm(spacing)
    for key, box in enumerate(ndi.find_objects(groups), 1):
        if not eligible[key]:
            continue
        span = np.asarray([s.stop-s.start-1 for s in box])*spacing
        # At least one width of uninterrupted strong signal is needed.
        extent = np.linalg.norm(span)
        anchors[key] = (eligible[key]-1) * step >= cfg.width_max and extent >= cfg.width_max
        if extent < max(cfg.min_length, 2*cfg.width_max):
            continue
        valid = groups[box] == key
        subset = core[box] & valid
        path = supported_path(contrast[box], valid, subset, spacing, cfg, floor=floor)
        if path is None:
            path = _lateral(contrast[box], valid, subset, strong[box], spacing, cfg, floor)
        if path is not None and acceptable(path, contrast[box], floor, spacing, cfg):
            # Keep measured core widths. Add only the signal-supported trace.
            accepted[box][tuple(path.T)] = True
            routes.append(path + [s.start for s in box])
            taken[key] = True
        if not taken[key] and spacing[0] > min(spacing[1:]):
            pair = recover_depth(contrast[box], valid, subset, spacing, cfg, floor,
                                 None if roi is None else roi[box])
            if pair is not None:
                for part in pair:
                    accepted[box][tuple(part.T)] = True
                    routes.append(part + [s.start for s in box])
                taken[key] = True
        if not taken[key]:
            pair = volume_parallel.recover_pair(contrast, subset, spacing, cfg, floor, n, box, roi,
                                                ridge, groups, key, raw=raw)
            if pair is not None:
                for part in pair:
                    accepted[box][tuple(part.T)] = True
                    routes.append(part + [s.start for s in box])
                taken[key] = True
    link_fades(accepted, routes, contrast, floor, spacing, cfg, n, roi,
               strong, possible, signal, groups, anchors, taken, ridge=ridge)
    extend(accepted, routes, contrast, floor, spacing, cfg, n, roi,
           strong, possible, groups, anchors)
    del groups, core, seeds, signal
    beside(accepted, routes, contrast, floor, spacing, cfg, n, roi, strong, ridge)
    return accepted, routes


def _orientation(curve):
    xyz = curve[:, ::-1].copy()
    xyz -= xyz.mean(axis=0)
    values, axes = np.linalg.eigh(xyz.T @ xyz)
    if values[-1] <= 0 or values[-1] - values[-2] <= 1e-6 * values[-1]:
        return np.nan, np.nan
    x, y, z = axes[:, -1]
    if np.hypot(x, y) < 1e-8:
        return np.nan, 90.0
    if y < -1e-12 or (abs(y) <= 1e-12 and x < 0):
        x, y, z = -x, -y, -z
    return np.degrees(np.arctan2(y, x)) % 180, np.degrees(np.arctan2(z, np.hypot(x, y)))


FEATURES = (
    "PathLength_um",
    "VoxelPathLength_um",
    "EndToEnd_um",
    "Straightness",
    "Volume_um3",
    "ApparentWidth_um",
    "Azimuth_deg",
    "Inclination_deg",
    "IntensityMean",
    "IntensityIntegrated",
    "TouchesImageEdge",
    "FallbackTrace",
    "HalfHeightLength_um",
    "ComponentPathCount",
    "TouchesAnalysisEdge",
    "RejoiningPathCount",
)


def _rejoining_counts(paths):
    """Both tips of one open path touch the same other open path.
    Some points of the former must be off the latter to form a detour.
    """
    from collections import defaultdict
    owners = defaultdict(set)
    open_ends = {}
    for i, p in enumerate(paths):
        if p is None:
            continue
        a, b = tuple(p[0]), tuple(p[-1])
        if a != b:
            open_ends[i] = (a,b)
            owners[a].add(i)
            owners[b].add(i)
    for i in open_ends:
        for pt in paths[i][1:-1]:
            key = tuple(pt)
            if key in owners:
                owners[key].add(i)
    exclusive = set()
    for i,(a,b) in open_ends.items():
        for j in owners[a].intersection(owners[b]) - {i}:
            pair = tuple(sorted((i,j)))
            if pair in exclusive:
                continue
            support = set(map(tuple,paths[j]))
            if any(tuple(q) not in support for q in paths[i][1:-1]):
                exclusive.add(pair)

    counts = [0] * len(paths)
    for i, j in exclusive:
        counts[i] += 1
        counts[j] += 1
    return counts


def analyze_volume(image, spacing, settings=None, mask=None, parents=None, binary=None, cut_log=None):
    """Optionally record normalized (low, high) cutoffs in cut_log for each evaluated ROI."""
    image = np.asarray(image)
    settings = settings or Settings3D()
    spacing = np.asarray(spacing, float)
    if settings.depth_correction and (binary is not None or not settings.ridge_hysteresis):
        raise ValueError("Depth correction requires a grayscale volume with ridge hysteresis.")
    if settings.continuity and (binary is not None or not settings.ridge_hysteresis):
        raise ValueError("Continuity requires a grayscale volume with ridge hysteresis.")
    if image.ndim != 3 or min(image.shape) < 1:
        raise ValueError("Expected a grayscale volume with axes Z,Y,X.")
    if image.shape[0] < 2:
        raise ValueError(
            "Volume mode requires at least two Z planes. Use 2D image for one plane."
        )
    if spacing.shape != (3,) or not np.isfinite(spacing).all() or min(spacing) <= 0:
        raise ValueError("Specify three positive finite voxel sizes in Z,Y,X order.")
    if not np.isfinite(list(vars(settings).values())).all() or not (
        0 < settings.width_min <= settings.width_max
        and settings.min_length >= 0
        and settings.correction > 0
        and 0 <= settings.max_angle <= 90
    ):
        raise ValueError("Check fiber widths, length, threshold factor and angle.")
    for item in (mask, parents, binary):
        if item is not None and np.shape(item) != image.shape:
            raise ValueError(
                "All masks and parent objects must match the input Z,Y,X dimensions."
            )
    if parents is not None:
        parents = np.asarray(parents)
        if not np.issubdtype(parents.dtype, np.integer) or np.any(parents < 0):
            raise ValueError("Parent labels must be nonnegative integers.")
    valid = np.isfinite(image)
    if mask is not None:
        valid &= np.asarray(mask, bool)
    if binary is not None:
        binary = np.asarray(binary)
        if binary.dtype != bool:
            raise ValueError("External segmentation must be binary.")
    result = VolumeResult(
        np.zeros(image.shape, np.int32),
        np.zeros(image.shape, bool),
        None if binary is not None or parents is None else np.zeros(image.shape, np.float32),
        [],
    )
    if parents is None:
        regions = [(0, tuple(slice(0, n) for n in image.shape))]
    else:
        ids, inverse = np.unique(parents[valid & (parents > 0)], return_inverse=True)
        dense = np.zeros(image.shape, np.int32)
        dense[valid & (parents > 0)] = inverse + 1
        regions = zip(ids, ndi.find_objects(dense))
    for parent, box in regions:
        if parents is not None and binary is None:
            # The reflected Gaussian must see the real acquisition face,
            # never a cropped parent face. Allow its full support plus
            # the one-sample central difference stencil along each axis.
            halo = np.floor(4 * (settings.width_max / 2) / spacing + .5).astype(int) + 1
            box = tuple(slice(max(0, s.start - h), min(n, s.stop + h))
                        for s, n, h in zip(box, image.shape, halo))
        roi = valid[box]
        if parents is not None:
            roi = (parents[box] == parent) & roi
        raw = image[box]
        # A clipped outline can bias lengths. For irregular domains test
        # only assigned voxels and their face neighbors, without allocating
        # another dense 3D mask.
        whole_roi = parents is None and roi.all()
        evidence = None
        repairs = []
        if binary is None:
            # Fit independently within each parent. Only detection and contrast
            # support see the adjusted volume. Ownership and intensity statistics
            # below always read the unmodified acquisition.
            detection = raw
            if settings.depth_correction:
                from .depth10 import prepare
                fit = {}
                detection = prepare(raw, roi, spacing, settings, diagnostics=fit)
            response = reuse_sato(
                tubeness, detection, roi,
                (settings.width_min, settings.width_max, tuple(spacing),
                 settings.depth_correction),
                spacing, settings,
            )
            if parents is None:
                # tubeness already returns a fresh float32 image with zeros
                # outside the ROI. Do not gather and copy the entire volume.
                result.enhanced = response
            else:
                result.enhanced[box][roi] = response[roi]
            positives = response[roi & (response > 0)]
            if not positives.size:
                continue
            high = threshold_otsu(positives)
            foreground = roi & (response > 0) & (response >= high * settings.correction)
            allowed = None
            if (settings.hysteresis or settings.ridge_hysteresis) and foreground.any():
                weak = positives[positives < high]
                if weak.size:
                    low = threshold_otsu(weak) * settings.correction
                    allowed = roi & (response > 0) & (response >= low)
                del weak
            if cut_log is not None:
                upper = float(high * settings.correction)
                cut_log.append((float(low) if allowed is not None else upper, upper))
            del positives, response
            if foreground.any() and settings.ridge_hysteresis:
                if not spatial_support(detection, roi):
                    continue
            if foreground.any():
                evidence = _contrast_evidence(detection, roi, spacing, settings,
                                              include_noiseless=settings.ridge_hysteresis)
                if settings.ridge_hysteresis:
                    contrast, floor = evidence
                    support = _bright_side(contrast, floor, roi, spacing, settings)
                    if allowed is None:
                        foreground &= support
                    else:
                        foreground, repairs = _recover(
                            foreground, allowed, support, *evidence, spacing, settings,
                            np.count_nonzero(roi), roi=roi, ridge=result.enhanced[box], raw=detection)
                        allowed = None
                    del support
                if allowed is not None and foreground.any():
                    foreground = ndi.binary_propagation(
                        foreground, structure=np.ones((3, 3, 3), bool), mask=allowed)
            del allowed, detection
        else:
            foreground = roi & binary[box]
        components, n = ndi.label(foreground, structure=np.ones((3, 3, 3)))
        if binary is not None:
            boxes = binary_contacts.resolve_diagonals(components, n, spacing, settings)
        else:
            boxes = ndi.find_objects(components)
        diagonal = np.linalg.norm(spacing)
        recovered = {}
        for path in repairs:
            recovered.setdefault(components[tuple(path[0])], []).append(path)
        for number, sub in enumerate(boxes, 1):
            comp = components[sub] == number
            size = comp.sum()
            if size < 2:
                continue
            if binary is None and settings.ridge_hysteresis:
                # With at most three sites there is no degree-three
                # junction. A connected component with exactly one site
                # per plane along an axis is a chain as well. Else a
                # trace may revisit a junction, so size alone cannot
                # bound the number of steps. Use its measured arc.
                if size <= 3 or size == max(comp.shape):
                    if size * diagonal < settings.min_length:
                        continue
                    if comp.size == size and size == max(comp.shape):
                        if size * spacing[comp.shape.index(size)] < settings.min_length:
                            continue
            offset = np.array([b.start + s.start for b, s in zip(box, sub)])
            # The thinning graph only uses distances in the geodesic
            # fallback. Delay them until a supported-path check or a
            # retained trajectory actually needs the width field.
            distance = None
            single = None
            if (binary is None and settings.ridge_hysteresis and number not in recovered
                    and np.linalg.norm((np.asarray(comp.shape)-1)*spacing) >= max(
                        2*settings.width_max, settings.min_length)):
                distance = component_distance(comp, spacing)
                single = supported_path(
                    evidence[0][sub], comp, comp, spacing, settings, distance=distance
                )
                if single is not None and not acceptable(
                        single, evidence[0][sub], evidence[1], spacing, settings):
                    single = None
            if single is not None:
                candidates = [single]
                fallback = True
            elif number in recovered:
                candidates = [p - [s.start for s in sub] for p in recovered[number]]
                fallback = True
            else:
                candidates, fallback = traces(
                    comp, distance, spacing, settings.max_angle,
                    max(settings.width_max, 2 * min(spacing)),
                    # Ridge recovery examines the complete candidate set.
                    evidence=(evidence[0][sub], evidence[1])
                    if evidence is not None and not settings.ridge_hysteresis else None,
                )
                # Recheck an apparent split at an axial overpass without
                # adding any voxels or overriding binary input.
                if binary is None and settings.ridge_hysteresis and len(candidates) > 2:
                    pair = crossed_cores(comp, evidence[0][sub], evidence[1], spacing, settings)
                    if pair is not None:
                        candidates, fallback = pair, True
                if binary is None and settings.ridge_hysteresis and len(candidates) == 1:
                    pair = separate_contact(comp, candidates[0], evidence[0][sub],
                                            evidence[1], spacing, settings)
                    if pair is not None:
                        candidates, fallback = pair, True
                if binary is None and settings.ridge_hysteresis and candidates:
                    pair = crossing.split(comp, raw[sub], spacing, settings.width_max,
                                          settings.min_length, settings.max_angle, candidates)
                    if pair is not None and all(acceptable(
                            p, evidence[0][sub], evidence[1], spacing, settings) for p in pair):
                        candidates, fallback = pair, True
                if (binary is None and settings.ridge_hysteresis and not fallback
                        and len(candidates) == 1):
                    alt = covered_return(comp, candidates[0], spacing, settings)
                    if alt is not None and acceptable(alt, evidence[0][sub], evidence[1],
                                                      spacing, settings):
                        candidates = [alt]
            if settings.continuity and not fallback and len(candidates) > 1:
                candidates = volume_tips.reconnect(
                    candidates, comp, evidence[0][sub], evidence[1], spacing, settings)
            paths = []
            lengths = []
            for path in candidates:
                curve, length, voxel_length = _curve_metrics(
                    path, spacing, minimum=settings.min_length)
                if curve is None:
                    continue
                if evidence is not None:
                    contrast, floor = evidence
                    if np.median(contrast[sub][tuple(path.T)]) < floor:
                        continue
                if length >= settings.min_length and length > 0:
                    paths.append(path)
                    lengths.append((curve, length, voxel_length))
            if not paths:
                continue
            if distance is None:
                distance = component_distance(comp, spacing)
            grown = _assign(comp, paths, raw[sub], spacing)
            bounds = ndi.find_objects(grown, max_label=len(paths))
            component_paths = sum(b is not None for b in bounds)
            # Limit comparisons to measured objects in this parent and
            # connected component. Discarded candidates cannot flag a fiber.
            returning = (_rejoining_counts(
                [path if b is not None else None for path, b in zip(paths, bounds)]
            ) if component_paths > 1 else [0] * len(paths))
            for i, (path, (curve, length, voxel_length)) in enumerate(
                zip(paths, lengths), 1
            ):
                box_i = bounds[i - 1]
                if box_i is None:
                    continue
                vox = np.argwhere(grown[box_i] == i) + [s.start for s in box_i]
                if not len(vox):
                    continue
                original = raw[sub][tuple(vox.T)]
                end = np.linalg.norm((path[-1] - path[0]) * spacing)
                # Closed paths repeat the first voxel for arc length. Use
                # each loop vertex once for width and principal direction.
                if np.array_equal(path[0], path[-1]):
                    samples = path[:-1]
                    az, inc = _orientation(samples * spacing)
                else:
                    samples = path
                    az, inc = _orientation(curve)
                widths = 2 * distance[tuple(samples.T)]
                points = path + offset
                vox += offset
                label = len(result.fibers) + 1
                result.labels[tuple(vox.T)] = label
                result.centers[tuple(points.T)] = True
                border = np.any((vox == 0) | (vox == np.asarray(image.shape) - 1))
                cut = border
                if not cut and not whole_roi:
                    local = vox - [s.start for s in box]
                    cut = np.any((local == 0) | (local == np.asarray(roi.shape)-1))
                    if not cut:
                        cut = any(not roi[tuple((local + sign*unit).T)].all()
                                  for unit in np.eye(3,dtype=int) for sign in (-1,1))
                optical_length = np.nan
                if binary is None and settings.ridge_hysteresis and not cut:
                    # The contrast array has the parent ROI as its origin.
                    local_origin = np.array([s.start for s in sub]) * spacing
                    optical_length = half_height_length(
                        curve + local_origin, spacing, evidence[0], evidence[1],
                        roi, settings.width_max)
                values = (
                    length,
                    voxel_length,
                    end,
                    min(1.0, end / length),
                    len(vox) * spacing.prod(),
                    np.mean(widths),
                    az,
                    inc,
                    np.mean(original, dtype=float),
                    np.sum(original, dtype=float),
                    int(border),
                    int(fallback),
                    optical_length,
                    component_paths,
                    int(cut),
                    returning[i - 1],
                )
                result.fibers.append(
                    dict(
                        parent=int(parent),
                        path=points,
                        centroid=vox.mean(axis=0),
                        **dict(zip(FEATURES, values)),
                    )
                )
                if settings.depth_correction:
                    result.fibers[-1]["DepthLogSlopePerUm"] = fit["slope"]
                    result.fibers[-1]["DepthBackgroundRange"] = fit["background_range"]
    return result
