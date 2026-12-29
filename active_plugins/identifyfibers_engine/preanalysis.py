"""Estimate a detector's working range on the unmodified grayscale signal.

Neither the sampled full widths at half maximum (FWHM) nor the suggested
filter widths are a measurement of the physical diameter of a fibril.
The detector parameters are separate from the biological length cutoff.
"""
from dataclasses import dataclass, replace
import math

import numpy as np

from .core import FiberSettings
from .volume import Settings3D


@dataclass(frozen=True)
class WidthSurvey:
    """Small summary only. No images or CellProfiler state are retained."""
    count: int
    lower: float
    median: float
    upper: float
    reason: str = ""
    paired: int = 0

    @property
    def supported(self):
        return not self.reason and self.count >= 3


def _none(reason):
    return WidthSurvey(0, math.nan, math.nan, math.nan, reason)


def _domain(image, mask, parents):
    """Exclude the interface on both sides of touching parents in the survey.

    One common estimate is made across the field. Only the survey excludes
    these samples. The actual detector still sees every valid parent pixel.
    """
    valid = np.isfinite(image)
    if mask is not None:
        if np.shape(mask) != image.shape:
            raise ValueError("The analysis mask must match the input grid.")
        valid &= np.asarray(mask, bool)
    if parents is None:
        return valid
    parents = np.asarray(parents)
    if (parents.shape != image.shape or parents.dtype.kind not in "ibu"
            or np.any(parents < 0)):
        raise ValueError("Supply nonnegative integer parent labels on the input grid.")
    valid &= parents > 0
    for axis in range(image.ndim):
        lab = np.moveaxis(parents, axis, 0)
        v = np.moveaxis(valid, axis, 0)
        # Direct label comparisons also work with sparse, non-consecutive IDs.
        for start in range(0, len(v)-1, 16):
            stop = min(start+16, len(v)-1)
            left = lab[start:stop]
            right = lab[start+1:stop+1]
            other = (left != right) & (left > 0) & (right > 0)
            v[start:stop][other] = False
            v[start+1:stop+1][other] = False
    return valid


def _spacing(spacing):
    pitch = np.asarray(spacing, float)
    if pitch.shape != (3,) or not np.isfinite(pitch).all() or pitch.min() <= 0:
        raise ValueError("Supply positive, finite Z, Y and X intervals in micrometers.")
    return pitch


def survey_widths(image, mask=None, parents=None, spacing=None, *, samples=None):
    """Return the median and central half of valid transverse profiles.

    Pixels for 2D, lateral micrometers for Z,Y,X. No projection, rescaling
    of the acquired grid, borrowing from previous cycles or learned model.
    An optional empty dict receives the supporting positions and widths
    for display. It is local to this call and never saved in a pipeline.
    """
    image = np.asarray(image)
    if image.dtype.kind not in "fiu" or image.ndim not in (2, 3):
        raise ValueError("Supply a grayscale plane or calibrated stack for pre-analysis.")
    if image.ndim == 3:
        pitch = _spacing(spacing)
        if image.shape[0] < 2:
            raise ValueError("Volume mode requires at least two Z planes.")
    elif spacing is not None:
        raise ValueError("2D widths are measured in pixels. Do not pass voxel spacing.")
    if samples is not None:
        samples.update(widths=np.empty(0), points=np.empty((0, image.ndim), int))
    valid = _domain(image, mask, parents)
    if not valid.any():
        return _none("Empty analysis region")
    if image.ndim == 2:
        from .auto_planar import measure_planar
        result = measure_planar(image, valid)
    else:
        from .auto_volume import measure_volume
        result = measure_volume(image, valid, pitch)
    widths = np.asarray(result["widths"], dtype=float)
    if widths.ndim != 1 or not np.isfinite(widths).all() or np.any(widths <= 0):
        raise ValueError("Invalid transverse profile measurements.")
    if samples is not None:
        samples.update(widths=widths, points=np.asarray(result["points"], int))
    paired = int(result.get("paired", 0))
    if not widths.size:
        return replace(_none(result.get("reason") or "No supported transverse profile"),
                       paired=paired)
    lo, median, hi = np.percentile(widths, [25, 50, 75])
    # A median of three can tolerate a single aberrant profile. The count
    # measures spatial support, not the number of independent fibers.
    # A majority of single-peak samples is required for a representative
    # median. With close parallel ridges the only clear sample may be a
    # short gap next to the second ridge. Do not tune to that gap.
    if paired >= len(widths):
        reason = "Double peaks dominate"
    elif len(widths) < 3:
        reason = "Fewer than three profiles"
    else:
        reason = ""
    return WidthSurvey(len(widths), float(lo), float(median), float(hi),
                       reason, paired)


