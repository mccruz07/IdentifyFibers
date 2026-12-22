"""CellProfiler adapter for the opt-in volume workflow."""

import numpy as np
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT, COLTYPE_INTEGER
from cellprofiler_core.image import Image
from cellprofiler_core.object import Objects
from cellprofiler_core.setting import ValidationError
from cellprofiler_core.setting.choice import Choice
from cellprofiler_core.setting.text import Float
from .cellprofiler_module import IdentifyFibers as PlanarModule
from .volume_summary import SUMMARY_KEYS, summarize, parent_summaries, table_rows
from .volume import FEATURES, Settings3D, analyze_volume


class IdentifyFibers(PlanarModule):
    # CellProfiler displays the public class docstring. Keep a single guide.
    __doc__ = PlanarModule.__doc__
    variable_revision_number = 16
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
        self.y_um = Float(
            "Y pixel size (µm)",
            0.0,
            minval=0.0,
            doc="Enter the physical Y pixel size in micrometers from the acquisition metadata. Zero means it is missing. In NamesAndTypes set relative spacing to X/Y, 1 and Z/Y using the acquired pixel sizes and Z interval.",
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
            ["Sato + Otsu", "Sato + hysteresis", "Sato + ridge hysteresis", "CellProfiler binary volume"],
            doc="Start with Sato + Otsu. Try Sato + hysteresis if a visible fiber fades. Try Sato + ridge hysteresis for two nearby peaks or a dim bend. Follow each path through Z to check for false connections. CellProfiler binary volume uses a registered mask and creates no enhanced image.",
        )
        self.skeleton_image.doc = (
            "In 2D the binary skeleton includes paths before length filtering. "
            "In 3D it contains the centerlines of accepted objects. "
            "Paths can meet at junctions."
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
        ]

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
            return values, 16
        return setting_values, variable_revision_number

    def visible_settings(self):
        if self.workflow.value != self.VOLUME:
            return [self.workflow] + super().visible_settings()
        fields = [self.workflow, self.input_image, self.analysis_mode]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            fields.append(self.input_objects)
        fields += [self.output_objects, self.y_um, self.vol_seg]
        if self.vol_seg.value != "CellProfiler binary volume":
            fields.extend([self.vol_min, self.vol_max, self.threshold_correction])
        else:
            fields.extend([self.binary_image, self.vol_max])
        fields.extend([self.vol_length, self.show_advanced])
        if self.show_advanced.value:
            fields.extend([self.crossing_max_angle, self.skeleton_image])
            if self.vol_seg.value != "CellProfiler binary volume":
                fields.append(self.enhanced_image)
        return fields

    def _image_outputs(self):
        """Image names produced by run(), including names hidden in the simple UI."""
        if self.workflow.value == self.VOLUME:
            if self.vol_seg.value != "CellProfiler binary volume":
                return [self.skeleton_image, self.enhanced_image]
            return [self.skeleton_image]
        outputs = [self.enhanced_image, self.skeleton_image, self.uncovered_image]
        if self.use_fft.value:
            outputs.extend([self.fft_plot_name, self.fft_report_name])
        return outputs

    def other_providers(self, group):
        # CellProfiler discovers only visible Name settings automatically.
        # Toggling advanced controls must not invalidate downstream SaveImages.
        if not self.enabled or group != self.skeleton_image.group:
            return []
        visible = {s.key() for s in self.visible_settings()}
        return [s.value for s in self._image_outputs() if s.key() not in visible]

    def _validate_names(self):
        if (self.analysis_mode.value == self.MODE_OBJECTS and
                self.input_objects.value == self.output_objects.value):
            raise ValidationError(
                "Use a different name for fiber objects and parent objects.",
                self.output_objects,
            )
        binary = (
            self.vol_seg.value == "CellProfiler binary volume"
            if self.workflow.value == self.VOLUME
            else self.threshold_method.value == "CellProfiler binary image"
        )
        used = {self.input_image.value}
        if binary:
            used.add(self.binary_image.value)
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
        self._validate_names()
        if self.workflow.value == self.VOLUME:
            if not np.isfinite(self.y_um.value) or self.y_um.value <= 0:
                raise ValidationError(
                    "Enter the acquired Y pixel size in micrometres.", self.y_um
                )
            if (
                self.vol_seg.value != "CellProfiler binary volume"
                and self.vol_min.value > self.vol_max.value
            ):
                raise ValidationError(
                    "Maximum width must be at least minimum width.", self.vol_max
                )

        elif self.use_fft.value and not 0 <= self.fft_low.value < self.fft_high.value <= 0.5:
            raise ValidationError("Set the FFT maximum above the minimum, up to 0.5 cycles/pixel.", self.fft_high)

    def _summary_key(self, key):
        # Several module instances may measure the same image and parent set.
        name = self.output_objects.value
        return key if name == "Fibers" else key + "_" + name

    def _spacing_keys(self, pipeline):
        # Preserve existing CSV headers for a single module, including old
        # custom object names. Never replace a preceding volume's calibration.
        if pipeline is not None:
            for module in pipeline.modules():
                if module is self or module.module_num == self.module_num:
                    break
                if (module.module_name == self.module_name and module.enabled
                        and module.workflow.value == self.VOLUME):
                    return tuple(k + "_" + self.output_objects.value for k in self.SPACING)
        return self.SPACING

    def _volume_schema(self, pipeline):
        obj = self.output_objects.value
        schema = [(obj, "Fiber3D", key, COLTYPE_FLOAT) for key in FEATURES]
        schema += [(obj, "Location", "Center_" + axis, COLTYPE_FLOAT) for axis in "XYZ"]
        schema += [
            (obj, "Number", "Object_Number", COLTYPE_INTEGER),
            ("Image", "Count", obj, COLTYPE_INTEGER),
        ]
        schema += [("Image", "Fiber3D", key, COLTYPE_FLOAT) for key in self._spacing_keys(pipeline)]
        schema += [("Image", "FiberSummary", self._summary_key(key), COLTYPE_FLOAT) for key in SUMMARY_KEYS]
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parent = self.input_objects.value
            schema += [
                (obj, "Parent", parent, COLTYPE_INTEGER),
                (parent, "Children", obj + "_Count", COLTYPE_INTEGER),
            ]
            schema += [(parent, "FiberSummary", self._summary_key(key), COLTYPE_FLOAT) for key in SUMMARY_KEYS]
        return schema

    def get_measurement_columns(self, pipeline):
        if self.workflow.value != self.VOLUME:
            return super().get_measurement_columns(pipeline)
        return [(obj, cat + "_" + f, typ) for obj, cat, f, typ in self._volume_schema(pipeline)]

    def get_categories(self, pipeline, object_name):
        if self.workflow.value != self.VOLUME:
            return super().get_categories(pipeline, object_name)
        return sorted(
            {cat for obj, cat, _, _ in self._volume_schema(pipeline) if obj == object_name}
        )

    def get_measurements(self, pipeline, object_name, category):
        if self.workflow.value != self.VOLUME:
            return super().get_measurements(pipeline, object_name, category)
        return [
            f
            for obj, cat, f, _ in self._volume_schema(pipeline)
            if obj == object_name and cat == category
        ]

    def run(self, workspace):
        self._validate_names()
        source = workspace.image_set.get_image(
            self.input_image.value, must_be_grayscale=True
        )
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
        spacing = np.asarray(source.spacing) * self.y_um.value
        binary = None
        if self.vol_seg.value == "CellProfiler binary volume":
            bm = workspace.image_set.get_image(
                self.binary_image.value, must_be_binary=True
            )
            if (
                bm.dimensions != 3
                or bm.pixel_data.shape != source.pixel_data.shape
                or not np.allclose(bm.spacing, source.spacing)
            ):
                raise ValueError(
                    "The binary volume must have the same shape and relative spacing as the input."
                )
            binary = (bm.pixel_data & bm.mask) if bm.has_mask else bm.pixel_data
        parents = None
        if self.analysis_mode.value == self.MODE_OBJECTS:
            parents = workspace.object_set.get_objects(self.input_objects.value)
            if parents.parent_image is not None and (
                parents.parent_image.dimensions != 3
                or not np.allclose(parents.parent_image.spacing, source.spacing)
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
            self.threshold_correction.value,
            self.crossing_max_angle.value,
            hysteresis=self.vol_seg.value == "Sato + hysteresis",
            ridge_hysteresis=self.vol_seg.value == "Sato + ridge hysteresis",
        )
        result = analyze_volume(
            source.pixel_data,
            spacing,
            cfg,
            source.mask if source.has_mask else None,
            parents.segmented if parents is not None else None,
            binary,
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
            Image(result.centers, dimensions=3, parent_image=source),
        )
        m = workspace.measurements
        fibers = result.fibers
        m.add_image_measurement("Count_" + name, len(fibers))
        summary = summarize(fibers)
        for key, value in summary.items():
            m.add_image_measurement("FiberSummary_" + self._summary_key(key), value)
        for key, v in zip(self._spacing_keys(workspace.pipeline), spacing):
            m.add_image_measurement("Fiber3D_" + key, v)
        for key in FEATURES:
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
                m.add_measurement(self.input_objects.value, "FiberSummary_" + self._summary_key(key), values)
        if self.show_window:
            d = workspace.display_data
            d.source = source.pixel_data
            d.labels = result.labels
            d.detection = result.enhanced if binary is None else binary
            d.centers = np.where(result.centers, result.labels, 0)
            d.count = len(fibers)
            d.volume_rows = table_rows(d.count, summary, spacing)

    def display(self, workspace, figure):
        if self.workflow.value != self.VOLUME:
            return super().display(workspace, figure)
        d = workspace.display_data
        figure.set_subplots((3, 2), dimensions=3)
        ax = figure.subplot_imshow_grayscale(0, 0, d.source, title="Input fiber volume")
        figure.subplot_imshow_grayscale(
            1, 0, d.detection, title=self.vol_seg.value, sharexy=ax
        )
        # CellProfiler normally randomizes each label panel independently.
        # Reuse the 2D palette and a fixed scale for every Z plane. Only the
        # lookup table is RGB, avoiding two full-color copies of the stack.
        from matplotlib.colors import ListedColormap
        from .geometry import label_overlay

        palette = ListedColormap(label_overlay(np.arange(d.count + 1)[None, :])[0])
        for column, labels, title in (
            (0, d.labels, f"Fiber objects (n={d.count})"),
            (1, d.centers, "Centerlines"),
        ):
            figure.subplot_imshow(
                column, 1, labels, title=title, sharexy=ax, normalize=False,
                colormap=palette, vmin=0, vmax=max(1, d.count), interpolation="nearest",
            )
        # CellProfiler 4.2.8 removes plain Matplotlib axes on a Z change.
        # Its native grid persists while the user navigates the slices.
        figure.subplot_table(
            2, 0, d.volume_rows, col_labels=["Full volume", "Value", "Unit"], n_rows=2
        )
