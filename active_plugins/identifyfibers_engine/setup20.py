"""CellProfiler controls and reporting for the pre-analysis of fiber widths."""
from dataclasses import dataclass, field
import math

import numpy as np
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT
from cellprofiler_core.setting import Binary, ValidationError
from cellprofiler_core.setting.choice import Choice
from cellprofiler_core.setting.do_something import DoSomething
from cellprofiler_core.setting.subscriber import ImageSubscriber

from .preanalysis import proposed_settings, survey_widths, unsuitable_fallback, WidthSurvey
from .probability11 import PROBABILITY
from .sampling20 import _relative_spacing, _xy_ratio, grayscale

PER_IMAGE = "Estimate per image"
REFERENCE = "Estimate from reference"
FIXED = "Fixed widths"
MIGRATION = (FIXED, "None", "No", "No", "0.0", "0.0")
_SOURCES = {FIXED: 0, PER_IMAGE: 1, REFERENCE: 2}


def create(m):
    m.width_mode = Choice(
        "Parameter setup", [PER_IMAGE, REFERENCE, FIXED],
        doc="Sample the current image, use one reference, or enter fixed widths. A bundle can bias the estimate. At least three profiles are required. In 2D, single peaks must outnumber double peaks. Insufficient support triggers standard per-image widths when applicable or stops a reference run. Minimum length stays under your control.",
    )
    m.width_reference = ImageSubscriber(
        "Reference image for widths", "None",
        doc="Provide a separate grayscale reference with the same sampling and dimensionality. Use NamesAndTypes to supply the same reference in every cycle. Its own mask applies. Target masks and parent objects do not restrict the reference. Only widths transfer. Automatic thresholds are computed on the target.",
    )
    m.record_setup = Binary(
        "Export setup measurements for fixed widths?", True,
        doc="Write the width range, filter scales, length cutoff and median detector thresholds under FiberSetup in the Image table. Estimated runs always export setup measurements. External masks and probability maps bypass pre-analysis.",
    )
    m.apply_widths = DoSomething(
        "Use last Test Mode estimate", "Fix last estimate", m._apply_width_estimate,
        doc="Copy the widths and scale count from the displayed image set into this module, then save the pipeline. Re-run a representative field and check crossings and faint ends. Automatic intensity thresholds still adapt to each region.",
    )
    m._width_preview = None
    m._last_test_setup = None


def settings(m):
    return [m.width_mode, m.width_reference, m.record_setup]


def eligible(m):
    if not hasattr(m, "width_mode"):
        return False
    if m.workflow.value == m.VOLUME:
        return m.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY)
    return m.threshold_method.value not in ("CellProfiler binary image", PROBABILITY)


def estimating(m):
    return eligible(m) and m.width_mode.value != FIXED


def using_reference(m):
    return eligible(m) and m.width_mode.value == REFERENCE


def _signature(m):
    return tuple(s.value_text for s in m.settings())


def visible(m, fields):
    if not eligible(m):
        return fields
    anchor = m.vol_seg if m.workflow.value == m.VOLUME else m.min_width
    controls = [m.width_mode]
    if using_reference(m):
        controls.append(m.width_reference)
    hidden = set()
    if estimating(m):
        hidden = {s.key() for s in (m.vol_min, m.vol_max, m.min_width, m.max_width, m.num_scales)}
        if not m.show_advanced.value and m.threshold_correction.value_text in ("1.0", "1"):
            hidden.add(m.threshold_correction.key())
        if m._width_preview is not None and m._width_preview[0] == _signature(m):
            controls.append(m.apply_widths)
    elif m.show_advanced.value:
        fields = fields + [m.record_setup]
    out = []
    for s in fields:
        if s is anchor:
            out.extend(controls)
        if s.key() not in hidden:
            out.append(s)
    return out


def _bad_reference(m):
    return m.width_reference.value in (None, "", "None", m.input_image.value)


def validate(m):
    if using_reference(m) and _bad_reference(m):
        raise ValidationError("Select a separate grayscale reference or use Estimate per image.",
                              m.width_reference)


def _unit(vol):
    return "um" if vol else "px"


def _features(vol):
    unit = "_" + _unit(vol)
    base = ("Source", "Applied", "Fallback", "Profiles")
    if not vol:
        base += ("DoublePeaks",)
    return base + ("Q25FWHM" + unit,
            "MedianFWHM" + unit, "Q75FWHM" + unit, "MinWidth" + unit,
            "MaxWidth" + unit, "Scales", "MinimumLength" + unit,
            "ThresholdRegions", "MedianLowCut", "MedianHighCut")


def _report(m):
    return eligible(m) and (estimating(m) or m.record_setup.value)


def schema(m, vol, suffix):
    if not _report(m):
        return []
    return [("Image", "FiberSetup", key + suffix, COLTYPE_FLOAT) for key in _features(vol)]


@dataclass
class RunSetup:
    cfg: object
    source: int
    survey: WidthSurvey
    cuts: list = field(default_factory=list)


