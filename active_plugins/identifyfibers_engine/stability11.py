"""Local sensitivity of 2D objects to the automatic threshold correction."""

from dataclasses import replace

import numpy as np

from . import core


_STRIP_PIXELS = 256_000


def _overlaps(first, second, base):
    """Count observed label pairs, including background for the area margins."""
    # Both outputs have consecutive int32 IDs. Pack them in int64 and sort
    # only one strip at a time. A dense object-by-object matrix can be huge.
    counts = {}
    step = max(1, _STRIP_PIXELS // max(1, first.shape[1]))
    for start in range(0, len(first), step):
        rows = slice(start, start + step)
        packed = np.multiply(first[rows], base, dtype=np.int64)
        packed += second[rows]
        keys, sizes = np.unique(packed, return_counts=True)
        for key, size in zip(keys.tolist(), sizes.tolist()):
            counts[key] = counts.get(key, 0) + size
    return counts


def _consider(best, i, j, overlap, total):
    """Compare Dice fractions exactly. A tied maximum has no unique partner."""
    old_overlap, old_total, _ = best[i]
    difference = overlap * old_total - old_overlap * total
    if difference > 0:
        best[i] = (overlap, total, j)
    elif difference == 0:
        best[i] = (overlap, total, 0)


def _compare(primary, repeat):
    """Match only mutually unique Dice maxima on exclusive object regions."""
    n, m = len(primary.fibers), len(repeat.fibers)
    scores = np.zeros(n, dtype=float)
    lengths = np.full(n, np.nan)
    if not n or not m:
        return scores, lengths

    counts = _overlaps(primary.label_image, repeat.label_image, m + 1)
    area = [0] * (n + 1)
    other_area = [0] * (m + 1)
    for key, size in counts.items():
        i, j = divmod(key, m + 1)
        area[i] += size
        other_area[j] += size

    forward = [(0, 1, 0)] * (n + 1)
    reverse = [(0, 1, 0)] * (m + 1)
    for key, size in counts.items():
        i, j = divmod(key, m + 1)
        if i and j:
            total = area[i] + other_area[j]
            _consider(forward, i, j, size, total)
            _consider(reverse, j, i, size, total)
    for i, (size, total, j) in enumerate(forward):
        if j and reverse[j][2] == i:
            scores[i - 1] = 2 * size / total
            lengths[i - 1] = repeat.fibers[j - 1].centerline_length
    return scores, lengths


def audit(result, signal, parents, domain, settings, percent):
    """Return minimum Dice and centerline length range in pixels per original ID.

    Supply the unperturbed result and its exact inputs. Keep the same parents,
    mask, threshold bounds and tracing options for both repeats. A missing or
    ambiguous match on either side gives a score of zero and an undefined
    range. This measures sensitivity to one setting, not tracing accuracy.
    """
    if not 0 < percent < 100:
        raise ValueError("Threshold change must be above 0 and below 100 percent.")
    if settings.threshold_method in ("manual", "percentile"):
        raise ValueError("The stability audit requires an automatic threshold.")
    labels = result.label_image
    if np.ndim(signal) != 2 or np.shape(labels) != np.shape(signal):
        raise ValueError("The primary labels must match the 2D signal.")
    if labels.dtype.kind not in "iu" or (labels.size and (
            labels.min() < 0 or labels.max() > len(result.fibers))):
        raise ValueError("Primary labels must be integer fiber IDs or zero.")

    low = np.asarray([f.centerline_length for f in result.fibers], dtype=float)
    high = low.copy()
    scores = np.ones_like(low)
    change = float(percent) / 100
    for factor in (1 - change, 1 + change):
        trial = replace(settings, threshold_correction=settings.threshold_correction * factor)
        # Release each repeat before tracing the next. Only matched values
        # survive between runs. NaNs propagate through the range calculation.
        dice, lengths = _compare(result, core.analyze_fibers(signal, parents, domain, trial))
        np.minimum(scores, dice, out=scores)
        np.minimum(low, lengths, out=low)
        np.maximum(high, lengths, out=high)
    return scores, (high - low) / settings.pixel_size
