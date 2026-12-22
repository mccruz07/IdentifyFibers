# 3D calibration

[Overview](en-home.md)　/　[Português](pt-3d.md) · [Español](es-3d.md) · **English**

Open [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) and load only [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). The synthetic volume contains three fibers. Two appear to cross in the XY projection. In the XZ view, you can see that they pass at different depths.

![XY projection, traced paths in XY and an XZ view of the synthetic volume](../../demo/phantom_views.png)

### Convert the calibration once

Check the acquisition metadata for the distance between consecutive planes. In this example, each pixel measures 0.25 µm in X and Y, and the planes are 0.80 µm apart. Divide each dimension by the Y pixel size. For Z, the ratio is **0.80 ÷ 0.25 = 3.2**.

| Where | What to enter or check in this example |
|---|---|
| **NamesAndTypes** | Set **Process as 3D? → Yes**. Under **Relative pixel spacing**, use X = 1, Y = 1 and Z = 3.2. |
| **IdentifyFibers** | Set **Image dimensionality → 3D volume**. Enter `0.25` for **Y pixel size (µm)**. The initial zero indicates missing calibration. |
| `Image.csv` | Check `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` and `Fiber3D_VoxelSizeZ_um`. They should be 0.25, 0.25 and 0.80 µm, respectively. |

Use one channel and one time point per volume. If X and Y differ, calculate X/Y instead of assuming 1. Incorrect spacing can change both the path the software follows and the length it calculates.

### What you should find

In the **Sato + Otsu** example, the path lengths are approximately **19.25, 20.50 and 23.68 µm**. The pipeline uses widths of 0.6–1.5 µm and a minimum length of 4 µm. A new module starts with widths of 0.5–2 µm and a minimum length of 3 µm. For your sample, choose settings that retain the smallest structures you want to measure.

Under **3D segmentation source**, try [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) if a visible stretch disappears and [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) if two fibers approach one another or a curve fades. Inspect the planes on either side of the break. The table summarizes the entire stack. The 3D examples export measurements. Add **SaveImages** to save the traced paths. [How to cite the hysteresis modes](en-cite.md).

For two real type I collagen volumes, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) with the [two external TIFFs](../../demo/gel_sources.json). The calibration is specific to those files.

[Compare methods](en-compare.md) · [Overview](en-home.md) · [Regions and masks](en-masks.md)
