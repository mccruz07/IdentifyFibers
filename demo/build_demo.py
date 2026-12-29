"""Build ten CellProfiler 4.2.8 pipelines and the synthetic OME-TIFF.

Run with --output-dir PATH to stage the examples elsewhere. An existing
phantom is kept unless --rebuild-phantom is requested. The Rossen workflow
takes two external collagen stacks, never the synthetic test image.
"""

import argparse
from pathlib import Path
import sys

import numpy as np
from tifffile import imwrite
from cellprofiler_core.preferences import set_headless

set_headless()
from cellprofiler_core.modules.images import Images
from cellprofiler_core.modules.metadata import Metadata
from cellprofiler_core.modules.namesandtypes import NamesAndTypes, ASSIGN_ALL
from cellprofiler_core.modules.groups import Groups
from cellprofiler_core.pipeline import Pipeline
from cellprofiler.modules.exporttospreadsheet import ExportToSpreadsheet
from cellprofiler.modules.saveimages import SaveImages

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "active_plugins"))
from identifyfibers import IdentifyFibers


# Physical pixel sizes are in micrometers, ordered as Z, Y, X.
PHANTOM_SPACING = (0.8, 0.25, 0.25)
ROSSEN_SPACING = (0.2, 0.082, 0.082)
PLANAR_MODES = {
    "demo": "Otsu",
    "hysteresis": "Directional hysteresis",
    "ridge": "Ridge hysteresis",
    "contact": "Ridge + contact check",
    "transverse": "Ridge + transverse support",
}
VOLUME_MODES = {
    "demo": "Sato + Otsu",
    "hysteresis": "Sato + hysteresis",
    "ridge": "Sato + ridge hysteresis",
    "gel_Rossen": "Sato + ridge hysteresis",
    "continuity": "Sato + continuity",
}


def build_phantom(path):
    spacing = np.array(PHANTOM_SPACING)
    shape = (29, 104, 112)
    grid = np.moveaxis(np.indices(shape), 0, -1) * spacing
    segments = [
        ((8, 52, 15), (8, 52, 97)),
        ((20, 14, 56), (20, 91, 56)),
        ((5, 18, 14), (21, 33, 92)),
    ]
    signal = np.zeros(shape)
    for a, b in segments:
        start = np.array(a) * spacing
        delta = np.array(b) * spacing - start
        t = np.clip(((grid - start) @ delta) / (delta @ delta), 0, 1)
        dist = np.linalg.norm(grid - start - t[..., None] * delta, axis=-1)
        signal += np.exp(-0.5 * (dist / 0.48) ** 2)
    rng = np.random.default_rng(112)
    photons = np.clip(120 + signal * 35000 + rng.normal(0, 18, shape), 0, 65535).astype(
        "uint16"
    )
    imwrite(
        path,
        photons,
        ome=True,
        photometric="minisblack",
        compression="zlib",
        metadata={
            "axes": "ZYX",
            "PhysicalSizeZ": PHANTOM_SPACING[0],
            "PhysicalSizeY": PHANTOM_SPACING[1],
            "PhysicalSizeX": PHANTOM_SPACING[2],
            "PhysicalSizeZUnit": "µm",
            "PhysicalSizeYUnit": "µm",
            "PhysicalSizeXUnit": "µm",
        },
    )


def build_pipeline(output_dir, volume, variant):
    """Serialize one workflow, using the original fixture's calibration."""
    gel = variant == "gel_Rossen"
    z, y, x = ROSSEN_SPACING if gel else PHANTOM_SPACING
    p = Pipeline()
    nt = NamesAndTypes()
    nt.process_as_3d.value = volume
    nt.assignment_method.value = ASSIGN_ALL
    nt.single_image_provider.value = "FiberSignal"
    nt.x.value = x / y if volume else 1.0
    nt.y.value = 1.0
    # CP 4.2.8 formats Float.value at six decimal places. Preserve the full
    # Z/Y ratio for the gel stack through the public text representation.
    nt.z.value_text = str(z / y if volume else 1.0)
    mod = IdentifyFibers()
    mod.width_mode.value = "Fixed widths"
    mod.record_setup.value = False
    # Pin even the inactive controls of the archived example pipelines.
    mod.threshold_method.value = PLANAR_MODES["demo"]
    mod.vol_seg.value = VOLUME_MODES["demo"]
    mod.show_window = True
    mod.workflow.value = mod.VOLUME if volume else "2D image"
    mod.use_fft.value = not volume
    mod.input_image.value = "FiberSignal"
    mod.y_um.value = y
    mod.vol_min.value = 0.5 if gel else 0.6
    mod.vol_max.value = 2.0 if gel else 1.5
    mod.vol_length.value = 3.0 if gel else 4.0
    if volume:
        mod.vol_seg.value = VOLUME_MODES[variant]
    else:
        mod.threshold_method.value = PLANAR_MODES[variant]

    exp = ExportToSpreadsheet()
    exp.wants_everything.value = True
    exp.wants_prefix.value = False
    modules = [Images(), Metadata(), nt, Groups(), mod]
    if not volume:
        save = SaveImages()
        save.image_name.value = mod.skeleton_image.value
        save.file_image_name.value = mod.input_image.value
        save.wants_file_name_suffix.value = True
        save.file_name_suffix.value = "_FiberSkeleton"
        save.tiff_compress.value = False
        modules.append(save)
    modules.append(exp)
    for i, m in enumerate(modules, 1):
        m.set_module_num(i)
        p.add_module(m)
    name = f"Fiber{3 if volume else 2}D_{variant}.cppipe"
    with (output_dir / name).open("w", encoding="utf-8", newline="\n") as stream:
        p.dump(stream, save_image_plane_details=False)


def build(output_dir=ROOT, rebuild_phantom=False):
    output_dir.mkdir(parents=True, exist_ok=True)
    phantom = output_dir / "fiber_phantom.ome.tif"
    if rebuild_phantom or not phantom.exists():
        build_phantom(phantom)
    for volume, modes in ((False, PLANAR_MODES), (True, VOLUME_MODES)):
        for variant in modes:
            build_pipeline(output_dir, volume, variant)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    parser.add_argument("--rebuild-phantom", action="store_true")
    options = parser.parse_args()
    build(options.output_dir, options.rebuild_phantom)
