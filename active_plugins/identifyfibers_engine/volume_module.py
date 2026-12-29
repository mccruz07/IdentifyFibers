"""CellProfiler adapter for the opt-in volume workflow."""

import numpy as np
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT, COLTYPE_INTEGER
from cellprofiler_core.image import Image
from cellprofiler_core.object import Objects
from cellprofiler_core.setting import Binary, ValidationError
from cellprofiler_core.setting.choice import Choice
from cellprofiler_core.setting.text import Float
from .cellprofiler_module import IdentifyFibers as PlanarModule
from .probability11 import PROBABILITY, external_foreground
from . import options11, setup20
from .sampling20 import _relative_spacing, grayscale
from . import sampling20
from .volume_summary import SUMMARY_KEYS, summarize, parent_summaries, table_rows
from .volume import FEATURES, Settings3D, analyze_volume


def _display_paths(fibers, shape):
    """Color by trace ID. Reserve one display-only value for shared sites.

    This array never backs the output Objects or the binary skeleton.
    Repeated visits within a single path count once. A third visitor
    cannot count a previously shared voxel again.
    """
    canvas = np.zeros(shape, dtype=np.int32)
    marker = len(fibers) + 1
    shared = 0
    for index, fiber in enumerate(fibers, 1):
        path = fiber["path"]
        where = tuple(path.T)
        previous = canvas[where]
        fresh = (previous != 0) & (previous != marker)
        if fresh.any():
            coords = np.ravel_multi_index(tuple(path[fresh].T), shape)
            shared += np.unique(coords).size
        canvas[where] = np.where(previous != 0, marker, index)
    return canvas, shared


