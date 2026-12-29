"""Preview the scale survey without computing a segmentation or tracing fibers."""
import numpy as np
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT
from cellprofiler_core.module import Module
from cellprofiler_core.setting import ValidationError
from cellprofiler_core.setting.choice import Choice
from cellprofiler_core.setting.subscriber import ImageSubscriber, LabelSubscriber

from .core import FiberSettings
from .preanalysis import proposed_settings, survey_widths, unsuitable_fallback
from .setup20 import parameters
from .volume import Settings3D
from .sampling20 import _relative_spacing, grayscale
from . import sampling20


class EstimateFiberWidths(Module):
    """Preview apparent fiber widths before committing to a full analysis.

    This optional module uses the same sampling and detector settings as
    IdentifyFibers. Skip it if you already use Estimate per image. It does
    not trace paths or modify another module. There is no training step.

    In Test Mode, check the marked sites on a typical image from each
    group. For a stack we show one acquired plane and summarize the entire
    stack. Multiple sections can come from one fiber. A bundle can look
    like a thick fiber. The profile includes optical blur.

    To keep the range across samples, use Fixed widths in IdentifyFibers
    and enter the minimum and maximum widths. In 2D, set the scale count
    under Show advanced settings unless using Oriented tracks. Use the CSV
    for unrounded values. Leave the minimum biological length to your study design.
    Export the FiberSurvey columns of Image with ExportToSpreadsheet.
    Supported = 0 means insufficient evidence. Choose another field
    before fixing widths. Masked areas do not contribute. In a 3D field
    too small for the standard widths the suggested bounds are blank.

    IdentifyFibers uses Sato enhancement and tracing inspired by FIRE
    (Stein et al., 2008, doi:10.1111/j.1365-2818.2008.02141.x).
    This preview measures transverse profiles directly on the source.
    """

    module_name = "EstimateFiberWidths"
    category = "Measurement"
    variable_revision_number = 1
    VOLUME = "3D volume"
    PARENTS = "Within objects"

    def create_settings(self):
        self.workflow = Choice(
            "Image dimensionality", ["2D image", self.VOLUME],
            doc="Use 2D for one plane and 3D for an acquired Z stack. In NamesAndTypes enable Process as 3D for stacks. Use the acquisition spacings in both modules.",
        )
        self.input_image = ImageSubscriber(
            "Select the input fiber image", "None",
            doc="Choose a grayscale image with bright fibers against a darker background. Use the original channel for the survey. Bright spots and unresolved bundles can bias the result.",
        )
        self.region = Choice(
            "Analyze fibers in", ["Entire image", self.PARENTS],
            doc="Restrict the survey to the same parents you will use in IdentifyFibers. The result is one common range for the field.",
        )
        self.parents = LabelSubscriber(
            "Select the parent objects", "None",
            doc="Use mutually exclusive objects from the same grid. Each accepted transverse profile must fit inside the analysis domain.",
        )
        self.method = Choice(
            "Threshold method in IdentifyFibers",
            ["Ridge hysteresis", "Ridge + contact check", "Ridge + transverse support",
             "Coherence hysteresis", "Oriented tracks", "Otsu", "Li",
             "Directional hysteresis", "Percentile", "Manual"],
            doc="Match the intended detector. Methods use width in different ways. This preview proposes a working range and a scale count. Intensity thresholds are evaluated later during tracing.",
        )

        sampling20.add_calibration(self)

    def volumetric(self):
        return True

    def settings(self):
        return [self.workflow, self.input_image, self.region, self.parents, self.method, self.y_um] + sampling20.calibration_settings(self)

    def visible_settings(self):
        fields = [self.workflow, self.input_image, self.region]
        if self.region.value == self.PARENTS:
            fields.append(self.parents)
        return fields + (sampling20.calibration_controls(self) if self.workflow.value == self.VOLUME else [self.method])

    def validate_module(self, pipeline):
        if self.workflow.value == self.VOLUME:
            sampling20.validate_direct(self)
        if self.workflow.value == self.VOLUME and not (
                np.isfinite(self.y_um.value) and self.y_um.value > 0):
            raise ValidationError("Enter the acquired Y pixel size in micrometers.", self.y_um)

    def _suffix(self, pipeline):
        if pipeline is not None and any(
            m.module_name == self.module_name and m.module_num < self.module_num
            for m in pipeline.modules(exclude_disabled=False)
        ):
            return "_" + str(self.module_num)
        return ""

    def _features(self):
        volume = self.workflow.value == self.VOLUME
        unit = "_um" if volume else "_px"
        return (("Supported", "Profiles") + (("VoxelSizeZ_um", "VoxelSizeY_um", "VoxelSizeX_um") if volume else ("DoublePeaks",)) +
                ("Q25FWHM" + unit, "MedianFWHM" + unit, "Q75FWHM" + unit,
                 "MinWidth" + unit, "MaxWidth" + unit, "Scales"))

    def get_measurement_columns(self, pipeline):
        suffix = self._suffix(pipeline)
        return [("Image", "FiberSurvey_" + name + suffix, COLTYPE_FLOAT)
                for name in self._features()]

    def get_categories(self, pipeline, object_name):
        return ["FiberSurvey"] if object_name == "Image" else []

    def get_measurements(self, pipeline, object_name, category):
        if object_name == "Image" and category == "FiberSurvey":
            return [key + self._suffix(pipeline) for key in self._features()]
        return []

    def run(self, workspace):
        vol = self.workflow.value == self.VOLUME
        source = grayscale(workspace, self.input_image.value)
        image = source.pixel_data
        if image.ndim != source.dimensions or image.ndim != (3 if vol else 2):
            raise ValueError("Match the survey dimensionality to the grayscale input.")
        self.validate_module(workspace.pipeline)
        spacing = sampling20.physical_spacing(self, _relative_spacing(source)) if vol else None
        cfg = Settings3D() if vol else FiberSettings(threshold_method=self.method.value.lower())
        mask, labels = source.mask if source.has_mask else None, None
        if self.region.value == self.PARENTS:
            obj = workspace.object_set.get_objects(self.parents.value)
            if obj.overlapping():
                raise ValueError("Use parent objects with exclusive pixel or voxel ownership.")
            if vol and obj.parent_image is not None and (
                    obj.parent_image.dimensions != 3 or not np.allclose(
                        _relative_spacing(obj.parent_image), _relative_spacing(source), atol=0.)):
                raise ValueError("Parent objects must share the input volume's spacing.")
            labels = obj.segmented
        sites = {} if self.show_window else None
        s = survey_widths(image, mask, labels, spacing, samples=sites)
        low, high, scales = parameters(proposed_settings(s, cfg, spacing), vol)
        if unsuitable_fallback(s, spacing, image.shape):
            low, high, scales = np.nan, np.nan, 0
        values = ((s.supported, s.count) + (tuple(spacing) if vol else (s.paired,)) +
                  (s.lower, s.median, s.upper, low, high, scales))
        suffix = self._suffix(workspace.pipeline)
        for key, value in zip(self._features(), values):
            workspace.measurements.add_image_measurement(
                "FiberSurvey_" + key + suffix, float(value))
        if self.show_window:
            # Send only one acquired plane and a short list of samples to
            # the viewer. The underlying survey includes the entire stack.
            points = sites["points"]
            d = workspace.display_data
            d.title = "Input image"
            if vol:
                z = int(np.argmax(np.bincount(points[:, 0]))) if len(points) else len(image) // 2
                points = points[points[:, 0] == z, 1:]
                d.title = f"Acquired plane {z + 1} of {len(image)}"
                d.image = image[z].copy()
            else:
                d.image = image
            d.points = points
            d.widths = sites["widths"]
            d.volume = vol
            d.reason = s.reason
            d.limits = (low, high, scales)

    def display(self, workspace, figure):
        d = workspace.display_data
        figure.set_subplots((2, 1), dimensions=2)
        ax = figure.subplot_imshow_grayscale(
            0, 0, d.image, title=f"{d.title} · {len(d.points)} profiles shown")
        if len(d.points):
            y, x = np.asarray(d.points).T
            ax.scatter(x, y, s=18, facecolors="none", edgecolors="#28eafa", linewidths=.85)
        draw_survey(figure.subplot(1, 0), d.widths, d.limits, d.reason, d.volume)


