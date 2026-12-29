# IdentifyFibers 1.0.1 · Fiber tracing for CellProfiler 4.2.8

This release preserves the image analysis methods of 1.0.1rc12 as a fixed reference. Use it to trace individual paths, measure their apparent width and intensity, and inspect crossings in 2D images or calibrated 3D stacks. No model training, learned weights, online service or MATLAB installation is needed.

### Choose a download

- **IdentifyFibers-1.0.1-Plugin.zip** contains the plugin, installation notes, attribution and a file verifier.
- **IdentifyFibers-1.0.1.zip** includes the plugin, trilingual manual, interactive comparisons, example images, pipelines and tests. Open `docs/index.html` locally for English, Portuguese or Spanish.
- **IdentifyFibers-1.0.1-Validation.zip** contains the frozen development evidence and release checks. The full external image collections are distributed by their original providers.
- **SHA256SUMS.txt** lists the checksums of these three archives.

### Install or update

Extract one of the first two ZIPs. Select `active_plugins` in CellProfiler Preferences under **Plugins Directory** and restart. If you already have a plugins folder, replace **both** `identifyfibers.py` and the complete `identifyfibers_engine` folder. Keep only one version in the active folder. Save a new copy of your pipeline. Settings revision 18 is unchanged.

### Check the measurement before running a batch

Start with Ridge hysteresis for 2D and Sato + ridge hysteresis for 3D. Compare Coherence hysteresis and Oriented tracks on sparse planar filaments. For a Z-stack, confirm the voxel dimensions before interpreting length. Check dim segments and crossings against the original image. Neighboring fibers can remain unresolved even when each pixel has a single label.

The release checks used CellProfiler 4.2.8 on Linux, including a run without `skimage.graph`. Native macOS and Windows confirmation of 1.0.1 is pending. Read `VALIDATION.md` for local checks. Cite the exact software version and the method selected in the pipeline. The repository includes `CITATION.cff`, `LICENSE`, `NOTICE.txt` and `LICENSE_FIRE.txt`.