def prepare(m, workspace, source, mask, parents, spacing, cfg):
    """Do not modify stored settings or read a previous image set's estimate."""
    if not _report(m):
        return None
    code = _SOURCES[m.width_mode.value]
    if not code:
        return RunSetup(cfg, code, WidthSurvey(0, math.nan, math.nan, math.nan, "Fixed widths"))
    if code == 2:
        if _bad_reference(m):
            raise ValueError("Select a separate grayscale image for reference widths.")
        ref = grayscale(workspace, m.width_reference.value, "reference")
        if ref.dimensions != source.dimensions or ref.pixel_data.ndim != source.dimensions:
            raise ValueError("The reference and target must have the same dimensionality.")
        if spacing is not None:
            if not np.allclose(_relative_spacing(ref), _relative_spacing(source), atol=0.):
                raise ValueError("The reference must use the same relative Z, Y, X spacing.")
        elif not np.isclose(_xy_ratio(ref), _xy_ratio(source), atol=0.):
            raise ValueError("Use matching relative Y and X spacing for the reference and target.")
        source, mask, parents = ref, ref.mask if ref.has_mask else None, None
    measured = survey_widths(source.pixel_data, mask, parents, spacing)
    if code == 2 and not measured.supported:
        raise ValueError("Unusable width reference: " + measured.reason.rstrip(".") +
                         ". Choose a field with isolated fibers or use Fixed widths.")
    if unsuitable_fallback(measured, spacing, source.pixel_data.shape):
        raise ValueError("Not enough lateral profiles. The standard 0.5–2 µm fallback does not "
                         "fit this sampling or field. Check Y pixel size and choose Fixed widths "
                         "in µm or provide a suitable reference.")
    return RunSetup(proposed_settings(measured, cfg, spacing), code, measured)


def apply_widths(m):
    """Only an explicit button press may edit settings. Keep the exact floats."""
    item = m._width_preview
    if item is None or item[0] != _signature(m) or not estimating(m):
        m._width_preview = None
        return
    _, low, high, scales = item
    lo, hi = ((m.vol_min, m.vol_max) if m.workflow.value == m.VOLUME
              else (m.min_width, m.max_width))
    # CP 4.2.8 rounds Python floats to six decimals when setting a field.
    # A round-trip string preserves the actual calculation in a .cppipe.
    lo.value, hi.value = repr(float(low)), repr(float(high))
    if m.workflow.value != m.VOLUME and scales:
        m.num_scales.value = int(scales)
    m.record_setup.value = True
    m.width_mode.value = FIXED
    m._width_preview = None


def parameters(cfg, vol):
    if vol:
        scales = len(np.unique(np.geomspace(cfg.width_min / 2, cfg.width_max / 2, 3)))
        return cfg.width_min, cfg.width_max, scales
    scales = 0 if cfg.threshold_method == "oriented tracks" else cfg.num_scales
    return cfg.min_width, cfg.max_width, scales


def begin_step(m, workspace):
    """Clear only this instance's preceding debug step on the current image.

    Test Mode can reuse a Measurements store when a grayscale step is
    replaced by an external mask. The old setup must not look current,
    even when the new step fails. Never delete a feature or another cycle.
    """
    previous = m._last_test_setup
    m._last_test_setup = None
    if previous is None or getattr(workspace.pipeline, "test_mode", False) is not True:
        return
    store = workspace.measurements
    token, cycle, num, names = previous
    if (token != id(store) or cycle != store.image_set_number or num != m.module_num):
        return
    for name in names:
        if store.has_current_measurements("Image", name):
            store.remove_measurement("Image", name, image_number=cycle)


def record(m, workspace, run, suffix):
    if run is None:
        return
    vol = m.workflow.value == m.VOLUME
    cfg, s = run.cfg, run.survey
    low, high, scales = parameters(cfg, vol)
    length = cfg.min_length if vol else cfg.minimum_length
    cut1, cut2 = np.median(run.cuts, axis=0) if run.cuts else (math.nan, math.nan)
    fallback = bool(run.source and not s.supported)
    values = (run.source, s.supported, fallback, s.count)
    if not vol:
        values += (s.paired,)
    values += (s.lower, s.median, s.upper,
              low, high, scales, length, len(run.cuts), cut1, cut2)
    names = tuple("FiberSetup_" + key + suffix for key in _features(vol))
    store = workspace.measurements
    for name, value in zip(names, values):
        store.add_image_measurement(name, float(value))
    if getattr(workspace.pipeline, "test_mode", False) is True and hasattr(store, "image_set_number"):
        m._last_test_setup = (id(store), store.image_set_number, m.module_num, names)

    unit = "µm" if vol else "px"
    span = f"{low:.4g}–{high:.4g}"
    if m.show_window:
        mode = ("Fixed", "Per image", "Reference")[run.source]
        title = "Fallback" if fallback else mode
        median = f"{s.median:.3g} {unit}" if s.count else "n/a"
        cuts = f"{cut1:.3g} / {cut2:.3g}" if run.cuts else "n/a"
        d = workspace.display_data
        if vol:
            rows = [[title + " widths", span, unit]]
            if run.source:
                rows.append(["Survey profiles", str(s.count), "profiles"])
                if s.supported:
                    rows.append(["Median apparent FWHM", f"{s.median:.3g}", unit])
                else:
                    rows.append(["Fallback reason", s.reason, ""])
            rows.append(["Median low / high", cuts, "response"])
            d.volume_rows[1:1] = rows
        elif run.source:
            d.setting_rows = [
                ["Width source", mode],
                ["Fallback" if fallback else "Median FWHM",
                 s.reason if fallback else f"{median} ({s.count} profiles)"],
                [title + " widths", f"{span} {unit}"],
                ["Detector", m.threshold_method.value],
                ["Median low / high", cuts],
                ["Minimum length", f"{length:g} {unit}"],
                ["Maximum deflection", f"{cfg.crossing_max_angle:g}°"],
            ]
            if d.fft_values is not None:
                d.enhancement_title = f"{title} widths {span} {unit}"
    if s.supported and getattr(workspace.pipeline, "test_mode", False) is True:
        m._width_preview = (_signature(m), float(low), float(high), int(scales))
