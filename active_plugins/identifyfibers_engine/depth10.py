"""Conservative detection-only compensation for a common axial intensity trend.

Fit log contrast versus physical depth once per parent. The photons recorded
in a plane cannot be inferred from its brightness alone. A real biological
change in fluorophore abundance can mimic attenuation, so this is opt-in.
The output is used for detection, never as an intensity measurement.
"""
import numpy as np
from scipy.special import ndtri


def _plane(a, valid, envelope):
    """Estimate an above-background peak supported by adjacent XY samples.

    Discard single bright pixels. Require positive spatial covariance above
    the same independent-noise envelope used for ridge detection, here in
    XY only. Use a robust Gaussian noise estimate to exclude dim planes.
    """
    samples = a if valid.all() else a[valid]
    if samples.size < 2 or samples.min() == samples.max():
        return None
    a = np.asarray(a, dtype=float)
    mean = samples.mean(dtype=float)
    variance = samples.var(dtype=float)
    cov = variance * envelope
    centered = np.zeros(a.shape, dtype=float)
    np.subtract(a, mean, out=centered, where=valid)
    peak = -np.inf
    for v, m in ((centered, valid), (centered.T, valid.T)):
        pairs = m[1:] & m[:-1]
        n = np.count_nonzero(pairs)
        if not n:
            continue
        if np.einsum("ij,ij->", v[1:], v[:-1]) <= cov * np.sqrt(n):
            continue
        peak = max(peak, np.minimum(v[1:], v[:-1]).max(where=pairs, initial=-np.inf))
    if not np.isfinite(peak):
        return None
    base = float(np.median(samples))
    mad = np.median(np.abs(np.subtract(samples, base, dtype=float)))
    noise = mad / ndtri(.75)
    height = peak + (mean - base)
    if height <= noise * envelope:
        return None
    # Preserve the median and its central absolute-deviation scale. A
    # multiplicative gain on the entire plane can suppress the noise in
    # bright planes enough to admit false ridges at the dim end.
    return height, base, mad


def _trend(x, y):
    """Robust signed slope of a monotone axial trend, or zero on abstention."""
    n = len(x)
    if n < 3:
        return 0.
    # Spearman's correlation with average ranks for ties. Ranking stops
    # one exceptionally faint optical tail from determining the trend.
    _, inverse, counts = np.unique(y, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(counts) - (counts + 1) / 2)[inverse] - (n - 1) / 2
    order = np.arange(n) - (n - 1) / 2
    xy, xx, yy = order @ ranks, order @ order, ranks @ ranks
    if (n - 1) * xy**2 <= 2 * np.log(n) * xx * yy:
        return 0.
    # Median slopes to the central point, separately on both sides.
    # Reject plateaus or opposing signs rather than fitting a single step.
    z = x - np.median(x)
    contrast = y - np.median(y)
    slopes = [np.median(contrast[use] / z[use]) for use in (z < 0, z > 0)]
    if np.any(np.asarray(slopes) * xy <= 0) or len(counts) < 3:
        return 0.
    return np.median(contrast[z != 0] / z[z != 0])


def _profile(raw, roi, spacing, settings):
    """Return the factors for a monotone axial fit, or abstain.

    Pool by the broadest requested fibre diameter along Z. Adjacent planes
    within that distance need not be independent observations. Require the
    correlation of the fitted depth trend to exceed a field-size envelope
    for random ordering of the log amplitudes. For n observations under
    random permutation, the variance of a correlation is 1 / (n - 1).
    """
    step = float(spacing[0])
    width = max(step, float(settings.width_max))
    count = np.count_nonzero(roi)
    if not count:
        return None
    envelope = np.sqrt(2 * np.log(count))
    observations = []
    for k, (a, valid) in enumerate(zip(raw, roi)):
        if valid.any():
            sample = _plane(a, valid, envelope)
            if sample is not None:
                observations.append((k, *sample))
    if len(observations) < 3:
        return None
    levels, amplitudes, bases, mads = np.asarray(observations).T
    # Centre an odd number of bins on the supported interval. Ties go
    # outwards, so reversing Z reverses the same physical intervals.
    span = levels[-1] - levels[0] + 1
    bins = int(np.floor(span * step / width))
    if bins % 2 == 0:
        bins -= 1
    if bins < 3:
        return None
    centered = 2 * levels - levels[-1] - levels[0]
    groups = np.sign(centered) * np.floor((abs(centered)*bins + span) / (2*span))
    x, y = [], []
    breaks = np.flatnonzero(np.diff(groups)) + 1
    for zs, heights in zip(np.split(levels, breaks), np.split(amplitudes, breaks)):
        x.append(np.median(zs) * step)
        y.append(np.median(np.log(heights)))
    slope = _trend(x, y)
    if not slope:
        return None
    # The background itself can drift through a stack. A single intensity
    # threshold then promotes a bright plane edge to a second object. Fit
    # the baseline independently, at the same physical scale. Only remove
    # variation larger than the noise envelope even in the noisiest depth bin.
    baseline = [np.median(v) for v in np.split(bases, breaks)]
    spread = [np.median(v) / ndtri(.75) for v in np.split(mads, breaks)]
    # Compare fitted peak variation with noise in log space. Taking the
    # difference of exponentials can overflow on high dynamic range input.
    fitted = np.median(y) + slope * (np.asarray(x) - np.median(x))
    span = np.ptp(fitted)
    if not np.isfinite(span) or span == 0:
        return None
    log_change = fitted.max() + np.log(-np.expm1(-span))
    noise = np.median(spread) * envelope
    if noise > 0 and log_change <= np.log(noise):
        return None
    linear = _trend(x, baseline)
    shift = linear * np.clip(np.arange(len(raw))*step, levels[0]*step, levels[-1]*step)
    shift -= shift.min()
    if shift.max() <= np.max(spread) * envelope:
        shift.fill(0.)
    knee = np.median(bases + mads - shift[levels.astype(int)])
    depth = np.clip(np.arange(len(raw))*step, x[0], x[-1])
    # Attenuate only brighter signals. Never boost read noise or extrapolate
    # the trend beyond the physically supported interval. Use a single
    # knee for the entire parent to avoid discontinuities across planes.
    log_height = slope * depth
    return np.exp(log_height.min() - log_height), knee, slope, shift


def prepare(raw, roi, spacing, settings, diagnostics=None):
    """Return detection intensities. On abstention the original array is returned.

    The signed slope is the fitted change in log peak contrast per micrometre
    along increasing Z. A negative value indicates fading with depth. Zero is
    reserved for no compensation. Data outside the ROI must remain masked.
    """
    model = _profile(raw, roi, spacing, settings)
    if diagnostics is not None:
        diagnostics["slope"] = 0. if model is None else float(model[2])
        diagnostics["background_range"] = 0. if model is None else float(model[3].max())
    if model is None:
        return raw
    factors, knee, _, drift = model
    out = np.zeros(raw.shape, dtype=np.result_type(raw.dtype, np.float32))
    for plane, valid, dest, gain, offset in zip(raw, roi, out, factors, drift):
        values = np.asarray(plane[valid], dtype=float) - offset
        dest[valid] = values - (1 - gain) * np.maximum(values - knee, 0)
    return out