def draw_survey(ax, widths, limits, reason, volume):
    """Draw the measured profile distribution separately from detector bounds."""
    widths = np.asarray(widths, float)
    low, high, scales = limits
    unit = "µm" if volume else "px"
    scope = "stack" if volume else "image"
    ax.clear()
    ax.set_axis_off()
    tr = ax.transAxes
    ax.text(.02, .95, "Apparent width at half height", transform=tr,
            fontsize=12, weight="bold", va="top")
    ax.text(.02, .86, f"{len(widths)} profiles across the {scope}", transform=tr, fontsize=10)
    if len(widths):
        q25, median, q75 = np.percentile(widths, [25, 50, 75])
        # An empirical quantile curve uses all samples without arbitrary bins.
        ordered = np.sort(widths)
        lo = float(ordered[0])
        divisor = ordered[-1] - lo
        distinguishable = f"{lo:.3g}" != f"{ordered[-1]:.3g}"
        spread = (ordered - lo) / divisor if distinguishable else np.full(len(ordered), .5)
        # Label the rank axis, so a high dot is recognizable as a broad
        # profile, not an intensity measurement or a frequency.
        xx = .17 + .77 * spread
        yy = .54 + .16 * (np.arange(len(ordered)) + .5) / len(ordered)
        for y, label in ((.54, "0%"), (.62, "50%"), (.70, "100%")):
            ax.text(.14, y, label, transform=tr, ha="right", va="center",
                    fontsize=8, color="#416072")
            ax.plot([.17, .94], [y, y], lw=.6, color="#d1dde2", transform=tr, zorder=0)
        ax.scatter(xx, yy, transform=tr, s=10, alpha=.7, color="#137b81")
        if distinguishable:
            for x, w in ((.17, lo), (.94, ordered[-1])):
                ax.text(x, .49, f"{w:.3g}", ha="center", transform=tr, fontsize=9)
        ax.text(.49, .414, f"Median {median:.4g} {unit}", ha="center",
                transform=tr, fontsize=10, color="#135668", weight="bold")
        ax.text(.02, .78, f"Middle half   {q25:.3g}–{q75:.3g} {unit}",
                transform=tr, fontsize=10)
    else:
        ax.text(.02, .62, "No complete width estimate", transform=tr,
                fontsize=11, color="#873e18")
    if not np.isfinite(low):
        ax.text(.02, .31, "Standard widths do not fit", transform=tr,
                fontsize=10, color="#873e18", weight="bold")
        ax.text(.02, .19, "Check Y pixel size or use Fixed widths.", transform=tr,
                fontsize=10)
        return
    ax.text(.02, .31, "Standard fallback" if reason else "Use in IdentifyFibers",
            transform=tr, fontsize=10, weight="bold", color="#873e18" if reason else "#135668")
    count = ("    1 scale" if scales == 1 else f"    {scales} scales") if scales else "    oriented filter"
    ax.text(.02, .21, f"{low:.4g}–{high:.4g} {unit}" + count,
            transform=tr, fontsize=12, weight="bold")
    if reason:
        ax.text(.02, .10, reason, transform=tr, fontsize=9, color="#873e18", wrap=True)
    else:
        ax.text(.02, .10, "Check the cyan rings on isolated fibers.",
                transform=tr, fontsize=9)
