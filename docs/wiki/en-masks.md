# Use a region or a mask

[PT](pt-masks.md) · [ES](es-masks.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/masks/)

On a grayscale image the survey estimates a common range for the field, respecting the mask and selected parent area. During tracing, each eligible region can have a separate threshold. Supplying a binary mask or probability map as the segmentation source bypasses width estimation.

**I want to measure fibers in each tissue region.** Under **Analyze fibers in**, choose **Within objects**. In **Select parent objects**, choose the objects that define the regions. These objects must come from an earlier step in the pipeline and cannot overlap. A fiber that crosses two regions can contribute a segment to each. To follow it across the field, use **Entire image**.

**I already have a binary mask.** Keep the grayscale image as the input for intensity measurements and select the mask in the separate field. Check that the images are aligned and have the same dimensions.

| Mode | How the plugin uses the mask |
|---|---|
| **CellProfiler binary image** in 2D | The mask defines the foreground. Closing and area filtering still apply. To avoid both changes, set the closing radius to 0 and the minimum area to 1 px². You can still inspect the Sato enhancement. |
| **CellProfiler binary volume** in 3D | The mask must have the same voxel spacing as the stack. The module skips enhancement and produces no `FiberEnhanced` image. Maximum width still helps estimate direction where fibers meet. |

### Locate fibers on a probability map and measure their original signal

**What does a probability map do?** It supplies numbers between 0 and 1 on the same grid. IdentifyFibers applies the cutoff to that input and measures intensity in the original channel. It never fits or runs a prediction model. If you used a model outside the plugin, record it separately.

A classifier can recognize a dim fiber even when its intensity changes along its length. To preserve that variation, select the original channel in **Select the input fiber image**. Load a second channel containing the probability that each pixel or voxel belongs to a fiber. Choose **Fiber probability map**, select that channel and set **Minimum foreground probability**. Try the [2D or 3D example](../../examples/Workflow11/README.md#english).

Use finite grayscale values between 0 and 1. Check the values after loading. The map must be finite everywhere inside the intersection of both channel masks, even outside selected parent objects. A sample of 0.5 qualifies at a cutoff of 0.5. Choose a cutoff above 0 and up to 1. Raising it may separate neighbors or break a dim fiber. Lowering it may recover ends or join nearby fibers. Select a cutoff on calibration fields and keep it fixed when comparing groups. Do not use object IDs as probabilities. For a binary mask, choose the binary input mode.

Register the channels first. Check one feature near the edge and another near the center. Dimensions, relative spacing and available crop metadata catch some errors. Two images of the same shape can still be shifted. Tracing uses the intersection of both masks. In 2D, closing is off, minimum area and length still apply, and you can inspect the enhancement. In 3D, the plugin skips enhancement. The global fast Fourier transform (FFT) still uses the original signal and its mask.

### Check what was measured

Open **Show advanced settings?** and select the outputs that address your question.

| Question | Option | Interpretation |
|---|---|---|
| Where did a trace stop? | **Create a 2D tracing review image?** | Save `FiberReview` with SaveImages. Green shows accepted regions, cyan shows centerlines and white marks shared centers. Yellow marks short rejected paths, magenta marks uncovered skeleton and gray shows other unassigned foreground. These states cannot tell you why every gap occurred. |
| Does my result depend on the threshold? | **Test sensitivity to the 2D threshold?** | Automatic methods repeat the analysis at two correction factors. With a factor of 1 and a change of 5%, the factors are 0.95 and 1.05. If threshold bounds clip both tests, check that the effective cutoffs changed. |
| How much room lies between regions? | **Measure space between accepted fibers?** | Read occupancy, the eligible fraction of background and the distance together. Missing faint fibers can increase the measured spacing. |

For each region, `Fiber_StabilityScore` is the smaller Dice index across both comparisons. Dice equals twice the intersection area divided by the sum of the areas. Regions must be each other's unique best match. If either match is missing or ambiguous, the score is zero and `Fiber_LengthRange_px` is undefined. Otherwise, the range is the longest minus the shortest centerline length across all three runs. Artifacts can score 1. This test measures sensitivity to one setting and costs two extra runs. Avoid using it alone to decide which fibers are real.

`FiberNetwork_OccupiedFraction` measures the fraction of valid area or volume occupied by accepted regions. For each background center, find the nearest center **in an accepted region**, within the same parent when applicable. Include its distance only if it is strictly below the distance to the nearest excluded or exterior center. `FiberNetwork_UncensoredVoidFraction` is the fraction of background that qualifies. `FiberNetwork_MeanVoidClearance_px` or `_um` pools eligible centers in pixels or micrometers. The mean is undefined if none qualify. The mask and field of view affect this result. It does not estimate pore diameter.

**While adjusting settings.** Test Mode can reuse Sato responses if the signal, domain and filter settings are unchanged. Compare the same locations as you change one setting at a time. The shared cache holds up to 64 MiB. Larger responses are recomputed. Later steps still run.

---

[3D calibration](en-3d.md) · [Troubleshooting →](en-troubleshoot.md)
