"""IdentifyFibers 2.0.0rc1
=======================

Trace bright fibers in a grayscale plane or a calibrated Z-stack.

Getting started
---------------

* In Test Mode, step through a representative image with Estimate per
  image. Check a faint end, an isolated fiber and a crossing. A bundle
  can look like one thick fiber. Run EstimateFiberWidths separately
  to see where the widths were sampled without tracing.
* To compare groups with one range, reselect IdentifyFibers after a
  supported estimate, click Fix last estimate and save the pipeline.
  Automatic thresholds still adapt to intensity. Set the shortest
  biologically relevant length yourself. Review FiberSetup in Image
  for the actual widths and any fallback.
* In 2D start with Ridge hysteresis. Try transverse support for
  neighboring peaks or Coherence hysteresis for isolated filaments.
  Compare Oriented tracks at crossings of thin filaments.
* For stacks enable Process as 3D in NamesAndTypes. For example,
  0.25 µm square pixels and 0.80 µm steps give X = 1, Y = 1,
  Z = 3.2 there and Y pixel size = 0.25 µm here. For rectangular
  pixels enter the three spacings directly in this module. Check
  Fiber3D voxel sizes in Image against acquisition records.

Reading the measurements
------------------------

* Export Fiber_CenterlineLength (px) or Fiber3D_PathLength_um for
  curved paths. Fiber_Length is the 2D region's major axis.
* Each labeled pixel or voxel belongs to one object. Two paths may
  still meet. Inspect Fiber_RidgePairWarning or shared centers.
  In 3D follow both paths on adjacent slices.
* Geometric coverage measures the fraction of the 2D mask skeleton
  within two pixels of accepted paths. Check FiberUncoveredSkeleton.
  Fiber_StabilityScore tests sensitivity to a threshold change.
  A reproducible artifact can score 1.

Manuals and attribution
-----------------------

See docs/manual.en.md, docs/manual.pt-BR.md or docs/manual.es.md.
The default uses Sato enhancement with tracing based on FIRE (Fiber
Extraction). This independent Python implementation requires no MATLAB
or trained model.

Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008).
An algorithm for extracting the network geometry of three-dimensional collagen
gels. Journal of Microscopy 232(3), 463-475.
https://doi.org/10.1111/j.1365-2818.2008.02141.x
"""

import numpy as np
from .geometry import label_overlay

from .probability11 import PROBABILITY, external_foreground
from cellprofiler_core.image import Image
from cellprofiler_core.module import Module
from cellprofiler_core.object import Objects
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT, COLTYPE_INTEGER
from cellprofiler_core.setting import Binary
from cellprofiler_core.setting.choice import Choice
from cellprofiler_core.setting.subscriber import ImageSubscriber, LabelSubscriber
from cellprofiler_core.setting.text import Float, ImageName, Integer, LabelName

from .core import FiberSettings, analyze_fibers, measure_neighbors, centerline_labels, _parent_boxes
from .fft_orientation import draw_distribution, fft_orientation, _spectrum, _power_orientation
from .fft_outputs import charts


