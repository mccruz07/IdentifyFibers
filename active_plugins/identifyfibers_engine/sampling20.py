"""Verify native intensity and sampling metadata before CellProfiler conversions."""
import numpy as np


def _relative_spacing(image):
    """CellProfiler normalizes Z, Y, X spacing to the Y pixel size."""
    message = ("Expected finite positive relative spacing in Z, Y, X order "
               "with Y = 1. Check NamesAndTypes and the image provider.")
    try:
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            relative = np.asarray(image.spacing, dtype=float)
    except (TypeError, IndexError, ValueError) as exc:
        raise ValueError(message) from exc
    if (relative.shape != (3,) or not np.isfinite(relative).all()
            or np.any(relative <= 0) or relative[1] != 1):
        raise ValueError(message)
    return relative


def _xy_ratio(image):
    # Some 2D providers also return their stack's Z spacing. Only the
    # lateral ratio matters for a pair of planar images.
    msg = "Expected finite positive Y and X spacing for both images."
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


def grayscale(workspace, name, role="input"):
    # A flag asking for grayscale can silently turn a binary mask or a
    # replicated RGB channel into floating-point signal in CellProfiler.
    image = workspace.image_set.get_image(name)
    if (image.pixel_data.ndim != image.dimensions or image.dimensions not in (2, 3)
            or image.pixel_data.dtype.kind not in "fiu"):
        raise ValueError("Choose a single grayscale intensity channel for the " + role +
                         " image. For an existing mask use the binary input in IdentifyFibers.")
    return image


def add_calibration(module):
    """Offer an explicit physical override shared by the preview and tracer."""
    from cellprofiler_core.setting import Binary
    from cellprofiler_core.setting.text import Float
    module.y_um = Float(
        "Y pixel size (µm)", 0.0, minval=0.0,
        doc="Enter the distance between adjacent rows in micrometers. Zero means missing calibration. "
            "For square pixels enter 1, 1 and Z/Y in NamesAndTypes. For unequal X and Y, "
            "choose direct spacing and enter all three acquired distances here.",
    )
    module.manual_spacing = Binary(
        "Enter X and Z spacing directly?", False,
        doc="For rectangular pixels, choose Yes and enter the acquired X, Y and Z intervals in µm. CellProfiler 4.2.8 can interchange the lateral intervals when reading NamesAndTypes. This setting affects this module only. With square pixels you can use No, set X and Y to 1 and Z to Z/Y in NamesAndTypes.",
    )
    module.x_um = Float(
        "X pixel size (µm)", 0., minval=0.,
        doc="Enter the distance between adjacent columns in the acquired image. This applies to the target, reference and masks. Confirm they use the same sampling before analysis.",
    )
    module.z_um = Float(
        "Z step (µm)", 0., minval=0.,
        doc="Enter the acquired distance between neighboring optical planes. A larger value increases the length of a path that crosses planes. Use the sampling interval even when the optical section is thicker.",
    )


def calibration_settings(module):
    return [module.manual_spacing, module.x_um, module.z_um]


def calibration_controls(module):
    fields = [module.y_um, module.manual_spacing]
    if module.manual_spacing.value:
        fields += [module.x_um, module.z_um]
    return fields


def validate_direct(module):
    from cellprofiler_core.setting import ValidationError
    if module.manual_spacing.value:
        for field in (module.x_um, module.z_um):
            field.test_valid(None)
            if not np.isfinite(field.value) or field.value <= 0:
                raise ValidationError("Enter the acquired spacing for " + field.text + ".", field)


def physical_spacing(module, relative):
    """Leave grid metadata untouched, including that used to match parents."""
    if module.manual_spacing.value:
        pitch = np.asarray([module.z_um.value, module.y_um.value, module.x_um.value], float)
    else:
        with np.errstate(over="ignore", invalid="ignore"):
            pitch = relative * module.y_um.value
    if np.any(pitch <= 0) or not np.isfinite(pitch).all():
        raise ValueError("Specify three positive finite physical intervals in µm.")
    return pitch