class IdentifyFibers(PlanarModule):
    # CellProfiler displays the public class docstring. Keep a single guide.
    __doc__ = PlanarModule.__doc__
    variable_revision_number = 19
    VOLUME = "3D volume"
    # Literal choice and position in the revision-15 serialized schema.
    _VOLUME_REV15 = "3D volume (test candidate)"
    _WORKFLOW_INDEX_REV15 = 30
    VOLUME_DEFAULTS = ("2D image", "0.0", "0.5", "2.0", "3.0", "Sato + Otsu")
    SPACING = ("VoxelSizeZ_um", "VoxelSizeY_um", "VoxelSizeX_um")

    def create_settings(self):
        super().create_settings()
        self.workflow = Choice(
            "Image dimensionality",
            ["2D image", self.VOLUME],
            doc="Choose 2D image for one plane or a projection. For a grayscale Z-stack, enable Process as 3D in NamesAndTypes, then choose 3D volume here.",
        )
        self.vol_min = Float(
            "Minimum expected width (µm)",
            0.5,
            minval=0.001,
            doc="Lower this value to include finer fibers and possibly noise. Raise it to reduce the influence of fine features. Use the apparent width of an isolated fiber in micrometers.",
        )
        self.vol_max = Float(
            "Maximum expected width (µm)",
            2.0,
            minval=0.001,
            doc="Larger widths favor broader structures and can merge neighbors. Smaller widths can miss thick fibers. This value also affects the direction estimate at junctions, including when you supply a binary volume.",
        )
        self.vol_length = Float(
            "Minimum traced length (µm)",
            3.0,
            minval=0.0,
            doc="Increase to remove short fragments. Decrease to keep short biological branches. This cutoff applies after tracing.",
        )
        self.vol_seg = Choice(
            "3D segmentation source",
            ["Sato + ridge hysteresis", "Sato + continuity", "Sato + Otsu", "Sato + hysteresis", "CellProfiler binary volume", PROBABILITY],
            doc="Start with Sato + ridge hysteresis for nearby peaks. Try continuity if a bend breaks. Check faint links on consecutive planes. Otsu uses one threshold. Hysteresis admits dimmer voxels connected to strong signal. Binary and probability inputs bypass enhancement and width estimation.",
        )
        self.refine_junctions = Binary(
            "Reassess four-arm junctions?", False,
            doc="Test alternative pairings at isolated four-arm contacts. Turn on when a trace switches fibers at a crossing. Check both arms against the input. Fiber_JunctionRefined marks reassigned paths. A projection cannot establish which fiber is on top.",
        )
        self.bridge_gaps = Binary(
            "Link tips across weak signal?", False,
            doc="Turn on to test aligned tips in separate regions for a faint continuation. Inspect the original image before accepting a link. Fiber_InferredLength reports the length attributed to the connector in pixels. The original intensities and foreground mask are preserved.",
        )
        self.protect_valleys = Binary(
            "Separate parallel ridges with a valley?", False,
            doc="Try this when two parallel fibers form one region. Look for two bright peaks and a sustained darker interval across the pair. Compare an isolated thick fiber. A dark stripe within a single fiber can also produce two peaks.",
        )
        self.depth_correction = Binary(
            "Compensate for contrast loss with depth?", False,
            doc="Use only when signal fades systematically along Z. Compare deep and shallow planes for false tracks. Biological changes in brightness can mimic attenuation. Fiber3D_DepthLogSlopePerUm and Fiber3D_DepthBackgroundRange report the log slope per µm and background shift per parent. Intensities use original voxels.",
        )
        options11.create(self)
        setup20.create(self)
        sampling20.add_calibration(self)
        self.skeleton_image.doc = (
            "The binary skeleton includes paths before 2D length filtering. "
            "In 3D it shows accepted centerlines. White centers in the 3D preview "
            "mark shared sites. Follow both paths above and below a contact. Bundles "
            "can remain unresolved even without white sites. Every labeled voxel "
            "has one owner."
        )

    def volumetric(self):
        return True

    def settings(self):
        return super().settings() + [
            self.workflow,
            self.y_um,
            self.vol_min,
            self.vol_max,
            self.vol_length,
            self.vol_seg,
            self.refine_junctions,
            self.bridge_gaps,
            self.protect_valleys,
            self.depth_correction,
        ] + options11.settings(self) + setup20.settings(self) + sampling20.calibration_settings(self)

    def upgrade_settings(self, setting_values, variable_revision_number, module_name):
        if variable_revision_number <= 14:
            setting_values, variable_revision_number = super().upgrade_settings(
                setting_values, variable_revision_number, module_name
            )
            if variable_revision_number == 14:
                setting_values = list(setting_values) + list(self.VOLUME_DEFAULTS)
                variable_revision_number = 15
        if variable_revision_number == 15:
            # Only the dimensionality choice changed. A user-supplied image
            # name may contain the same text. Do not mutate the saved list.
            values = list(setting_values)
            index = self._WORKFLOW_INDEX_REV15
            if len(values) != index + len(self.VOLUME_DEFAULTS):
                raise ValueError("Incomplete or invalid IdentifyFibers revision 15 settings.")
            if values[index] == self._VOLUME_REV15:
                values[index] = self.VOLUME
            setting_values, variable_revision_number = values, 16
        if variable_revision_number == 16:
            # Append only. No earlier pipeline opts in to a changed analysis.
            if len(setting_values) != 36:
                raise ValueError("Incomplete or invalid IdentifyFibers revision 16 settings.")
            setting_values, variable_revision_number = list(setting_values) + ["No"] * 4, 17
        if variable_revision_number == 17:
            if len(setting_values) != 40:
                raise ValueError("Incomplete or invalid IdentifyFibers revision 17 settings.")
            setting_values = list(setting_values) + list(options11.DEFAULTS)
            variable_revision_number = 18
        if variable_revision_number == 18:
            if len(setting_values) != 47:
                raise ValueError("Incomplete or invalid IdentifyFibers revision 18 settings.")
            return list(setting_values) + list(setup20.MIGRATION), 19
        return setting_values, variable_revision_number

    def _planar_controls(self):
        if self.threshold_method.value in ("CellProfiler binary image", PROBABILITY, "Oriented tracks"):
            return {}
        options = {"refine_junctions": self.refine_junctions, "bridge_gaps": self.bridge_gaps}
        if self.threshold_method.value in ("Ridge hysteresis", "Ridge + contact check"):
            options["protect_valleys"] = self.protect_valleys
        return options

    def _planar_options(self):
        return {name: True for name, field in self._planar_controls().items() if field.value}

    def _depth_available(self):
        return self.vol_seg.value in ("Sato + ridge hysteresis", "Sato + continuity")

    def _depth_enabled(self):
        return self._depth_available() and self.depth_correction.value

    def _volume_features(self):
        return tuple(FEATURES) + (("DepthLogSlopePerUm", "DepthBackgroundRange") if self._depth_enabled() else ())

    def visible_settings(self):
        if self.workflow.value != self.VOLUME:
            fields = [self.workflow] + super().visible_settings()
            fields.extend(field for field in self._planar_controls().values()
                          if self.show_advanced.value or field.value)
            return setup20.visible(self, fields + options11.visible(self))
        fields = [self.workflow, self.input_image, self.analysis_mode]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            fields.append(self.input_objects)
        fields += [self.output_objects] + sampling20.calibration_controls(self) + [self.vol_seg]
        if self.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY):
            fields.extend([self.vol_min, self.vol_max, self.threshold_correction])
        else:
            if self.vol_seg.value == PROBABILITY:
                fields.extend([self.probability_image, self.probability_cutoff, self.vol_max])
            else:
                fields.extend([self.binary_image, self.vol_max])
        fields.extend([self.vol_length, self.show_advanced])
        if self.show_advanced.value:
            fields.extend([self.crossing_max_angle, self.skeleton_image])
            if self.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY):
                fields.append(self.enhanced_image)
        if self._depth_available() and (self.show_advanced.value or self.depth_correction.value):
            fields.append(self.depth_correction)
        return setup20.visible(self, fields + options11.visible(self))

    def on_setting_changed(self, setting, pipeline):
        self._width_preview = None
        super().on_setting_changed(setting, pipeline)

    def _apply_width_estimate(self):
        setup20.apply_widths(self)

    def _image_outputs(self):
        """Image names produced by run(), including names hidden in the simple UI."""
        if self.workflow.value == self.VOLUME:
            if self.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY):
                return [self.skeleton_image, self.enhanced_image]
            return [self.skeleton_image]
        outputs = [self.enhanced_image, self.skeleton_image, self.uncovered_image]
        if self.use_fft.value:
            outputs.extend([self.fft_plot_name, self.fft_report_name])
        return outputs + options11.images(self)

    def other_providers(self, group):
        # CellProfiler discovers only visible Name settings automatically.
        # Toggling advanced controls must not invalidate downstream SaveImages.
        if not self.enabled or group != self.skeleton_image.group:
            return []
        visible = {s.key() for s in self.visible_settings()}
        return [s.value for s in self._image_outputs() if s.key() not in visible]

    def _validate_names(self, pipeline):
        if (self.analysis_mode.value == self.MODE_OBJECTS and
                self.input_objects.value == self.output_objects.value):
            raise ValidationError(
                "Use a different name for fiber objects and parent objects.",
                self.output_objects,
            )
        binary = (
            self.vol_seg.value == "CellProfiler binary volume"
            if self.workflow.value == self.VOLUME
            else self.threshold_method.value in ("CellProfiler binary image", PROBABILITY)
        )
        used = {self.input_image.value}
        if setup20.using_reference(self):
            used.add(self.width_reference.value)
        if options11.probability(self):
            used.add(self.probability_image.value)
        elif binary:
            used.add(self.binary_image.value)
        if pipeline is not None:
            # Include channels from unrelated modules. CellProfiler would
            # otherwise replace an existing image silently in ImageSet.add.
            if hasattr(pipeline, "get_provider_dictionary"):
                used.update(pipeline.get_provider_dictionary(self.skeleton_image.group, self))
            for other in pipeline.modules():
                if other.module_name != self.module_name or other.module_num >= self.module_num:
                    continue
                if other.output_objects.value == self.output_objects.value:
                    raise ValidationError(
                        "Give each IdentifyFibers module a distinct output object name.",
                        self.output_objects,
                    )
                used.update(s.value for s in other._image_outputs())
            if hasattr(pipeline, "get_provider_dictionary"):
                objects = pipeline.get_provider_dictionary(self.output_objects.group, self)
                if self.output_objects.value in objects:
                    raise ValidationError(
                        f"Object name '{self.output_objects.value}' is already in use. "
                        "Choose a different name for the fiber objects.", self.output_objects,
                    )
        visible = {s.key() for s in self.visible_settings()}
        for output in self._image_outputs():
            if output.value in used:
                raise ValidationError(
                    f"Image name '{output.value}' is already in use. "
                    "Choose distinct input and output names. Show advanced settings "
                    "to edit all output image names.",
                    output if output.key() in visible else self.show_advanced,
                )
            used.add(output.value)

    def validate_module(self, pipeline):
        super().validate_module(pipeline)
        self._validate_names(pipeline)
        options11.validate(self)
        setup20.validate(self)
        estimating = setup20.estimating(self)
        if self.workflow.value == self.VOLUME:
            sampling20.validate_direct(self)
            if not np.isfinite(self.y_um.value) or self.y_um.value <= 0:
                raise ValidationError(
                    "Enter the acquired Y pixel size in micrometres.", self.y_um
                )
            if (
                self.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY)
                and not estimating and self.vol_min.value > self.vol_max.value
            ):
                raise ValidationError(
                    "Maximum width must be at least minimum width.", self.vol_max
                )

            numeric = [self.vol_max, self.vol_length, self.crossing_max_angle]
            if self.vol_seg.value not in ("CellProfiler binary volume", PROBABILITY):
                numeric.extend([self.vol_min, self.threshold_correction])
        else:
            numeric = [self.min_width, self.max_width, self.minimum_length,
                       self.boundary_direction_weight, self.crossing_max_angle, self.neighbor_radius]
            if not estimating and self.min_width.value > self.max_width.value:
                raise ValidationError(
                    "Maximum width must be at least minimum width.", self.max_width
                )
            if self.threshold_method.value in self._automatic_methods:
                numeric.append(self.threshold_correction)
                if not 0 <= self.threshold_lower.value <= self.threshold_upper.value <= 1:
                    raise ValidationError(
                        "Show advanced settings and use ordered threshold bounds between 0 and 1.",
                        self.threshold_upper if self.show_advanced.value else self.show_advanced,
                    )
            elif self.threshold_method.value == "Manual":
                numeric.append(self.threshold_value)
            elif self.threshold_method.value == "Percentile":
                numeric.append(self.threshold_percentile)
            if self.use_fft.value and not 0 <= self.fft_low.value < self.fft_high.value <= 0.5:
                raise ValidationError("Set the FFT maximum above the minimum, up to 0.5 cycles/pixel.", self.fft_high)
        visible = {setting.key() for setting in self.visible_settings()}
        inactive = {s.key() for s in (self.min_width, self.max_width, self.vol_min, self.vol_max)}
        for setting in numeric:
            if estimating and setting.key() in inactive:
                continue
            if not np.isfinite(setting.value):
                raise ValidationError(
                    f"Enter a finite number for {setting.text}.",
                    setting if setting.key() in visible else self.show_advanced,
                )

    def _volume_suffix(self, pipeline):
        # Preserve custom 3D names even if this is the only module.
        name = self.output_objects.value
        return self._instance_suffix(pipeline) if name == "Fibers" else "_" + name

    def _spacing_keys(self, pipeline):
        # Preserve existing CSV headers for a single module, including old
        # custom object names. Never replace a preceding volume's calibration.
        if pipeline is not None:
            for module in pipeline.modules(exclude_disabled=False):
                if module is self or module.module_num == self.module_num:
                    break
                if (module.module_name == self.module_name
                        and module.workflow.value == self.VOLUME):
                    return tuple(k + "_" + self.output_objects.value for k in self.SPACING)
        return self.SPACING

    def _volume_schema(self, pipeline):
        obj = self.output_objects.value
        suffix = self._volume_suffix(pipeline)
        schema = [(obj, "Fiber3D", key, COLTYPE_FLOAT) for key in self._volume_features()]
        schema += [(obj, "Location", "Center_" + axis, COLTYPE_FLOAT) for axis in "XYZ"]
        schema += [
            (obj, "Number", "Object_Number", COLTYPE_INTEGER),
            ("Image", "Count", obj, COLTYPE_INTEGER),
        ]
        schema += [("Image", "Fiber3D", key, COLTYPE_FLOAT) for key in self._spacing_keys(pipeline)]
        schema += [("Image", "FiberSummary", key + suffix, COLTYPE_FLOAT) for key in SUMMARY_KEYS]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parent = self.input_objects.value
            schema += [
                (obj, "Parent", parent, COLTYPE_INTEGER),
                (parent, "Children", obj + "_Count", COLTYPE_INTEGER),
            ]
            schema += [(parent, "FiberSummary", key + suffix, COLTYPE_FLOAT) for key in SUMMARY_KEYS]
        return schema + options11.schema(self, pipeline)

    def get_measurement_columns(self, pipeline):
        if self.workflow.value != self.VOLUME:
            return super().get_measurement_columns(pipeline) + [
                (obj, cat + "_" + f, typ) for obj, cat, f, typ in options11.schema(self, pipeline)
            ]
        return [(obj, cat + "_" + f, typ) for obj, cat, f, typ in self._volume_schema(pipeline)]

    def get_categories(self, pipeline, object_name):
        if self.workflow.value != self.VOLUME:
            categories = super().get_categories(pipeline, object_name)
            return categories + sorted({cat for obj, cat, _, _ in options11.schema(self, pipeline)
                                        if obj == object_name and cat not in categories})
        return sorted(
            {cat for obj, cat, _, _ in self._volume_schema(pipeline) if obj == object_name}
        )

    def get_measurements(self, pipeline, object_name, category):
        if self.workflow.value != self.VOLUME:
            original = super().get_measurements(pipeline, object_name, category)
            return original + [f for obj, cat, f, _ in options11.schema(self, pipeline)
                               if obj == object_name and cat == category and f not in original]
        return [
            f
            for obj, cat, f, _ in self._volume_schema(pipeline)
            if obj == object_name and cat == category
        ]

    def run(self, workspace):
        from .testcache11 import test_mode_cache
        self._width_preview = None
        setup20.begin_step(self, workspace)
        with test_mode_cache(self, workspace):
            return self._run_once(workspace)

    def _run_once(self, workspace):
        self._validate_names(workspace.pipeline)
        if options11.probability(self):
            source = workspace.image_set.get_image(self.input_image.value)
            if source.pixel_data.ndim != source.dimensions or source.pixel_data.dtype.kind not in "fiu":
                raise ValueError("Use one grayscale intensity channel as the original signal, separate from the probability map.")
        elif setup20.estimating(self):
            source = grayscale(workspace, self.input_image.value)
        else:
            source = workspace.image_set.get_image(self.input_image.value, must_be_grayscale=True)
        if self.workflow.value != self.VOLUME:
            if source.dimensions != 2:
                raise ValueError("Select 3D volume in IdentifyFibers for this stack.")
            return super().run(workspace)
        if source.dimensions != 3 or source.pixel_data.ndim != 3:
            raise ValueError(
                "Select Process as 3D in NamesAndTypes and load a grayscale Z-stack."
            )
        if not np.isfinite(self.y_um.value) or self.y_um.value <= 0:
            raise ValueError("Set the physical size of one Y pixel in micrometres.")
        relative = _relative_spacing(source)
        spacing = sampling20.physical_spacing(self, relative)
        analysis_mask = source.mask if source.has_mask else None
        if analysis_mask is not None and analysis_mask.shape != source.pixel_data.shape:
            raise ValueError("The input mask must match the volume shape.")
        binary = None
        if self.vol_seg.value == "CellProfiler binary volume":
            bm = workspace.image_set.get_image(
                self.binary_image.value, must_be_binary=True
            )
            if (
                bm.dimensions != 3
                or bm.pixel_data.shape != source.pixel_data.shape
                or not np.allclose(_relative_spacing(bm), relative, atol=0.)
            ):
                raise ValueError(
                    "The binary volume must have the same shape and relative spacing as the input."
                )
            # An excluded voxel can clip a path; keep the valid domain
            # separate from ordinary background in a binary segmentation.
            binary = bm.pixel_data
            if bm.has_mask:
                domain = bm.mask
                if domain.shape != binary.shape:
                    raise ValueError("The binary mask must match the volume shape.")
                analysis_mask = domain if analysis_mask is None else analysis_mask & domain
        elif self.vol_seg.value == PROBABILITY:
            binary, analysis_mask = external_foreground(self, workspace, source, analysis_mask, _relative_spacing)
        parents = None
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parents = workspace.object_set.get_objects(self.input_objects.value)
            if parents.parent_image is not None and (
                parents.parent_image.dimensions != 3
                or not np.allclose(_relative_spacing(parents.parent_image), relative, atol=0.)
            ):
                raise ValueError(
                    "Parent objects and input volume must use the same voxel spacing."
                )
            if parents.overlapping():
                raise ValueError(
                    "3D parent objects must have exclusive voxel ownership."
                )
        cfg = Settings3D(
            self.vol_min.value if binary is None else self.vol_max.value,
            self.vol_max.value,
            self.vol_length.value,
            self.threshold_correction.value if binary is None else 1.0,
            self.crossing_max_angle.value,
            hysteresis=self.vol_seg.value == "Sato + hysteresis",
            ridge_hysteresis=self.vol_seg.value in ("Sato + ridge hysteresis", "Sato + continuity"),
            continuity=self.vol_seg.value == "Sato + continuity",
            depth_correction=self._depth_enabled(),
        )
        run_setup = setup20.prepare(
            self, workspace, source, analysis_mask,
            parents.segmented if parents is not None else None, spacing, cfg,
        )
        if run_setup is not None:
            cfg = run_setup.cfg
        result = analyze_volume(
            source.pixel_data,
            spacing,
            cfg,
            analysis_mask,
            parents.segmented if parents is not None else None,
            binary,
            cut_log=run_setup.cuts if run_setup is not None else None,
        )
        obj = Objects()
        obj.segmented = result.labels
        obj.parent_image = source
        name = self.output_objects.value
        workspace.object_set.add_objects(obj, name)
        if binary is None:
            workspace.image_set.add(
                self.enhanced_image.value,
                Image(result.enhanced, dimensions=3, parent_image=source),
            )
        workspace.image_set.add(
            self.skeleton_image.value,
            Image(result.centers, dimensions=3, parent_image=source,
                  mask=analysis_mask if self.vol_seg.value == PROBABILITY else None),
        )
        m = workspace.measurements
        fibers = result.fibers
        m.add_image_measurement("Count_" + name, len(fibers))
        summary = summarize(fibers)
        suffix = self._volume_suffix(workspace.pipeline)
        for key, value in summary.items():
            m.add_image_measurement("FiberSummary_" + key + suffix, value)
        for key, v in zip(self._spacing_keys(workspace.pipeline), spacing):
            m.add_image_measurement("Fiber3D_" + key, v)
        for key in self._volume_features():
            m.add_measurement(
                name, "Fiber3D_" + key, np.asarray([f[key] for f in fibers], float)
            )
        for i, axis in enumerate("ZYX"):
            m.add_measurement(
                name,
                "Location_Center_" + axis,
                np.asarray([f["centroid"][i] for f in fibers], float),
            )
        m.add_measurement(
            name, "Number_Object_Number", np.arange(1, len(fibers) + 1, dtype=int)
        )
        if parents is not None:
            ids = np.array([f["parent"] for f in fibers], dtype=int)
            m.add_measurement(name, "Parent_" + self.input_objects.value, ids)
            m.add_measurement(
                self.input_objects.value,
                "Children_" + name + "_Count",
                np.bincount(ids, minlength=parents.count + 1)[1:],
            )
            for key, values in parent_summaries(fibers, parents.count).items():
                m.add_measurement(self.input_objects.value, "FiberSummary_" + key + suffix, values)
        options11.record(self, workspace, result, analysis_mask,
                         parents.segmented if parents is not None else None, spacing, signal=source.pixel_data)
        if self.show_window:
            d = workspace.display_data
            d.source = source.pixel_data
            d.labels = result.labels
            d.detection = result.enhanced if binary is None else binary
            if binary is not None and analysis_mask is not None:
                d.detection = binary & analysis_mask
            d.centers, shared = _display_paths(fibers, result.labels.shape)
            d.shared_sites = shared
            d.count = len(fibers)
            d.volume_rows = table_rows(d.count, summary, spacing)
            review = sum(f["ComponentPathCount"] > 1 for f in fibers)
            d.volume_rows.append(["Paths sharing a component", str(review), "objects"])
            pairs = sum(int(f["RejoiningPathCount"]) for f in fibers) // 2
            d.volume_rows.append(["Rejoining paths to review", str(pairs), "pairs"])
            d.volume_rows.append(["Shared center sites", str(shared), "voxels"])

        setup20.record(self, workspace, run_setup, suffix)

    def display(self, workspace, figure):
        if self.workflow.value != self.VOLUME:
            return super().display(workspace, figure)
        d = workspace.display_data
        figure.set_subplots((3, 2), dimensions=3)
        ax = figure.subplot_imshow_grayscale(0, 0, d.source, title="Input fiber volume")
        figure.subplot_imshow_grayscale(
            1, 0, d.detection, title=self.vol_seg.value + (" · depth check" if self._depth_enabled() else ""), sharexy=ax
        )
        # CellProfiler normally randomizes each label panel independently.
        # Reuse the 2D palette and a fixed scale for every Z plane. Only the
        # lookup table is RGB, avoiding two full-color copies of the stack.
        from matplotlib.colors import ListedColormap
        from .geometry import label_overlay

        colors = label_overlay(np.arange(d.count + 1)[None, :])[0]
        limit = d.count
        center_title = "Centerlines"
        if getattr(d, "shared_sites", 0):
            colors = np.vstack([colors, np.ones((1, 3), colors.dtype)])
            limit += 1
            center_title = "Centerlines (white = shared)"
        palette = ListedColormap(colors)
        for column, labels, title in (
            (0, d.labels, f"Fiber objects (n={d.count})"),
            (1, d.centers, center_title),
        ):
            figure.subplot_imshow(
                column, 1, labels, title=title, sharexy=ax, normalize=False,
                colormap=palette, vmin=0, vmax=max(1, limit), interpolation="nearest",
            )
        # CellProfiler 4.2.8 removes plain Matplotlib axes on a Z change.
        # Its native grid persists while the user navigates the slices.
        figure.subplot_table(
            2, 0, d.volume_rows, col_labels=["Full volume", "Value", "Unit"], n_rows=2
        )