class IdentifyFibers(Module):
    # CellProfiler reads the class docstring, not the package docstring.
    __doc__ = __doc__
    module_name = "IdentifyFibers"
    category = "Object Processing"
    variable_revision_number = 14

    MODE_WHOLE = "Entire image"
    MODE_OBJECTS = "Within objects"

    FEATURES = (
        "Length", "CenterlineLength", "EndToEndLength", "Straightness",
        "Tortuosity", "Orientation", "WidthMean", "WidthMedian", "WidthMaximum",
        "CurvatureMean", "CurvatureMaximum", "IntensityMean", "IntensityMaximum",
        "IntensityIntegrated", "CenterY", "CenterX", "StartY", "StartX", "EndY", "EndX",
        "NearestCentroidDistance", "NeighborAlignment", "Isolated", "ComponentPathCount", "TouchesAnalysisEdge", "RidgePairWarning",
    )
    INTEGER_FEATURES = (
        "Isolated", "ComponentPathCount", "TouchesAnalysisEdge", "RidgePairWarning",
        "JunctionRefined", "ValleyRefined", "ContactRefined", "ReferenceSkeletonPixels", "UncoveredSkeletonPixels",
        "ResolvedSharedTails", "ResolvedSharedSegments",
    )
    QC_FEATURES = ("CoveragePercent", "ReferenceSkeletonPixels", "UncoveredSkeletonPixels", "CoverageTolerancePixels", "BoundaryDirectionGuidance", "ResolvedSharedTails", "ResolvedSharedSegments", "AssignedContrastPercent")
    SUMMARY_FEATURES = (
        "TotalLength", "MeanLength", "MedianLength", "StdLength",
        "TotalCenterlineLength", "MeanCenterlineLength",
        "MedianCenterlineLength", "StdCenterlineLength",
        "MeanWidth", "MedianWidth", "MaximumWidth", "MeanOrientation",
        "OrientationSD", "AlignmentCoefficient", "MeanStraightness",
        "MeanTortuosity", "MeanCurvature", "MeanIntensity",
        "IsolatedFiberCount", "MeanNearestCentroidDistance", "MeanNeighborAlignment",
    )

    def create_settings(self):
        self.input_image = ImageSubscriber("Select the input fiber image", "None")
        self.analysis_mode = Choice("Analyze fibers in", [self.MODE_WHOLE, self.MODE_OBJECTS])
        self.input_objects = LabelSubscriber("Select parent objects", "None")
        self.output_objects = LabelName("Name the output fiber objects", "Fibers")
        self.enhanced_image = ImageName("Name the enhanced image", "FiberEnhanced")
        self.skeleton_image = ImageName("Name the skeleton image", "FiberSkeleton")
        self.min_width = Float("Minimum expected fiber width (pixels)", 1.0, minval=0.1)
        self.max_width = Float("Maximum expected fiber width (pixels)", 8.0, minval=0.1)
        self.num_scales = Integer("Number of enhancement scales", 4, minval=1)
        self._contact_methods = ("Ridge + contact check", "Ridge + transverse support")
        self._automatic_methods = ("Ridge hysteresis", *self._contact_methods, "Coherence hysteresis",
                                   "Otsu", "Li", "Directional hysteresis", "Oriented tracks")
        self.threshold_method = Choice("Threshold method", [
            *self._automatic_methods, "Percentile", "Manual", "CellProfiler binary image", PROBABILITY,
        ])
        self.threshold_value = Float("Manual threshold", 0.15, minval=0.0, maxval=1.0)
        self.threshold_percentile = Float("Threshold percentile", 75.0, minval=0.0, maxval=100.0)
        self.minimum_length = Float("Minimum fiber length (pixels)", 15.0, minval=0.0)
        self.minimum_area = Integer("Minimum segmented area (pixels²)", 10, minval=1)
        self.closing_radius = Integer("Closing radius (pixels)", 1, minval=0)
        self.crossing_max_angle = Float("Maximum crossing deflection (degrees)", 35.0, minval=0.0, maxval=90.0)
        self.tangent_points = Integer("Minimum points for branch direction", 5, minval=2)
        self.threshold_correction = Float("Threshold correction factor", 1.0, minval=0.001)
        self.threshold_lower = Float("Lower threshold bound", 0.0, minval=0.0, maxval=1.0)
        self.threshold_upper = Float("Upper threshold bound", 1.0, minval=0.0, maxval=1.0)
        self.binary_image = ImageSubscriber("Select binary fiber image from CellProfiler", "None")
        self.neighbor_radius = Float("Neighbor search radius (pixels)", 30.0, minval=0.01)
        self.use_fft = Binary("Calculate image-based FFT orientation?", False)
        self.fft_low = Float("FFT minimum frequency (cycles/pixel)", 0.02, minval=0.0, maxval=0.5)
        self.fft_high = Float("FFT maximum frequency (cycles/pixel)", 0.45, minval=0.0, maxval=0.5)
        self.fft_plot_name = ImageName("Name the FFT orientation distribution image", "FiberFFTDistribution")
        self.fft_report_name = ImageName("Name the FFT analysis report image", "FiberFFTReport")
        self.show_advanced = Binary("Show advanced settings?", False)
        self.uncovered_image = ImageName("Name the uncovered skeleton image", "FiberUncoveredSkeleton")
        self.boundary_direction_weight = Float("Direction guidance for object boundaries", 1.0, minval=0.0, maxval=5.0)
        descriptions = {
            "input_image": (
                "Choose a bright-fiber grayscale image or stack. The plugin measures "
                "intensities on this input, so keep the same preprocessing across samples."
            ),
            "analysis_mode": (
                "Choose Entire image to follow fibers across the field. Within objects "
                "analyzes each parent separately. A fiber crossing two parents can contribute "
                "one shorter segment to each."
            ),
            "input_objects": (
                "Select non-overlapping regions already identified in this pipeline. A fiber "
                "ends at the parent boundary even when it continues in the original image."
            ),
            "output_objects": (
                "Name the fiber objects used by downstream modules and exported measurements. "
                "Each assigned region pixel belongs to one object. Give each module distinct "
                "object and image names. Later IdentifyFibers modules append the object name "
                "to their summary, quality control and FFT measurements."
            ),
            "enhanced_image": (
                "Name the detection image. Oriented tracks displays the strongest directional response at each pixel. All Ridge modes use the same enhancement. Coherence hysteresis weights Sato by local contrast and alignment. It does "
                "not replace the original input for intensity measurements."
            ),
            "skeleton_image": (
                "Name the binary image of detected paths before length filtering. The colored "
                "centerlines in the overview show accepted fibers only."
            ),
            "min_width": (
                "Measure across the thinnest fiber you want to see. Raising the minimum can "
                "hide fine fibers. Lowering it can reveal fine fibers and noise. Below 1 px "
                "the finest 2D Sato scale stays the same."
            ),
            "max_width": (
                "Measure across the widest individual fiber of interest. Raising this value "
                "favors broader features and can merge neighbors. Lowering it favors narrow "
                "fibers and may miss wide ones. This setting does not cap the measured width."
            ),
            "num_scales": (
                "More scales sample intermediate widths more finely and take longer. Fewer "
                "scales are faster but can miss intermediate widths. With one scale, only the "
                "minimum width is sampled."
            ),
            "threshold_method": (
                "Start with Ridge hysteresis. Compare Ridge + contact check for touching fibers "
                "and Ridge + transverse support for parallel peaks. For isolated filaments try "
                "Coherence hysteresis. Try Oriented tracks for thin crossing filaments. "
                "Inspect shared centers. Directional hysteresis follows weak extensions. "
                "Use Otsu or Li for uniform backgrounds or supply a mask or probability map."
            ),
            "threshold_value": (
                "Threshold from 0 to 1 in normalized enhancement. Decreasing it includes "
                "faint signal and more background. Increasing it can remove weak segments and "
                "fragment fibers."
            ),
            "threshold_percentile": (
                "Percentile of enhancement used as the threshold. Increasing it generally "
                "retains fewer pixels. Decreasing it includes weaker signal. This is not the "
                "percentage of fibers to retain."
            ),
            "minimum_length": (
                "Raise it to remove short fragments. Lower it to retain branches. In Oriented tracks "
                "it also sets the filter span. Longer spans favor straight runs and may lose bends. "
                "In Coherence hysteresis it affects background and direction estimates. Check "
                "Fiber_FlankSupportFraction to assess both sides near a boundary."
            ),
            "minimum_area": (
                "Raise the minimum area to remove isolated specks. Lower it to keep small "
                "regions. In the Ridge modes this also sets the minimum area of a connected "
                "patch of local contrast when the background variation can be estimated."
            ),
            "closing_radius": (
                "Try zero when a dark gap between neighboring fibers disappears from the "
                "mask. Increasing this radius can fill small gaps along a fiber and can also "
                "connect distinct fibers."
            ),
            "crossing_max_angle": (
                "At a junction, a smaller angle favors the straighter continuation. Raise it "
                "if a visible bend is cut short. Then check that the path still follows the "
                "same fiber through crossings."
            ),
            "tangent_points": (
                "Minimum number of points used to estimate branch direction. The window also "
                "grows with local width. Increasing it smooths irregularities but can miss "
                "tight curves. Decreasing it makes direction more sensitive to noise."
            ),
            "threshold_correction": (
                "Start at 1. Lower it slightly to retain a faint stretch, then check for "
                "false connections. Raise it if background enters the mask, then check for "
                "missing ends. This factor scales both thresholds in hysteresis modes."
            ),
            "threshold_lower": (
                "Lower bound of the automatic threshold, from 0 to 1. Increasing it matters "
                "only when the calculated threshold falls below this bound and can exclude "
                "faint signal. Decreasing it permits lower thresholds."
            ),
            "threshold_upper": (
                "Upper bound of the automatic threshold, from 0 to 1. Decreasing it matters "
                "only when the calculated threshold exceeds this bound and can include faint "
                "signal and background. Increasing it permits stricter thresholds."
            ),
            "binary_image": (
                "Select a registered binary image with the same shape as the input. In 2D, "
                "closing and the minimum area filter still apply. In 3D, match voxel spacing "
                "as well. The binary volume bypasses Sato."
            ),
            "neighbor_radius": (
                "This radius controls 2D neighborhood measurements. Increasing it includes "
                "more centroids and reduces the number of isolated fibers. Decreasing it "
                "restricts the comparison to closer neighbors. Paths and regions stay the "
                "same."
            ),
            "use_fft": (
                "Measure orientation from the Fourier power distribution of the original "
                "image. This analysis is independent of fiber objects and does not change "
                "fiber detection."
            ),
            "fft_low": (
                "Minimum frequency in cycles/pixel. Increasing it excludes broader spatial "
                "variations. Decreasing it includes larger-scale structures and possible "
                "background gradients. It affects FFT only."
            ),
            "fft_high": (
                "Maximum frequency in cycles/pixel. Increasing it includes finer details and "
                "possibly noise. Decreasing it excludes them. It affects FFT only."
            ),
            "fft_plot_name": (
                "Name the orientation plot. The plugin draws it on first use, including SaveImages. "
                "This name is retained in pipeline settings for compatibility."
            ),
            "fft_report_name": (
                "Name the whole-image report containing the input, spectrum and orientation "
                "plots. It is drawn on demand unless keeping the input and spectrum would exceed "
                "64 MiB. In Within objects mode it "
                "represents the whole image."
            ),
            "show_advanced": (
                "Show extra settings for the current mode. Closing this section leaves your "
                "changes in effect."
            ),
            "uncovered_image": (
                "This image marks parts of the 2D mask skeleton farther than two pixels from "
                "any accepted path. Compare those locations with the original image. Missing "
                "paths and excluded short branches can both appear here."
            ),
            "boundary_direction_weight": (
                "Use this when the paths look right but two regions divide in the wrong "
                "place. Increasing the weight favors expansion across the paths. Decreasing "
                "it gives distance and intensity more influence. Zero removes the directional "
                "term. The centerlines stay fixed."
            ),
        }
        for name, description in descriptions.items():
            getattr(self, name).doc = description

    def settings(self):
        return [
            self.input_image, self.analysis_mode, self.input_objects, self.output_objects,
            self.enhanced_image, self.skeleton_image, self.min_width, self.max_width,
            self.num_scales, self.threshold_method, self.threshold_value,
            self.threshold_percentile, self.minimum_length, self.minimum_area,
            self.closing_radius,
            self.crossing_max_angle, self.tangent_points, self.threshold_correction,
            self.threshold_lower, self.threshold_upper,
            self.binary_image, self.neighbor_radius,
            self.use_fft, self.fft_low, self.fft_high, self.fft_plot_name, self.fft_report_name, self.show_advanced, self.uncovered_image, self.boundary_direction_weight,
        ]

    def visible_settings(self):
        result = [self.input_image, self.analysis_mode]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            result.append(self.input_objects)
        result += [self.output_objects, self.min_width, self.max_width, self.threshold_method]
        if self.threshold_method.value == "Manual":
            result.append(self.threshold_value)
        elif self.threshold_method.value == "Percentile":
            result.append(self.threshold_percentile)
        elif self.threshold_method.value == "CellProfiler binary image":
            result.append(self.binary_image)
        elif self.threshold_method.value == PROBABILITY:
            result += [self.probability_image, self.probability_cutoff]
        if self.threshold_method.value in self._automatic_methods:
            result.append(self.threshold_correction)
        result += [self.minimum_length, self.use_fft]
        if self.use_fft.value:
            result.append(self.fft_report_name)
        result.append(self.show_advanced)
        if self.show_advanced.value:
            result += [self.enhanced_image, self.skeleton_image, self.uncovered_image]
            if self.threshold_method.value != "Oriented tracks":
                result.append(self.num_scales)
            result.append(self.boundary_direction_weight)
            if self.threshold_method.value in self._automatic_methods:
                result += [self.threshold_lower, self.threshold_upper]
            if self.use_fft.value:
                result += [self.fft_low, self.fft_high, self.fft_plot_name]
            result.append(self.minimum_area)
            if self.threshold_method.value not in (PROBABILITY, "Oriented tracks"):
                result.append(self.closing_radius)
            result += [self.crossing_max_angle, self.tangent_points, self.neighbor_radius]
        return result

    def _instance_suffix(self, pipeline):
        """Keep legacy first-instance columns stable when appending or disabling modules."""
        if pipeline is not None and any(
            m.module_name == self.module_name and m.module_num < self.module_num
            for m in pipeline.modules(exclude_disabled=False)
        ):
            return "_" + self.output_objects.value
        return ""

    def run(self, workspace):
        input_image = workspace.image_set.get_image(self.input_image.value, must_be_grayscale=True)
        labels = None
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parents = workspace.object_set.get_objects(self.input_objects.value)
            if parents.overlapping():
                raise ValueError("2D parent objects must have exclusive pixel ownership.")
            labels = parents.segmented
        settings = FiberSettings(
            tracing_method="fire2d",
            min_width=self.min_width.value,
            max_width=self.max_width.value,
            num_scales=self.num_scales.value,
            threshold_method=self.threshold_method.value.lower() if self.threshold_method.value not in ("CellProfiler binary image", PROBABILITY) else "otsu",
            threshold_value=self.threshold_value.value if self.threshold_method.value == "Manual" else FiberSettings.threshold_value,
            threshold_percentile=self.threshold_percentile.value if self.threshold_method.value == "Percentile" else FiberSettings.threshold_percentile,
            threshold_correction=self.threshold_correction.value if self.threshold_method.value in self._automatic_methods else 1.0,
            threshold_lower=self.threshold_lower.value if self.threshold_method.value in self._automatic_methods else 0.0,
            threshold_upper=self.threshold_upper.value if self.threshold_method.value in self._automatic_methods else 1.0,
            minimum_length=self.minimum_length.value,
            boundary_direction_weight=self.boundary_direction_weight.value,
            minimum_area=self.minimum_area.value,
            closing_radius=0 if self.threshold_method.value in (PROBABILITY, "Oriented tracks") else self.closing_radius.value,
            crossing_max_angle=self.crossing_max_angle.value,
            tangent_points=self.tangent_points.value,
            **self._planar_options(),
        )
        if self.use_fft.value and not 0 <= self.fft_low.value < self.fft_high.value <= 0.5:
            raise ValueError("FFT frequencies must satisfy 0 <= minimum < maximum <= 0.5.")
        binary = None
        analysis_mask = input_image.mask
        if self.threshold_method.value == "CellProfiler binary image":
            thresholded = workspace.image_set.get_image(self.binary_image.value, must_be_binary=True)
            if thresholded.dimensions != 2 or thresholded.pixel_data.shape != input_image.pixel_data.shape:
                raise ValueError("The binary image must match the 2D input dimensions.")
            # Closing may fill gaps in the segmentation but must respect
            # pixels excluded by the binary image's own CellProfiler mask.
            domain = thresholded.mask
            if domain.shape != thresholded.pixel_data.shape or analysis_mask.shape != domain.shape:
                raise ValueError("Both input masks must match the 2D input dimensions.")
            analysis_mask = analysis_mask & domain
            binary = thresholded.pixel_data
        elif self.threshold_method.value == PROBABILITY:
            binary, analysis_mask = external_foreground(self, workspace, input_image, analysis_mask)
        run_setup = None
        if hasattr(self, "width_mode"):
            from . import setup20
            run_setup = setup20.prepare(self, workspace, input_image, analysis_mask, labels, None, settings)
        if run_setup is not None:
            settings = run_setup.cfg
        result = analyze_fibers(
            input_image.pixel_data, labels, analysis_mask, settings, segmentation_mask=binary,
            cut_log=run_setup.cuts if run_setup is not None else None,
        )
        measure_neighbors(result.fibers, self.neighbor_radius.value)
        objects = Objects()
        objects.segmented = result.label_image
        objects.parent_image = input_image
        workspace.object_set.add_objects(objects, self.output_objects.value)
        output_mask = {"mask": analysis_mask} if self.threshold_method.value == PROBABILITY else {}
        workspace.image_set.add(self.enhanced_image.value, Image(result.enhanced, parent_image=input_image, **output_mask))
        workspace.image_set.add(self.skeleton_image.value, Image(result.skeleton, parent_image=input_image, **output_mask))
        workspace.image_set.add(self.uncovered_image.value,
                                Image(result.uncovered_skeleton, parent_image=input_image, **output_mask))
        suffix = self._instance_suffix(workspace.pipeline)
        self._add_measurements(workspace, result, suffix)
        if hasattr(self, "probability_image"):
            from . import options11
            options11.record(self, workspace, result, analysis_mask, labels, None,
                             settings=settings, signal=input_image.pixel_data)
        if self.use_fft.value:
            input_data = input_image.pixel_data
            mask = input_image.mask
            kwargs = {"low_frequency": self.fft_low.value, "high_frequency": self.fft_high.value}
            power = _spectrum(input_data, mask)
            angle, alignment, distribution = _power_orientation(power, return_distribution=True, **kwargs)
            fft_plot, fft_report = charts(input_data, distribution, angle, alignment,
                                          self.fft_low.value, self.fft_high.value, power)
            workspace.image_set.add(self.fft_plot_name.value, fft_plot)
            workspace.image_set.add(self.fft_report_name.value, fft_report)
            del power
            workspace.measurements.add_image_measurement("FiberFFT_Orientation" + suffix, angle)
            workspace.measurements.add_image_measurement("FiberFFT_Alignment" + suffix, alignment)
            if labels is not None:
                count = workspace.object_set.get_objects(self.input_objects.value).count
                values = [(np.nan, np.nan)] * count
                for index, box in _parent_boxes(labels):
                    values[index - 1] = fft_orientation(
                        input_data[box], mask[box] & (labels[box] == index), **kwargs
                    )
                for i, feature in enumerate(("Orientation", "Alignment")):
                    workspace.measurements.add_measurement(self.input_objects.value, "FiberFFT_" + feature + suffix,
                                                          np.asarray([v[i] for v in values], dtype=float))
        if self.show_window:
            workspace.display_data.input_image = input_image.pixel_data
            workspace.display_data.enhanced = result.enhanced
            workspace.display_data.enhancement_title = (
                "Peak directional response" if self.threshold_method.value == "Oriented tracks"
                else "Sato + local coherence" if self.threshold_method.value == "Coherence hysteresis"
                else "Sato (transverse support)" if self.threshold_method.value == "Ridge + transverse support"
                else "Sato enhancement (contact check)" if self.threshold_method.value == "Ridge + contact check"
                else "Sato enhancement"
            )
            workspace.display_data.skeleton = result.skeleton
            workspace.display_data.fiber_labels = result.label_image
            workspace.display_data.fiber_overlay = label_overlay(
                result.label_image, image=input_image.pixel_data, alpha=0.45
            )
            paths = centerline_labels(result.fibers, input_image.pixel_data.shape)
            workspace.display_data.centerline_overlay = label_overlay(paths, image=input_image.pixel_data)
            workspace.display_data.fiber_count = len(result.fibers)
            workspace.display_data.coverage_percent = result.coverage_percent
            workspace.display_data.assigned_contrast = result.assigned_contrast_percent
            workspace.display_data.junction_paths = sum(
                (f.component_path_count > 1 or bool(f.ridge_pair_warning)) for f in result.fibers)
            workspace.display_data.boundary_direction_weight = self.boundary_direction_weight.value
            workspace.display_data.resolved_shared_tails = result.resolved_shared_tails
            workspace.display_data.resolved_shared_segments = result.resolved_shared_segments
            workspace.display_data.fft_values = (distribution, angle, alignment) if self.use_fft.value else None
            workspace.display_data.dimensions = input_image.dimensions
            workspace.display_data.summary_rows = self._make_summary_rows(result.fibers)
            workspace.display_data.setting_rows = self._make_setting_rows()
        if run_setup is not None:
            setup20.record(self, workspace, run_setup, suffix)

    @staticmethod
    def _linear_statistics(values):
        values = np.asarray(values, dtype=float)
        values = values[np.isfinite(values)]
        if values.size == 0:
            return ["—"] * 5
        return [
            f"{np.mean(values):.3f}",
            f"{np.median(values):.3f}",
            f"{np.std(values):.3f}",
            f"{np.min(values):.3f}",
            f"{np.max(values):.3f}",
        ]

    @staticmethod
    def _axial_orientation_statistics(values):
        """Return circular mean, circular SD, and axial alignment for 0–180° data."""

        values = np.asarray(values, dtype=float)
        values = values[np.isfinite(values)]
        if values.size == 0:
            return float("nan"), float("nan"), float("nan")
        doubled = np.deg2rad(2.0 * values)
        cosine = float(np.mean(np.cos(doubled)))
        sine = float(np.mean(np.sin(doubled)))
        resultant = float(np.hypot(cosine, sine))
        if resultant <= 1e-12:
            return float("nan"), float("nan"), 0.0
        resultant = min(resultant, 1.0)
        mean_angle = float((np.degrees(np.arctan2(sine, cosine)) / 2.0) % 180.0)
        circular_sd = float(np.degrees(np.sqrt(-2.0 * np.log(resultant))) / 2.0)
        return mean_angle, circular_sd, resultant

    def _make_summary_rows(self, fibers):
        if not fibers:
            return [["Fiber count", "0", "objects"]]

        angle, _, alignment = self._axial_orientation_statistics([f.orientation for f in fibers])

        def formatted(value):
            return f"{value:.3f}" if np.isfinite(value) else "—"

        return [
            ["Fiber count", str(len(fibers)), "objects"],
            ["Centerline length", self._linear_statistics([f.centerline_length for f in fibers])[0], "px"],
            ["Mean fiber width", self._linear_statistics([f.width_mean for f in fibers])[0], "pixels"],
            ["Fiber orientation (axial)", formatted(angle), "degrees"],
            ["Axial alignment coefficient", formatted(alignment), "0–1"],
        ]

    def _planar_options(self):
        # The legacy planar adapter has no revision-17 switches.
        return {}

    def _make_setting_rows(self):
        options = self._planar_options()
        active = [label for k, label in (("refine_junctions", "junctions"), ("bridge_gaps", "gaps"),
                                         ("protect_valleys", "valleys")) if k in options]
        return [
            ["Analysis region", self.analysis_mode.value],
            ["Expected width", f"{self.min_width.value:g}–{self.max_width.value:g} px"],
            ["Threshold", (f"Probability ≥ {self.probability_cutoff.value:g}" if self.threshold_method.value == PROBABILITY else self.threshold_method.value)],
            ["Minimum length", f"{self.minimum_length.value:g} px"],
            ["Method", "Oriented tracks" if self.threshold_method.value == "Oriented tracks" else "Sato + FIRE-inspired"],
            ["Maximum deflection", f"{self.crossing_max_angle.value:g}°"],
        ] + ([["Extra checks", ", ".join(active)]] if active else [])

    def _summary_measurements(self, fibers):
        def values(attribute):
            result = np.asarray([getattr(fiber, attribute) for fiber in fibers], dtype=float)
            return result[np.isfinite(result)]

        def mean(attribute):
            data = values(attribute)
            return float(np.mean(data)) if data.size else float("nan")

        lengths = values("length")
        paths = values("centerline_length")
        widths = values("width_mean")
        maxima = values("width_maximum")
        orientations = values("orientation")
        angle_mean, angle_sd, alignment = self._axial_orientation_statistics(orientations)
        return {
            "TotalLength": float(np.sum(lengths)) if lengths.size else 0.0,
            "MeanLength": float(np.mean(lengths)) if lengths.size else float("nan"),
            "MedianLength": float(np.median(lengths)) if lengths.size else float("nan"),
            "StdLength": float(np.std(lengths)) if lengths.size else float("nan"),
            "TotalCenterlineLength": float(np.sum(paths)),
            "MeanCenterlineLength": float(np.mean(paths)) if paths.size else float("nan"),
            "MedianCenterlineLength": float(np.median(paths)) if paths.size else float("nan"),
            "StdCenterlineLength": float(np.std(paths)) if paths.size else float("nan"),
            "MeanWidth": float(np.mean(widths)) if widths.size else float("nan"),
            "MedianWidth": float(np.median(widths)) if widths.size else float("nan"),
            "MaximumWidth": float(np.max(maxima)) if maxima.size else float("nan"),
            "MeanOrientation": angle_mean,
            "OrientationSD": angle_sd,
            "AlignmentCoefficient": alignment,
            "MeanStraightness": mean("straightness"),
            "MeanTortuosity": mean("tortuosity"),
            "MeanCurvature": mean("curvature_mean"),
            "MeanIntensity": mean("intensity_mean"),
            "IsolatedFiberCount": float(sum(fiber.isolated for fiber in fibers)),
            "MeanNearestCentroidDistance": mean("nearest_distance"),
            "MeanNeighborAlignment": mean("neighbor_alignment"),
        }

    def display(self, workspace, figure):
        """Keep the images usable in CellProfiler's default 640 × 480 window."""
        import textwrap

        data = workspace.display_data
        figure.set_subplots((3, 2), dimensions=data.dimensions)
        original = figure.subplot_imshow_grayscale(
            0, 0, data.input_image, title="Input fiber image")
        response = figure.subplot_imshow_grayscale(
            1, 0, data.enhanced, title=getattr(data, "enhancement_title", "Sato enhancement"),
            sharexy=original)
        labels = figure.subplot_imshow_color(
            2, 0, data.fiber_overlay, title=f"Fiber regions (n={data.fiber_count})",
            sharexy=original)
        paths = figure.subplot_imshow_color(
            0, 1, data.centerline_overlay, title="Centerlines", sharexy=original)
        ax = figure.subplot(1, 1)
        width, height = ax.figure.get_size_inches()
        compact = width < 11 or height < 5.5
        small = width < 6 or height < 3.9
        note_size = 6.5 if small else 7.5 if compact else 8
        if compact:
            for panel in (original, response, labels, paths):
                panel.title.set_fontsize(8 if small else 9)
                panel.title.set_text(textwrap.fill(panel.get_title(), 21))
                panel.tick_params(labelsize=7, pad=1, length=2)
        ax.set_axis_off()
        ax.set_title("Fiber measurements", fontsize=9 if compact else 11)
        short_labels = {"Centerline length": "Mean path" if compact else "Mean path length",
                        "Mean fiber width": "Mean width",
                        "Fiber orientation (axial)": "Axial angle" if compact else "Axial orientation",
                        "Axial alignment coefficient": "Alignment"}
        units = {"pixels": "px", "degrees": "deg", "objects": "n" if compact else "objects"}
        table_rows = [[short_labels.get(label, label), value, units.get(unit, unit)]
                      for label, value, unit in data.summary_rows]
        table = ax.table(cellText=table_rows,
                         colLabels=["Metric", "Value", "Unit"] if compact else
                                   ["Measurement", "Mean / value", "Unit"],
                         colWidths=[.48, .34, .18] if compact else [.50, .30, .20],
                         cellLoc="left", bbox=[0., .32, 1., .64] if compact else [0., .26, 1., .64])
        table.auto_set_font_size(False)
        table.set_fontsize(6 if small else 7.5 if compact else 9)
        for (row, col), cell in table.get_celld().items():
            cell.set_edgecolor("0.65")
            cell.set_linewidth(.6)
            cell.PAD = .06
            if row == 0:
                cell.set_facecolor("0.92")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("white" if row % 2 else "0.97")
                if col == 1:
                    cell.get_text().set_ha("right")
        coverage = getattr(data, "coverage_percent", float("nan"))
        contrast = getattr(data, "assigned_contrast", float("nan"))
        text = f"{contrast:.1f}%" if np.isfinite(contrast) else "n/a"
        coverage_text = f"{coverage:.1f}%" if np.isfinite(coverage) else "n/a"
        review = getattr(data, "junction_paths", 0)
        tails = getattr(data, "resolved_shared_tails", 0)
        spans = getattr(data, "resolved_shared_segments", 0)
        if compact:
            resolved = "Tails / spans" if small else "Resolved tails / spans"
            qc = (f"Coverage (2 px)  {coverage_text}\n"
                  f"Assigned contrast  {text}\n"
                  f"Review  {review} paths\n"
                  f"{resolved}  {tails} / {spans}")
        else:
            qc = (f"Geometric coverage (2 px): {coverage_text}\n"
                  f"Assigned contrast: {text}   Review: {review} paths\n"
                  f"Shared traces resolved (tails / segments): {tails} / {spans}")
        # Long text must not shrink all three image columns in constrained_layout.
        ax.text(.01, .28 if compact else .20, qc, transform=ax.transAxes,
                fontsize=note_size, color="0.30", va="top",
                linespacing=1.05, in_layout=False)
        ax = figure.subplot(2, 1)
        if data.fft_values is not None:
            draw_distribution(ax, *data.fft_values, fontsize=7 if compact else 9)
        else:
            ax.set_axis_off()
            ax.set_title("Analysis settings", fontsize=9 if compact else 11)
            limit = max(21, int(width * (3.9 if compact else 4.2)))
            rows = []
            for key, value in data.setting_rows:
                text = f"{key}: {value}"
                if len(text) > limit and len(value) <= limit:
                    rows.append(f"{key}:\n{value}")
                else:
                    rows.append(textwrap.fill(text, limit, break_on_hyphens=False))
            step = .94 / max(8, sum(row.count("\n") + 1 for row in rows))
            y = .97
            for row in rows:
                ax.text(.01, y, row, transform=ax.transAxes, fontsize=6.5 if small else 8 if compact else 9,
                        va="top", linespacing=1.05, in_layout=False)
                y -= step * (row.count("\n") + 1)

    def _add_measurements(self, workspace, result, suffix):
        measurements = workspace.measurements
        name = self.output_objects.value
        attrs = {
            "Length": "length", "CenterlineLength": "centerline_length", "EndToEndLength": "end_to_end_length", "Straightness": "straightness",
            "Tortuosity": "tortuosity", "Orientation": "orientation",
            "WidthMean": "width_mean", "WidthMedian": "width_median",
            "WidthMaximum": "width_maximum", "CurvatureMean": "curvature_mean",
            "CurvatureMaximum": "curvature_maximum", "IntensityMean": "intensity_mean",
            "IntensityMaximum": "intensity_maximum", "IntensityIntegrated": "intensity_integrated",
            "CenterY": "center_y", "CenterX": "center_x", "StartY": "start_y",
            "StartX": "start_x", "EndY": "end_y", "EndX": "end_x",
            "NearestCentroidDistance": "nearest_distance", "NeighborAlignment": "neighbor_alignment", "Isolated": "isolated",
            "ComponentPathCount": "component_path_count",
            "TouchesAnalysisEdge": "touches_analysis_edge",
            "RidgePairWarning": "ridge_pair_warning",
        }
        if self.threshold_method.value == "Coherence hysteresis":
            attrs["FlankSupportFraction"] = "flank_support_fraction"
        if self.threshold_method.value in self._contact_methods:
            attrs["ContactRefined"] = "contact_refined"
            attrs["SharedCenterlineFraction"] = "shared_centerline_fraction"
        attrs.update(self._extra_planar_attributes())
        for feature, attr in attrs.items():
            dtype = int if feature in self.INTEGER_FEATURES else float
            measurements.add_measurement(name, f"Fiber_{feature}", np.asarray(
                [getattr(f, attr) for f in result.fibers], dtype=dtype))
        measurements.add_measurement(name, "Number_Object_Number", np.arange(1, len(result.fibers) + 1))
        measurements.add_measurement(name, "Location_Center_X", np.asarray([f.center_x for f in result.fibers]))
        measurements.add_measurement(name, "Location_Center_Y", np.asarray([f.center_y for f in result.fibers]))
        measurements.add_image_measurement(f"Count_{name}", len(result.fibers))
        qc_values = (result.coverage_percent, result.reference_skeleton_pixels,
                     int(result.uncovered_skeleton.sum()), 2., self.boundary_direction_weight.value, result.resolved_shared_tails, result.resolved_shared_segments,
                     result.assigned_contrast_percent)
        for feature, value in zip(self.QC_FEATURES, qc_values):
            cast = int if feature in self.INTEGER_FEATURES else float
            measurements.add_image_measurement("FiberQC_" + feature + suffix, cast(value))
        image_summary = self._summary_measurements(result.fibers)
        for feature, value in image_summary.items():
            measurements.add_image_measurement(f"FiberSummary_{feature}{suffix}", value)
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parent_name = self.input_objects.value
            parents = np.asarray([f.parent_object for f in result.fibers], dtype=int)
            measurements.add_measurement(name, f"Parent_{parent_name}", parents)
            parent_objects = workspace.object_set.get_objects(parent_name)
            child_counts = np.bincount(parents, minlength=parent_objects.count + 1)[1:]
            measurements.add_measurement(parent_name, f"Children_{name}_Count", child_counts)
            groups = [[] for _ in range(parent_objects.count)]
            for fiber in result.fibers:
                groups[fiber.parent_object - 1].append(fiber)
            parent_summaries = [self._summary_measurements(group) for group in groups]
            for feature in self.SUMMARY_FEATURES:
                measurements.add_measurement(
                    parent_name,
                    f"FiberSummary_{feature}{suffix}",
                    np.asarray([summary[feature] for summary in parent_summaries], dtype=float),
                )

    def _extra_planar_attributes(self):
        fields = {}
        options = self._planar_options()
        if "refine_junctions" in options:
            fields["JunctionRefined"] = "junction_refined"
        if "protect_valleys" in options:
            fields["ValleyRefined"] = "valley_refined"
            fields["AssignedWidthMean"] = "assigned_width_mean"
        if "bridge_gaps" in options:
            fields["InferredLength"] = "inferred_length"
            fields["ObservedLength"] = "observed_length"
        return fields

    def _planar_features(self):
        features = self.FEATURES
        if self.threshold_method.value in self._contact_methods:
            features += ("ContactRefined", "SharedCenterlineFraction")
        if self.threshold_method.value == "Coherence hysteresis":
            features += ("FlankSupportFraction",)
        return features + tuple(self._extra_planar_attributes())

    def get_measurement_columns(self, pipeline):
        name = self.output_objects.value
        suffix = self._instance_suffix(pipeline)
        columns = [(name, f"Fiber_{f}", COLTYPE_INTEGER if f in self.INTEGER_FEATURES else COLTYPE_FLOAT)
                   for f in self._planar_features()]
        columns += [
            (name, "Number_Object_Number", COLTYPE_INTEGER),
            (name, "Location_Center_X", COLTYPE_FLOAT),
            (name, "Location_Center_Y", COLTYPE_FLOAT),
            ("Image", f"Count_{name}", COLTYPE_INTEGER),
        ]
        columns += [("Image", "FiberQC_" + feature + suffix,
                     COLTYPE_INTEGER if feature in self.INTEGER_FEATURES else COLTYPE_FLOAT)
                    for feature in self.QC_FEATURES]
        columns += [("Image", f"FiberSummary_{feature}{suffix}", COLTYPE_FLOAT) for feature in self.SUMMARY_FEATURES]
        if self.use_fft.value:
            columns += [("Image", "FiberFFT_" + feature + suffix, COLTYPE_FLOAT) for feature in ("Orientation", "Alignment")]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            columns += [
                (name, f"Parent_{self.input_objects.value}", COLTYPE_INTEGER),
                (self.input_objects.value, f"Children_{name}_Count", COLTYPE_INTEGER),
            ]
            if self.use_fft.value:
                columns += [(self.input_objects.value, "FiberFFT_" + feature + suffix, COLTYPE_FLOAT) for feature in ("Orientation", "Alignment")]
            columns += [
                (self.input_objects.value, f"FiberSummary_{feature}{suffix}", COLTYPE_FLOAT)
                for feature in self.SUMMARY_FEATURES
            ]
        return columns

    def upgrade_settings(self, setting_values, variable_revision_number, module_name):
        if variable_revision_number == 1:
            setting_values = list(setting_values) + ["1.0", "0.0", "1.0"]
            variable_revision_number = 2
        if variable_revision_number == 2:
            setting_values = list(setting_values) + ["None", "30.0"]
            variable_revision_number = 3
        if variable_revision_number == 3:
            setting_values = list(setting_values) + ["No", "0.02", "0.45"]
            variable_revision_number = 4
        if variable_revision_number == 4:
            setting_values = list(setting_values) + ["FiberFFTDistribution"]
            variable_revision_number = 5
        if variable_revision_number == 5:
            setting_values = list(setting_values) + ["FiberFFTReport"]
            variable_revision_number = 6
        if variable_revision_number == 6:
            setting_values = list(setting_values) + ["No"]
            variable_revision_number = 7
        if variable_revision_number == 7:
            setting_values = list(setting_values[:-1])
            variable_revision_number = 8
        if variable_revision_number == 8:
            setting_values = list(setting_values) + ["Yes"]
            variable_revision_number = 9
        if variable_revision_number == 9:
            setting_values = list(setting_values) + ["Skeleton (current)"]
            variable_revision_number = 10
        if variable_revision_number == 10:
            variable_revision_number = 11
        if variable_revision_number == 11:
            setting_values = list(setting_values) + ["FiberUncoveredSkeleton"]
            variable_revision_number = 12
        if variable_revision_number == 12:
            setting_values = list(setting_values) + ["1.0"]
            variable_revision_number = 13
        if variable_revision_number == 13:
            # Retire skeleton-only controls and the algorithm selector. All
            # remaining values retain their positions relative to each other.
            setting_values = [value for i, value in enumerate(setting_values)
                              if i not in (15, 16, 30)]
            variable_revision_number = 14
        return setting_values, variable_revision_number

    def get_categories(self, pipeline, object_name):
        if object_name == self.output_objects.value:
            result = ["Fiber", "Location", "Number"]
            if self.analysis_mode.value == self.MODE_OBJECTS:
                result.append("Parent")
            return result
        if self.analysis_mode.value == self.MODE_OBJECTS and object_name == self.input_objects.value:
            return ["Children", "FiberSummary"] + (["FiberFFT"] if self.use_fft.value else [])
        if object_name == "Image":
            return ["Count", "FiberSummary", "FiberQC"] + (["FiberFFT"] if self.use_fft.value else [])
        return []

    def get_measurements(self, pipeline, object_name, category):
        suffix = self._instance_suffix(pipeline)
        if object_name == "Image" and category == "FiberQC":
            return [key + suffix for key in self.QC_FEATURES]
        if self.use_fft.value and category == "FiberFFT" and (object_name == "Image" or (self.analysis_mode.value == self.MODE_OBJECTS and object_name == self.input_objects.value)):
            return ["Orientation" + suffix, "Alignment" + suffix]
        if object_name == self.output_objects.value and category == "Fiber":
            return list(self._planar_features())
        if object_name == self.output_objects.value and category == "Number":
            return ["Object_Number"]
        if object_name == self.output_objects.value and category == "Location":
            return ["Center_X", "Center_Y"]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            if object_name == self.output_objects.value and category == "Parent":
                return [self.input_objects.value]
            if object_name == self.input_objects.value and category == "Children":
                return [f"{self.output_objects.value}_Count"]
        if category == "FiberSummary" and (
            object_name == "Image"
            or (self.analysis_mode.value == self.MODE_OBJECTS and object_name == self.input_objects.value)
        ):
            return [key + suffix for key in self.SUMMARY_FEATURES]
        if object_name == "Image" and category == "Count":
            return [self.output_objects.value]
        return []

