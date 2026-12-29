"""Read a user-supplied foreground probability channel on the signal grid.

The caller passes the original signal separately to the measurement engine.
No range fitting, normalisation, resampling or reference masks are used here.
"""
import numpy as np

PROBABILITY = "Fiber probability map"


def probability_mask(values, cutoff, domain=None):
    """Threshold once on the supplied grid. Background zeros stay outside."""
    p = np.asarray(values)
    if p.ndim not in (2, 3) or p.dtype.kind not in "fiu":
        raise ValueError("Expected a single grayscale probability channel, not a binary mask or RGB image.")
    cutoff = float(cutoff)
    if not np.isfinite(cutoff) or not 0.0 < cutoff <= 1.0:
        raise ValueError("The probability cutoff must be greater than zero and at most one.")
    if domain is not None:
        domain = np.asarray(domain, dtype=bool)
        if domain.shape != p.shape:
            raise ValueError("The analysis mask and probability map must have identical shapes.")
    # Validate by plane in a stack. Avoid a second full-size floating-point array.
    output = np.empty(p.shape, dtype=bool)
    for k in (range(p.shape[0]) if p.ndim == 3 else (Ellipsis,)):
        plane = p[k]
        roi = domain[k] if domain is not None else None
        values = plane if roi is None else plane[roi]
        if values.size and not (values.min() >= 0.0 and values.max() <= 1.0):
            raise ValueError("Supply finite foreground probabilities in [0, 1]. Check intensity scaling in NamesAndTypes.")
        # A float32 comparison can round the user's cutoff down to zero
        # or onto a lower adjacent sample. Force the float64 ufunc loop.
        np.greater_equal(plane, cutoff, out=output[k], signature="dd->?")
        if roi is not None:
            output[k] &= roi
    return output


def _xy_ratio(image):
    # Some 2D providers also return their stack's Z spacing. Only the
    # lateral ratio matters for a pair of planar images.
    msg = "Expected finite positive Y and X spacing for signal and probability map."
    try:
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            lateral = np.asarray(image.spacing, dtype=float)[-2:]
            ratio = lateral[0] / lateral[1]
    except (TypeError, IndexError, ValueError) as exc:
        raise ValueError(msg) from exc
    if (lateral.shape != (2,) or not np.isfinite(lateral).all() or
            np.any(lateral <= 0) or not np.isfinite(ratio) or ratio <= 0):
        raise ValueError(msg)
    return ratio


def external_foreground(module, workspace, image, domain, get_spacing=None):
    """Load evidence from CellProfiler, verifying registration metadata and masks."""
    if module.input_image.value == module.probability_image.value:
        raise ValueError("Select a separate probability map and an original intensity image.")
    # Inspect the native channel before CellProfiler can coerce a binary mask
    # to float, or silently select a channel of a replicated RGB image.
    prob = workspace.image_set.get_image(module.probability_image.value)
    if prob.pixel_data.ndim != prob.dimensions or prob.pixel_data.dtype.kind == "b":
        raise ValueError("Select one grayscale probability channel. For a binary mask use the binary input mode.")
    if prob.dimensions != image.dimensions or prob.pixel_data.shape != image.pixel_data.shape:
        raise ValueError("The probability map and the original fiber image must have the same shape and dimensions.")
    if get_spacing is not None and not np.allclose(get_spacing(prob), get_spacing(image), atol=0.):
        raise ValueError("The probability volume and signal must have the same relative spacing in Z, Y and X.")
    if get_spacing is None and not np.isclose(_xy_ratio(prob), _xy_ratio(image), atol=0.):
        raise ValueError("Use matching relative spacing in Y and X.")
    # MaskImage can expose same-grid masking objects as crop metadata.
    # Those domains can differ. Only compare actual spatial crops.
    if image.has_crop_mask and prob.has_crop_mask:
        left, right = image.crop_mask, prob.crop_mask
        shape = image.pixel_data.shape
        if (left.shape != shape or right.shape != shape) and not np.array_equal(left, right):
            raise ValueError("The image and probability map have different crop masks. Align them before analysis.")
    if domain is not None and domain.shape != image.pixel_data.shape:
        raise ValueError("The source mask must match the signal grid without broadcasting.")
    if prob.has_mask:
        if prob.mask.shape != image.pixel_data.shape:
            raise ValueError("The probability mask must match the signal grid.")
        domain = prob.mask if domain is None else domain & prob.mask
    return probability_mask(prob.pixel_data, module.probability_cutoff.value, domain), domain
