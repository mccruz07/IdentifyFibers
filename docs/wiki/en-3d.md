# Calibrate a Z-stack

[PT](pt-3d.md) · [ES](es-3d.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/3d/)

The survey estimates apparent widths. To measure distance in micrometers, look up your acquisition metadata. In the next example each XY pixel is 0.25 µm across, with 0.80 µm between planes.

Open [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) and load only [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). The synthetic volume contains three fibers. Two appear to cross in the XY projection. In the XZ view, you can see that they pass at different depths.

![XY projection, traced paths in XY and an XZ view of the synthetic volume](../../demo/phantom_views.png)

### Convert the calibration once

Check the acquisition metadata for the distance between consecutive planes. In this example, each pixel measures 0.25 µm in X and Y, and the planes are 0.80 µm apart. Divide each dimension by the Y pixel size. For Z, the ratio is **0.80 ÷ 0.25 = 3.2**.

| Where | What to enter or check in this example |
|---|---|
| **NamesAndTypes** | Set **Process as 3D? → Yes**. Under **Relative pixel spacing**, use X = 1, Y = 1 and Z = 3.2. |
| **IdentifyFibers** | Set **Image dimensionality → 3D volume**. Enter `0.25` for **Y pixel size (µm)**. The initial zero indicates missing calibration. |
| `Image.csv` | Check `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` and `Fiber3D_VoxelSizeZ_um`. They should be 0.25, 0.25 and 0.80 µm, respectively. |

Use one channel and time point per volume. **For rectangular pixels**, select **Enter X and Z spacing directly? → Yes** and enter X, Y and Z in µm in both the plugin and the preview. In our tests, CellProfiler 4.2.8 could reverse X and Y when passing relative spacing to a module. Direct spacing affects only this module. Check the calibration of other modules separately.

**Use the same import settings throughout.** In a collagen gel the estimate from the original integers led to 50 paths. The image converted by CellProfiler led to 58. Holding either range fixed produced the same labels on both representations. No individual annotations were available for this gel. Preview and measure using the same pipeline, image reader, channel and intensity processing.

In [QuickStart 3D](../../examples/QuickStart/3D/Preview.cppipe), load only [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif). X = 0.50 µm, Y = 0.25 µm and Z = 0.80 µm. The preview shows one acquired plane and summarizes 78 profiles across the sampled planes. The two fibers lie at different depths. Inclination and axial resolution limit the interpretation of width.

![One acquired plane of the stack. Statistics on the right summarize all sampled planes](../assets/preview3d.png)

### What you should find

In `Fiber3D_demo` with **Sato + Otsu**, path lengths are about **19.25, 20.50 and 23.68 µm**. That example uses fixed widths of 0.6–1.5 µm with a 4 µm minimum length. A new module starts at a minimum length of 3 µm. Review this criterion for your biological question.

Under **3D segmentation source**, try [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) if a visible stretch disappears and [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) if two fibers approach one another or a curve fades. Inspect the planes on either side of the break. The table summarizes the entire stack. The 3D examples export measurements. Add **SaveImages** to save the traced paths. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

For two real type I collagen volumes, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) with the [two external TIFFs](../../demo/gel_sources.json). The calibration is specific to those files.

### Does the bend continue when the signal fades?

Choose a curved fiber with both ends in view and a gap that appears to be real. Open [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) and [Sato + continuity](../../demo/Fiber3D_continuity.cppipe) on the same volume. Replace the demo calibration with your acquisition settings. Change only **3D segmentation source**. Move back and forth in Z. A convincing trace follows the arc between the ends without drifting onto a brighter neighbor.

Follow a single branch through consecutive planes. In **Sato + continuity**, two fragments in the same foreground can now form a single trace before filtering by length. Each tip must point toward the other and have only one eligible partner. The connecting voxels must already be inside the segmented component and show local contrast. The search extends up to the maximum expected width in physical units. Increasing the width also broadens the search, so measure it on isolated fibers first. A nearby bright neighbor or a junction may support a wrong continuation. Compare the same region in Ridge mode and check both sides of each junction.

In **Centerlines**, white marks a voxel visited by at least two accepted paths. **Shared center sites** counts each such voxel once, even if three paths meet there. A single path returning to the same site does not increase the count. An isolated white point may be a crossing. Inspect a string of white points in adjacent slices. If two fibers have collapsed into one path, there may be no white points at all.

**Fiber objects** still assigns each voxel to a single region. The saved skeleton is binary. This display marker does not add objects, drop voxels or change exported measurements. To locate shared coordinates and IDs in a standalone image, use the [comparison tool](../../tools/COMPARE.md).

---

[Compare methods](en-compare.md) · [Regions and masks →](en-masks.md)