def _planar_range(survey, mode):
    center = max(1., survey.median)
    if mode in ("oriented tracks", "coherence hysteresis"):
        # These detectors use the geometric mean as their nominal width.
        # Keep the median at the center and bracket the central half.
        low = max(1., min(survey.lower, center * center / survey.upper))
        high = center * center / low
    else:
        # Scale-normalized second derivatives peak at sigma = sqrt(2) s
        # on an isolated Gaussian ridge of standard deviation s. On zero
        # background square-root contrast widens that profile by sqrt(2).
        # Retain a fine scale to test troughs between adjacent profiles.
        root = mode.startswith("ridge")
        broad = math.sqrt((2. if root else 1.) / math.log(2.))
        low = 1. if root else max(1., math.floor(survey.lower / 2.))
        high = max(low, math.ceil(survey.upper * broad))
    # Avoid redundant sub-pixel steps within the native scale budget.
    scales = min(FiberSettings.num_scales, 1 + math.ceil(high-low))
    return float(low), float(high), scales


def _volume_range(survey, pitch):
    # Bracket a typical measured transverse profile with one finer and one
    # coarser scale. A lateral sample sets the floor, never the Z interval.
    step = float(max(pitch[1:]))
    # When the central half overlaps the established detector range,
    # expand only where required. A broad shoulder at one end is not
    # evidence that we should discard the opposite, finer scale.
    if (survey.lower <= Settings3D.width_max and
            survey.upper >= Settings3D.width_min):
        low = max(step, min(Settings3D.width_min, survey.lower))
        high = max(low, Settings3D.width_max, survey.upper)
        return low, high
    center = max(step, survey.median)
    low = max(step, min(survey.lower, center * .5))
    high = max(survey.upper, 2. * center)
    return low, high


def proposed_settings(survey, settings, spacing=None):
    """Return a fresh configuration. Insufficient signal uses native defaults.

    The input settings retain the user's selection of intensity processing,
    minimum traced length, identity checks and all measurement options.
    """
    if isinstance(settings, FiberSettings):
        if spacing is not None:
            raise ValueError("Use 2D settings without voxel spacing.")
        if not survey.supported:
            low, high, scales = (FiberSettings.min_width, FiberSettings.max_width,
                                 FiberSettings.num_scales)
        else:
            low, high, scales = _planar_range(survey, settings.threshold_method)
        return replace(settings, min_width=low, max_width=high, num_scales=scales)
    if not isinstance(settings, Settings3D):
        raise TypeError("Expected FiberSettings or Settings3D.")
    pitch = _spacing(spacing)
    if survey.supported:
        low, high = _volume_range(survey, pitch)
    else:
        low, high = Settings3D.width_min, Settings3D.width_max
    # The CellProfiler fields accept a positive width of at least 0.001 µm.
    if low < .001:
        raise ValueError("Widths under 0.001 µm require a review of voxel calibration.")
    return replace(settings, width_min=low, width_max=high)


def unsuitable_fallback(survey, spacing, shape):
    """Reject a physical fallback entirely outside the observable XY range.

    A field smaller than the narrowest standard width cannot contain such a
    lateral profile. A pixel larger than the broadest width cannot resolve
    even one sample of that interval. This check never supplies a guessed
    conversion from arbitrary grid units to micrometers.
    """
    if survey.supported or spacing is None:
        return False
    lateral = _spacing(spacing)[1:]
    size = np.asarray(shape)[1:] * lateral
    return bool(size.max() < Settings3D.width_min or
                lateral.min() > Settings3D.width_max)
