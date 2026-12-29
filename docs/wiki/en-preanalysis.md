# Width survey

[PT](pt-preanalysis.md) · [ES](es-preanalysis.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/preanalysis/)

IdentifyFibers estimates apparent widths from profiles across fibers. Check where they were sampled before using one range for a batch.

### Where do the widths come from?

Open [Preview.cppipe](../../examples/QuickStart/2D/Preview.cppipe) with [Field.tif](../../examples/QuickStart/2D/input/Field.tif). **Measurement → EstimateFiberWidths** samples widths without tracing fibers. This step is optional. **IdentifyFibers** already performs the survey when you select automatic setup.

![Three fibers with sampled sites marked by rings and a plot of their apparent widths](../assets/preview2d.png)

Imagine a short line across a fiber. The intensity rises, reaches a peak and falls. The full width at half maximum (FWHM) is the distance between the two positions halfway from the local background to the peak. Optical blur, labeling and bundling affect this measurement.

The 57 rings mark 57 profiles along the same three fibers. Their median width was 7.24 px. The filter range of 1–13 px allows the detector to look for fine detail and broader structures. The plot orders profiles by width. Its vertical axis is the cumulative fraction of profiles. Look at the 50% mark to find the median.

### When should I use the same widths?

If a treatment changes fiber thickness, adapting to each field may change which fibers you detect. Pilot the settings on both groups. Check the thinnest fiber, a bundle and a dim area. Decide on a policy before the final analysis.

| Under **Parameter setup** | When to choose it |
|---|---|
| **Estimate per image** | For exploration. Each cycle starts a fresh survey. Insufficient signal never triggers reuse of another field's estimate. |
| **Estimate from reference** | To transfer the range from a representative field. Supply a separate reference via **NamesAndTypes** in every cycle. Match the dimensionality, sampling and acquisition conditions. The reference uses its own mask. |
| **Fixed widths** | To reuse a range you have checked. You can enter the bounds yourself. |

**To keep an estimate**, run **IdentifyFibers** in **Test Mode** with either estimation option. After a successful estimate, reselect the module and click **Fix last estimate**. It switches to **Fixed widths**. Save a copy of the pipeline. This transfers the full precision bounds and, where applicable, the number of 2D scales. Automatic intensity thresholds still respond to the signal in each region. Revisit **NamesAndTypes** if the reference input is no longer needed.

**EstimateFiberWidths** leaves other modules unchanged. To copy values by hand, choose the same detector and use the unrounded numbers from `Image.csv`. See the [eight practice pipelines](../../examples/QuickStart/README.md).

If too few profiles were found, check `FiberSetup_Fallback` in `Image.csv`. A value of 1 means that the module used the fallback range. Inspect the channel and region before accepting the measurement.

### Survey of a volume with two simulated fibers

Use only the volume below with the 3D preview pipeline. In this file X = 0.50 µm, Y = 0.25 µm and Z = 0.80 µm. Keep direct entry of all three spacings enabled. For your own images, enter the voxel dimensions of your acquisition.

[Preview.cppipe](../../examples/QuickStart/3D/Preview.cppipe) · [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif)

![Survey of a volume with two simulated fibers](../assets/preview3d.png)

---

[Getting started](en-start.md) · [2D segmentation →](en-2d.md)
