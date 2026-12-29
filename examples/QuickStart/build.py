"""Rebuild the two native calibration examples. Requires CellProfiler in development only."""
from pathlib import Path
import sys

import numpy as np
from tifffile import imwrite
from cellprofiler_core.preferences import set_headless, set_plugin_directory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
set_headless()
set_plugin_directory(str(ROOT / "active_plugins"), globally=False)
sys.path.insert(0, str(ROOT / "active_plugins"))
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.modules.namesandtypes import ASSIGN_RULES, ASSIGN_ALL, NamesAndTypes
from cellprofiler_core.modules.images import Images
from cellprofiler_core.modules.metadata import Metadata
from cellprofiler_core.modules.groups import Groups
from cellprofiler.modules.exporttospreadsheet import ExportToSpreadsheet
from cellprofiler.modules.saveimages import SaveImages
from estimatefiberwidths import EstimateFiberWidths
from identifyfibers import IdentifyFibers
from identifyfibers_engine.preanalysis import survey_widths, proposed_settings
from identifyfibers_engine.volume import Settings3D
from identifyfibers_engine.core import FiberSettings

PITCH = (.80, .25, .50)  # acquired distances Z, Y and X in micrometers


def phantom(vol, reference):
    """Two parallel tubular profiles with rounded ends, wider in the target."""
    if vol:
        z, y, x = np.ogrid[:23, :112, :112]
        sigma = .45 if reference else 1.20
        terms = []
        for zz, yy, amplitude in [(6, 30, 1.), (16, 83, .65)]:
            r2 = ((z-zz)*PITCH[0])**2 + ((y-yy)*PITCH[1])**2
            r2 = r2 + (np.maximum(0, abs(x-55)-41)*PITCH[2])**2
            terms.append(amplitude * np.exp(-r2/(2*sigma**2)))
    else:
        y, x = np.ogrid[:156, :264]
        sigma = 1.6 if reference else 3.0
        terms = []
        for yy, amplitude in [(32, 1.), (77, .80), (122, .55)]:
            r2 = (y-yy-8*np.sin(x/47))**2 + np.maximum(0, abs(x-131)-104)**2
            terms.append(amplitude * np.exp(-r2/(2*sigma**2)))
    return np.rint(62000 * np.maximum.reduce(terms)).astype(np.uint16)


def write_image(folder, image, name):
    folder.mkdir(exist_ok=True, parents=True)
    if image.ndim == 3:
        meta = {"axes": "ZYX"}
        for axis, value in zip("ZYX", PITCH):
            meta["PhysicalSize" + axis] = value
            meta["PhysicalSize" + axis + "Unit"] = "µm"
        imwrite(folder/(name + ".ome.tif"), image, photometric="minisblack", ome=True, metadata=meta)
    else:
        imwrite(folder/(name + ".tif"), image, photometric="minisblack", metadata=None)


def build(folder):
    for vol in (False, True):
        directory = folder / ("3D" if vol else "2D")
        field = phantom(vol, False)
        write_image(directory/"input", field, "Field")
        write_image(directory/"reference", phantom(vol, True), "Standard")
        cfg = Settings3D() if vol else FiberSettings(threshold_method="ridge hysteresis")
        spacing = PITCH if vol else None
        survey = survey_widths(field.astype(np.float32)/65535, spacing=spacing)
        if not survey.supported:
            raise ValueError(survey.reason)
        actual = proposed_settings(survey, cfg, spacing)
        for name in ("Run", "Preview", "Reference", "Fixed"):
            pipeline = Pipeline()
            nt = NamesAndTypes()
            nt.process_as_3d.value = vol
            if vol:
                nt.x.value = PITCH[2]/PITCH[1]
                nt.y.value = 1.
                nt.z.value = PITCH[0]/PITCH[1]
            mod = EstimateFiberWidths() if name == "Preview" else IdentifyFibers()
            mod.show_window = True
            mod.input_image.value = "FiberSignal"
            if vol:
                mod.workflow.value = mod.VOLUME
                mod.manual_spacing.value = True
                mod.z_um.value, mod.y_um.value, mod.x_um.value = PITCH
            if name == "Reference":
                nt.assignment_method.value = ASSIGN_RULES
                nt.add_assignment()
                for entry, key, channel in zip(nt.assignments, ("Field", "Standard"),
                                               ("FiberSignal", "ReferenceSignal")):
                    entry.rule_filter.value = 'and (file does contain "' + key + '")'
                    entry.image_name.value = channel
                mod.width_mode.value = "Estimate from reference"
                mod.width_reference.value = "ReferenceSignal"
            else:
                nt.assignment_method.value = ASSIGN_ALL
                nt.single_image_provider.value = "FiberSignal"
            if name == "Fixed":
                mod.width_mode.value = "Fixed widths"
                if vol:
                    mod.vol_min.value, mod.vol_max.value = repr(actual.width_min), repr(actual.width_max)
                else:
                    mod.min_width.value, mod.max_width.value = repr(actual.min_width), repr(actual.max_width)
                    mod.num_scales.value = actual.num_scales
            modules = [Images(), Metadata(), nt, Groups(), mod]
            if not vol and name != "Preview":
                save = SaveImages()
                save.image_name.value = mod.skeleton_image.value
                save.file_image_name.value = mod.input_image.value
                save.wants_file_name_suffix.value = True
                save.file_name_suffix.value = "_FiberSkeleton"
                save.tiff_compress.value = False
                modules.append(save)
            exp = ExportToSpreadsheet()
            exp.wants_everything.value = True
            exp.wants_prefix.value = False
            modules.append(exp)
            for i, module in enumerate(modules, 1):
                module.set_module_num(i)
                pipeline.add_module(module)
            with (directory/(name+".cppipe")).open("w", encoding="utf8", newline="\n") as out:
                pipeline.dump(out, save_image_plane_details=False)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
