# Regions and masks

[Overview](en-home.md)　/　[Português](pt-masks.md) · [Español](es-masks.md) · **English**

**I want to measure fibers in each tissue region.** Under **Analyze fibers in**, choose **Within objects**. In **Select parent objects**, choose the objects that define the regions. These objects must come from an earlier step in the pipeline and cannot overlap. A fiber that crosses two regions can contribute a segment to each. To follow it across the field, use **Entire image**.

**I already have a binary mask.** Keep the grayscale image as the input for intensity measurements and select the mask in the separate field. Check that the images are aligned and have the same dimensions.

| Mode | How the plugin uses the mask |
|---|---|
| **CellProfiler binary image** in 2D | The mask defines the foreground. Closing and area filtering still apply. To avoid both changes, set the closing radius to 0 and the minimum area to 1 px². You can still inspect the Sato enhancement. |
| **CellProfiler binary volume** in 3D | The mask must have the same voxel spacing as the stack. The module skips enhancement and produces no `FiberEnhanced` image. Maximum width still helps estimate direction where fibers meet. |

[3D calibration](en-3d.md) · [Overview](en-home.md) · [Troubleshooting](en-troubleshoot.md)
