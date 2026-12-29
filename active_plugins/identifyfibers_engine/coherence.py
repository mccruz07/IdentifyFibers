"""Optional support for bright filaments against a granular background.

The spatial scales below come from the requested diameter and minimum
length. The contrast test is an effect-size rule, not a statistical test.
Only detection uses these arrays. Quantitation still uses the input image.
"""

import numpy as np
from scipy import ndimage as ndi

from .thresholds import threshold_otsu


def _mean(a, sigma, region, weight):
    result = ndi.gaussian_filter(a, sigma)
    if weight is not None:
        np.divide(result, weight, out=result, where=weight > 0)
        result[~region] = 0
    return result


def _differences(a, region, axis):
    """Centered gradient with one-sided estimates near mask boundaries."""
    left = np.moveaxis(a, axis, 0)
    valid = np.moveaxis(region, axis, 0)
    delta = np.diff(left, axis=0)
    adjacent = valid[1:] & valid[:-1]
    delta[~adjacent] = 0
    gradient = np.zeros_like(left)
    gradient[:-1] = delta
    gradient[1:] += delta
    interior = gradient[1:-1]
    interior[adjacent[:-1] & adjacent[1:]] *= 0.5
    return np.moveaxis(gradient, 0, axis)


def _scale(settings):
    return np.sqrt(max(1.0, settings.min_width) * max(1.0, settings.max_width))


def _background_scale(settings):
    return max(_scale(settings), settings.minimum_length / (2 * settings.pixel_size))


def support_margin(settings):
    # scipy.ndimage.gaussian_filter truncates the default kernel at 4 sigma.
    return int(4 * _background_scale(settings) + 0.5)


def response(a, sato, region, settings):
    """Weight the Sato response by local anisotropy and positive contrast."""
    width = _scale(settings)
    inside = None if region.all() else region.astype(np.float32)

    def weights(sigma):
        if inside is not None:
            return ndi.gaussian_filter(inside, sigma)

    # A radius w/2 in two dimensions corresponds to RMS radius sqrt(2)*sigma.
    fine = width / np.sqrt(8.0)
    coarse = _background_scale(settings)
    support = weights(fine)
    local = _mean(a, fine, region, support)
    background = _mean(a, coarse, region, weights(coarse))
    contrast = np.maximum(local - background, 0.0)
    del background
    gy = _differences(local, region, 0)
    gx = _differences(local, region, 1)
    # Tensor anisotropy (lambda1-lambda2)/(lambda1+lambda2). The kernel
    # normalization cancels in this ratio. Outside gradients are zero.
    xx, yy = gx * gx, gy * gy
    total = ndi.gaussian_filter(xx + yy, width)
    gap = np.hypot(
        ndi.gaussian_filter(xx - yy, width), ndi.gaussian_filter(2 * gx * gy, width)
    )
    del xx, yy, gy, gx
    np.divide(gap, total, out=gap, where=total > 0)
    np.minimum(gap, 1.0, out=gap)
    result = np.sqrt(sato * gap * contrast)
    # Average the combined evidence on the same footprint as the gradient
    # estimate. This reduces gaps made by isolated fluctuations.
    result = _mean(result, fine, region, support)
    result[~region] = 0
    peak = result.max()
    if peak > 0:
        result /= peak
    return result


def hysteresis(enhanced, region, settings, cut_log=None):
    """Propagate upper-class seeds over contiguous above-Otsu support."""
    vals = enhanced[region]
    if not vals.size or np.ptp(vals) == 0:
        return np.zeros_like(region)
    low = threshold_otsu(vals)
    upper = vals[vals > low]
    high = threshold_otsu(upper) if upper.size else low
    # Re-estimate the support boundary without the bright seeds. For
    # discrete data the lower class may contain only background.
    remainder = vals[vals < high]
    if remainder.size and np.ptp(remainder) > 0:
        low = threshold_otsu(remainder)
    low, high = np.clip(
        np.asarray([low, high]) * settings.threshold_correction,
        settings.threshold_lower,
        settings.threshold_upper,
    )
    if cut_log is not None:
        cut_log.append((float(low), float(high)))
    valid = region & (enhanced > 0)
    return ndi.binary_propagation(
        valid & (enhanced >= high),
        mask=valid & (enhanced >= low),
        structure=np.ones((3, 3), bool),
    )


def fluctuation(a, region):
    """Estimate single-pixel variability from differences inside the ROI."""
    ss, count = 0.0, 0
    for axis in (0, 1):
        z = np.moveaxis(a, axis, 0)
        m = np.moveaxis(region, axis, 0)
        d = np.diff(z, axis=0)[m[1:] & m[:-1]]
        if len(d):
            ss += len(d) * d.var(dtype=np.float64)
            count += len(d)
    return np.sqrt(ss / (2 * count)) if count else 0.0


def contrast_support(path, image, region, noise, settings):
    """Test contrast against both flanks along the curved centerline.

    The median rejects isolated peaks, and the brighter flank tests
    against edges. Missing pixels never supply a dark background.
    """
    if len(path) < 2:
        return False, 0.0
    rad = _scale(settings) / 2
    span = max(
        settings.tangent_points,
        int(np.ceil(settings.minimum_length / (2 * settings.pixel_size))),
    )
    span = min(span, len(path) - 1)
    i = np.arange(len(path))
    t = (
        path[np.minimum(i + span, len(path) - 1)].astype(float)
        - path[np.maximum(i - span, 0)]
    )
    length = np.hypot(t[:, 0], t[:, 1])
    normal = t[:, ::-1] * np.array([1.0, -1.0]) / np.maximum(length, 1.0)[:, None]
    # Sample three transverse bands, centered one and a half expected
    # widths apart. A broad shoulder should not become the background.
    if rad > np.hypot(*image.shape):
        return False, 0.0
    radius = int(rad)
    offsets = np.arange(-radius, radius + 1)
    # Bound workspace on very long paths. Never replace excluded samples by
    # zeros in a band mean.
    samples = (np.array([0.0, -3 * rad, 3 * rad])[:, None] + offsets).ravel()
    step = max(1, 262144 // samples.size)
    profiles = []
    for start in range(0, len(path), step):
        part = slice(start, start + step)
        profiles.append(
            _sample(path[part], normal[part], samples, image, region, length[part])
        )
    profile = np.concatenate(profiles)
    if not len(profile):
        return False, 0.0
    center, left, right = profile.T
    variance = np.var(center - (left + right) / 2)
    passed = np.median(center - np.maximum(left, right)) > np.sqrt(noise**2 + variance)
    return bool(passed), len(profile) / len(path)


def _sample(path, normal, samples, image, region, length):
    pts = path[:, None, :] + normal[:, None, :] * samples[None, :, None]
    coords = np.moveaxis(pts, -1, 0)
    weight = ndi.map_coordinates(
        region, coords, output=np.float32, order=1, mode="constant"
    )
    vals = ndi.map_coordinates(image, coords, order=1, mode="constant")
    valid = (weight >= 1).reshape(len(path), 3, -1)
    count = valid.sum(2)
    profile = np.where(valid, vals.reshape(valid.shape), 0.0).sum(2) / np.maximum(
        count, 1
    )
    both = (count > 0).all(1) & (length > 0)
    return profile[both]
