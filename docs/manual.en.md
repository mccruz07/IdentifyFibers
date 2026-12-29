# IdentifyFibers 2.0.0rc1

[Português](manual.pt-BR.md) · **English** · [Español](manual.es.md) · [Home](../README.md)

You want to know whether a treatment made the fibers shorter. The staining is also dimmer in the treated sample. If the software loses the signal halfway along a fiber, it may count two short fragments. **How can you tell a shorter fiber from a broken trace?**

Pick an isolated fiber, a dim stretch and a crossing. Mark where you expect each fiber to end. Return to the same three places every time you change a setting. The control names in this guide match CellProfiler 4.2.8.

Select the grayscale channel and check which minimum path length is meaningful for your question. A new **IdentifyFibers** module uses **Estimate per image** to measure apparent widths and set its filter range. It starts with **Ridge hysteresis** in 2D and **Sato + ridge hysteresis** in 3D.

This version uses image filters, intensity profiles and geometric rules. It runs locally with the libraries in CellProfiler. It needs no trained model, extra installation or MATLAB. You can supply a separate score map. For a workflow without machine learning at any stage, use the raw microscopy channel or a mask obtained by thresholding.

We tested this candidate with CellProfiler 4.2.8 on Linux. Native tests on Windows and macOS are pending. Pipelines from 1.0.1 keep their detector and fixed widths. Save any changes in a new file.

**Jump to** · [First example](#1-run-your-first-example) · [2D threshold](#2-choose-the-scale-and-threshold-in-2d) · [3D calibration](#3-calibrate-a-z-stack) · [Masks](#4-use-a-region-or-a-mask) · [Troubleshooting](#5-troubleshoot-what-you-see) · [CSV columns](#6-choose-the-measurement-that-answers-your-question) · [Orientation](#7-interpret-orientation-and-alignment) · [Methods and references](#8-understand-the-processing-steps-and-document-your-analysis)

## 1. Run your first example

**Mário Costa Cruz and contributors · Research microscopy** · [Privacy](privacy.en.md)

**How to get and verify the plugin.** On [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases), choose `2.0.0rc1` to test pre-analysis or `1.0.1` to reproduce the previous reference. Under **Assets**, choose the file ending in `-Plugin.zip`. The **Source code** archives are automatic snapshots of the repository. The examples below use release candidate 2.0.0rc1.

Before extracting the ZIP, compare its SHA-256 digest with the line for your version. Stop if they differ. A digest checks file integrity. It is not a digital signature.

```text
869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd  IdentifyFibers-1.0.1-Plugin.zip
4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002  IdentifyFibers-2.0.0rc1-Plugin.zip
```

Run one of these commands in the folder containing your ZIP. Adjust the file name if you use 1.0.1.

| System | SHA-256 |
|---|---|
| macOS | `shasum -a 256 IdentifyFibers-2.0.0rc1-Plugin.zip` |
| Windows PowerShell | `Get-FileHash .\IdentifyFibers-2.0.0rc1-Plugin.zip -Algorithm SHA256` |
| Linux | `sha256sum IdentifyFibers-2.0.0rc1-Plugin.zip` |

**Start with three simulated fibers.** When you raise the threshold, the dimmest one is likely to disappear first. Follow each one from end to end.

1. Unzip the package. Under **Preferences → Plugins Directory** select `active_plugins`. Keep `identifyfibers.py`, `estimatefiberwidths.py` and the complete `identifyfibers_engine` folder together. Remove older copies and restart CellProfiler.
2. Open [Run.cppipe](../examples/QuickStart/2D/Run.cppipe). In **Images** add only [Field.tif](../examples/QuickStart/2D/input/Field.tif). Select an empty output directory.
3. Enter **Test Mode**. Turn on the eye icon and click **Step** until **IdentifyFibers** runs. With **Parameter setup → Estimate per image**, look for three paths, including the dimmest fiber.
4. Exit test mode and click **Analyze Images**. In `Image.csv`, check the `FiberSetup_*` columns. In `Fibers.csv` each row describes one object.

### Where do the widths come from?

Open [Preview.cppipe](../examples/QuickStart/2D/Preview.cppipe) with [Field.tif](../examples/QuickStart/2D/input/Field.tif). **Measurement → EstimateFiberWidths** samples widths without tracing fibers. This step is optional. **IdentifyFibers** already performs the survey when you select automatic setup.

![Three fibers with sampled sites marked by rings and a plot of their apparent widths](assets/preview2d.png)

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

**EstimateFiberWidths** leaves other modules unchanged. To copy values by hand, choose the same detector and use the unrounded numbers from `Image.csv`. See the [eight practice pipelines](../examples/QuickStart/README.md).

For a compatibility check, open [Fiber2D_demo](../demo/Fiber2D_demo.cppipe) with [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). That Otsu example uses fixed widths and produced 105 objects on Linux. The collagen screenshot below shows a different field.
To build your own pipeline, define the channel in **NamesAndTypes**, then add **Object Processing → IdentifyFibers**. Select a grayscale channel with bright fibers on a dark background. Add **ExportToSpreadsheet** to write tables and **SaveImages** for any images you want to keep.

### Look at the image before you check the count

![CellProfiler display showing the original image, enhanced image, fiber regions, centerlines and measurements](assets/representative.png)

*An example from a different field.* This screenshot shows 79 objects with expected widths set to 1–4 px.

| Panel | What to check |
|---|---|
| **Input fiber image** | Where does the fiber start and end? Can you see a dark gap between neighboring fibers? |
| **Sato enhancement** | Can you still see the dim stretch? Did two nearby fibers become one band? |
| **Centerlines** | Does the colored line reach the right endpoint after the crossing? |
| **Fiber regions** | Does each region follow its centerline, or does it include part of a neighboring fiber? |

A centerline can follow a fiber correctly even when the region extends too far. This can change the intensity assigned to the fiber while leaving its length unchanged. The displayed count includes the entire analysis area, even when you zoom in.

## 2. Choose the scale and threshold in 2D

**Before working on small crops**, try a reference with more isolated fibers at the same sampling. Only 22.2% of 12,641 skin patches acquired by second harmonic generation supported estimation. Automatic setup reduced overlap with annotated area. Where available, inspect full fields and test transfer of the range to the crops.

**Inspect the edges.** We divided three UW–LOCI collagen images into nonoverlapping crops. The survey found enough profiles in all 24 crops of 128 × 128 px and in 54 of 96 crops of 64 × 64 px. Even with widths from the entire field, centerlines agreed less closely with the annotations in the smaller crops. If fibers cross the region of interest, retain the surrounding image while tracing. Document how you handle objects that cross its edge.

Inspect the rings on isolated fibers in the analysis channel. If most land on bundles or bright spots, measure across a few isolated fibers. For example, if their widths are 2–5 px, try those bounds in **Fixed widths**.

![Width is measured across a fiber. Path length follows its curve. A brief crossing differs from a shared segment](assets/geometry.en.svg)

### Four settings that change your result

Choose **Fixed widths** to see the width settings. The table gives their initial values in 2D. With **Estimate per image**, the range can change. Open **Show advanced settings** for the threshold correction and scale count where applicable. Measured widths may lie outside the filter range.

| Setting | Default | What happens when you change it |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Raising it gives fine structures less weight. Lowering it can recover thin fibers along with noise. Below 1 px, the finest filter scale stays the same. |
| **Maximum expected fiber width** | 8 px | Raising it favors broad structures and can merge neighbors. Lowering it helps keep fibers apart but can miss thick fibers. |
| **Threshold correction factor** | 1 | Lowering it includes dim stretches and more background. Raising it removes background and can shorten fiber tips. Check for both effects. |
| **Minimum fiber length** | 15 px | Raising it removes short paths, including real branches. Lowering it keeps more fragments. In Coherence hysteresis it also changes background estimation. |

### When to switch methods

Start with **Ridge hysteresis** under **Threshold method**. Compare **Otsu** or **Li** for a uniform background. Try **Directional hysteresis** when you see a dim continuation. The correction factor scales both thresholds in all three 2D hysteresis modes. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

[Oriented tracks](../examples/Tracks/README.md)

**Does a trace switch to a neighboring filament?** Open **IRM_Oriented.cppipe**. Add only the already inverted TIFF from **examples/IRM/input**. Run **IRM_Coherence.cppipe** on the same field in a different directory. The Linux controls return 80 and 71 objects, respectively, for 65 annotated masks. Use counts to check installation. Follow the two ends of one microtubule to check identity.

Choose **Oriented tracks** in **Threshold method**. Measure width across an isolated filament. Increasing the widths favors thicker structures and may merge neighbors. Increasing **Minimum fiber length** also lengthens the filter and can hide bends. Reduce it for short fibers, then look for new fragments. **Maximum crossing deflection** limits changes in direction. Increase it cautiously when paths stop at bends. Change one setting at a time and verify on separate images.

Under **Show advanced settings**, enable **Create a 2D tracing review image?**. White marks shared center pixels. Each region pixel still has one owner. **Fiber_SharedCenterPixels** counts the distinct pixels an accepted path shares with other accepted paths. **FiberEvidence_CrowdedGroups** counts competing groups with over 16 tips where additional joining was skipped. Zero does not guarantee correct identities.

**Are there many short tracks in the granular background?** Try **Coherence hysteresis** on isolated bright filaments. Follow a short fiber and two neighboring fibers before and after the change. This option worked well on [inverted microtubule images](../examples/IRM/README.md). It often missed real signal in collagen and actin networks. A lower count alone cannot distinguish removal of background from loss of fibers.

In this mode, **Minimum fiber length** also sets the scale for estimating the background and the span used to estimate direction. Changing it can move the boundary of a surviving object. Intensities come from the input. If you invert the image, the measurements refer to that inverted image.

**Manual** sets a cutoff on the normalized enhancement scale from 0 to 1. The default is 0.15. **Percentile** uses a position in the distribution of enhancement values and defaults to the 75th percentile. Higher settings are more selective. The 75th percentile does not mean that 75% of fibers will be kept.

### Try three methods on the same image

To reproduce this table, use [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif) with the fixed widths in the three pipelines. The introductory `Field.tif` contains simulated fibers and will give different results. Run [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) and [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) in separate output folders.

| Method | Objects | Mean path length | Coverage |
|---|---:|---:|---:|
| Otsu | 105 | 45.502 px | 77.6% |
| Directional hysteresis | 221 | 48.094 px | 81.2% |
| Ridge hysteresis | 225 | 36.112 px | 65.7% |

**Follow the band that slopes down from left to right.** Where the Otsu trace breaks, can you see a signal in the original image? Zoom in and compare the route each method followed.

![Compare the diagonal fiber across the three thresholding methods](assets/compare.png)

*All four panels show the same crop. Colors distinguish paths within a panel and can change between methods. The table summarizes the entire field.*

Which method would you choose? Go back to the three places you marked. The result with 225 objects might include fibers you missed before, or it might split long fibers into pieces. Follow each line from end to end and look for connections across the background.

**Geometric coverage** is the percentage of pixels in the mask skeleton that lie within 2 px of an accepted path. When the method changes the mask, the reference skeleton changes too. Two paths can switch identities at a crossing and still give high coverage. Use `FiberUncoveredSkeleton` to find areas worth checking. The 2 px tolerance applies only to this diagnostic. It sets no minimum distance between fibers.

### Checking a contact in 2D

When collagen bundles touch, the mask may look right even if the trace from one bundle ends on the other. Choose two ends before the contact and follow each one to the opposite side. Compare the input, centerlines and regions. A projection can bring fibers at different depths together.

Run **Ridge hysteresis** and save the result. In a copy of the pipeline select **Threshold method → Ridge + contact check**, leaving other settings unchanged. The plugin looks for four arms and two distinguishable intensity profiles through the contact. When the evidence supports two paths it refits them within the mask. Check the ends again. Object numbers can change between runs.

- **Fiber_ContactRefined** is 1 for a refitted trace. A 0 also occurs when the contact was unresolved.
- **Fiber_SharedCenterlineFraction** is the fraction of distinct center pixels also visited by another accepted trace within the same parent. A true crossing can yield a positive value. Parallel fibers can switch identity without sharing a pixel.

Both **Ridge + contact check** and **Ridge + transverse support** export these two columns. Use them for review. Removing all marked traces could eliminate real crossings. Record the mode and use consistent review criteria across groups.

Open the [contact example](../examples/Contact/README.md) to compare two distinguishable sources with coincident signals.

### When a cross section can separate two fibers

Follow two collagen fibers that run side by side. Look across the bundle in the input image. Can you see two intensity peaks with a dip between them? If the dip persists along the bundle, try [Ridge + transverse support](../demo/Fiber2D_transverse.cppipe) under **Threshold method** in a copy of the pipeline. Keep the width range, correction factor and minimum length fixed. Check whether each line reaches the expected endpoints and stays within its own object.

Include a faint, narrow fiber in your review. The same rule that detects a valley can thin the mask or remove a dim neighbor. In the actin fields, fewer pairs kept both labels. If your question concerns how much tissue is occupied by fibers, measure area agreement on annotated regions before choosing a mode.

In the supplied 2D image, **Ridge hysteresis** finds 225 objects and transverse support finds 224. Similar counts can hide different boundaries. [Compare regions and centerlines](../tools/COMPARE.md).

## 3. Calibrate a Z-stack

The survey estimates apparent widths. To measure distance in micrometers, look up your acquisition metadata. In the next example each XY pixel is 0.25 µm across, with 0.80 µm between planes.

Open [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) and load only [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). The synthetic volume contains three fibers. Two appear to cross in the XY projection. In the XZ view, you can see that they pass at different depths.

![XY projection, traced paths in XY and an XZ view of the synthetic volume](../demo/phantom_views.png)

### Convert the calibration once

Check the acquisition metadata for the distance between consecutive planes. In this example, each pixel measures 0.25 µm in X and Y, and the planes are 0.80 µm apart. Divide each dimension by the Y pixel size. For Z, the ratio is **0.80 ÷ 0.25 = 3.2**.

| Where | What to enter or check in this example |
|---|---|
| **NamesAndTypes** | Set **Process as 3D? → Yes**. Under **Relative pixel spacing**, use X = 1, Y = 1 and Z = 3.2. |
| **IdentifyFibers** | Set **Image dimensionality → 3D volume**. Enter `0.25` for **Y pixel size (µm)**. The initial zero indicates missing calibration. |
| `Image.csv` | Check `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` and `Fiber3D_VoxelSizeZ_um`. They should be 0.25, 0.25 and 0.80 µm, respectively. |

Use one channel and time point per volume. **For rectangular pixels**, select **Enter X and Z spacing directly? → Yes** and enter X, Y and Z in µm in both the plugin and the preview. In our tests, CellProfiler 4.2.8 could reverse X and Y when passing relative spacing to a module. Direct spacing affects only this module. Check the calibration of other modules separately.

**Use the same import settings throughout.** In a collagen gel the estimate from the original integers led to 50 paths. The image converted by CellProfiler led to 58. Holding either range fixed produced the same labels on both representations. No individual annotations were available for this gel. Preview and measure using the same pipeline, image reader, channel and intensity processing.

In [QuickStart 3D](../examples/QuickStart/3D/Preview.cppipe), load only [Field.ome.tif](../examples/QuickStart/3D/input/Field.ome.tif). X = 0.50 µm, Y = 0.25 µm and Z = 0.80 µm. The preview shows one acquired plane and summarizes 78 profiles across the sampled planes. The two fibers lie at different depths. Inclination and axial resolution limit the interpretation of width.

![One acquired plane of the stack. Statistics on the right summarize all sampled planes](assets/preview3d.png)

### What you should find

In `Fiber3D_demo` with **Sato + Otsu**, path lengths are about **19.25, 20.50 and 23.68 µm**. That example uses fixed widths of 0.6–1.5 µm with a 4 µm minimum length. A new module starts at a minimum length of 3 µm. Review this criterion for your biological question.

Under **3D segmentation source**, try [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) if a visible stretch disappears and [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) if two fibers approach one another or a curve fades. Inspect the planes on either side of the break. The table summarizes the entire stack. The 3D examples export measurements. Add **SaveImages** to save the traced paths. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

For two real type I collagen volumes, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) with the [two external TIFFs](../demo/gel_sources.json). The calibration is specific to those files.

### Does the bend continue when the signal fades?

Choose a curved fiber with both ends in view and a gap that appears to be real. Open [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) and [Sato + continuity](../demo/Fiber3D_continuity.cppipe) on the same volume. Replace the demo calibration with your acquisition settings. Change only **3D segmentation source**. Move back and forth in Z. A convincing trace follows the arc between the ends without drifting onto a brighter neighbor.

Follow a single branch through consecutive planes. In **Sato + continuity**, two fragments in the same foreground can now form a single trace before filtering by length. Each tip must point toward the other and have only one eligible partner. The connecting voxels must already be inside the segmented component and show local contrast. The search extends up to the maximum expected width in physical units. Increasing the width also broadens the search, so measure it on isolated fibers first. A nearby bright neighbor or a junction may support a wrong continuation. Compare the same region in Ridge mode and check both sides of each junction.

In **Centerlines**, white marks a voxel visited by at least two accepted paths. **Shared center sites** counts each such voxel once, even if three paths meet there. A single path returning to the same site does not increase the count. An isolated white point may be a crossing. Inspect a string of white points in adjacent slices. If two fibers have collapsed into one path, there may be no white points at all.

**Fiber objects** still assigns each voxel to a single region. The saved skeleton is binary. This display marker does not add objects, drop voxels or change exported measurements. To locate shared coordinates and IDs in a standalone image, use the [comparison tool](../tools/COMPARE.md).

## 4. Use a region or a mask

On a grayscale image the survey estimates a common range for the field, respecting the mask and selected parent area. During tracing, each eligible region can have a separate threshold. Supplying a binary mask or probability map as the segmentation source bypasses width estimation.

**I want to measure fibers in each tissue region.** Under **Analyze fibers in**, choose **Within objects**. In **Select parent objects**, choose the objects that define the regions. These objects must come from an earlier step in the pipeline and cannot overlap. A fiber that crosses two regions can contribute a segment to each. To follow it across the field, use **Entire image**.

**I already have a binary mask.** Keep the grayscale image as the input for intensity measurements and select the mask in the separate field. Check that the images are aligned and have the same dimensions.

| Mode | How the plugin uses the mask |
|---|---|
| **CellProfiler binary image** in 2D | The mask defines the foreground. Closing and area filtering still apply. To avoid both changes, set the closing radius to 0 and the minimum area to 1 px². You can still inspect the Sato enhancement. |
| **CellProfiler binary volume** in 3D | The mask must have the same voxel spacing as the stack. The module skips enhancement and produces no `FiberEnhanced` image. Maximum width still helps estimate direction where fibers meet. |

### Locate fibers on a probability map and measure their original signal

**What does a probability map do?** It supplies numbers between 0 and 1 on the same grid. IdentifyFibers applies the cutoff to that input and measures intensity in the original channel. It never fits or runs a prediction model. If you used a model outside the plugin, record it separately.

A classifier can recognize a dim fiber even when its intensity changes along its length. To preserve that variation, select the original channel in **Select the input fiber image**. Load a second channel containing the probability that each pixel or voxel belongs to a fiber. Choose **Fiber probability map**, select that channel and set **Minimum foreground probability**. Try the [2D or 3D example](../examples/Workflow11/README.md#english).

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

## 5. Troubleshoot what you see

### Did the survey have enough support?

At least three valid profiles are required. In 2D single peaks must outnumber double peaks. These rules guard against sparse samples and poorly separated neighbors. Multiple profiles can come from a single fiber.

- **Fallback** means per-image setup used the standard range of 1–8 px in 2D or 0.5–2 µm in 3D. Check the channel and contrast before accepting this result.
- If the fallback falls entirely outside the lateral sampling or field size of a volume, analysis stops. An unsupported reference also stops analysis. Check units, select a different field or enter fixed widths.
- **Fix last estimate** appears after a supported estimate in **IdentifyFibers** itself in **Test Mode**. Run it again if you changed a setting. The preview only exports measurements.

Check the same places before and after each change. Set **Show advanced settings?** to **Yes** to see more controls. Hiding them preserves the values you set.

| What you see | What to try first | What to check next |
|---|---|---|
| A trace stops while the fiber is still visible | Compare the enhancement with the original image. Try hysteresis before lowering the minimum length. | Does the recovered path follow the signal? Does any connection cross a gap with no signal? |
| Two parallel fibers form one broad band | Inspect intensity profiles across the fibers at several points. In 2D, try setting **Closing radius** to 0. | If you keep seeing two peaks, try the ridge method. If you see only one, record the separation as uncertain. |
| Two colors follow the same fiber | Follow each color to both ends. In 3D, scroll through adjacent planes. | A brief overlap may be a crossing. A long shared stretch may indicate a duplicate trace. |
| The centerline looks right, but the region extends into its neighbor | In 2D, adjust **Direction guidance for object boundaries**. | Check whether the boundary follows the signal. This setting leaves the path and mask-based width unchanged. |
| Many small spots or short paths appear | For isolated spots in 2D, raise the minimum area. For short paths, raise the minimum length. | Check that you kept the short branches you want to measure. |

**How can I speed up a 2D run?** If you need individual lengths and widths only, turn off **Calculate image-based FFT orientation?** and remove any **SaveImages** steps that require its outputs. Keep FFT on for whole-image orientation. Measurements are calculated immediately. Plots are normally drawn on first use. When the input copy and spectrum together exceed 64 MiB, the report is drawn immediately to release those arrays. Time the full pipeline, including any saved images. Downsampling can make nearby fibers indistinguishable. [Timings and checks](../VALIDATION.md#english)

### Advanced settings

| Setting and default | How to choose |
|---|---|
| **Maximum crossing deflection** · 35° in 2D and 3D | Lower it if a trace switches fibers at a crossing. Raise it if the trace leaves a visible curve. Check another crossing after the change. |
| **Number of enhancement scales** · 4 | More scales sample intermediate widths more closely and take longer. If you set this to 1, the filter uses only the minimum width. |
| **Closing radius** · 1 px | A larger radius fills small gaps and can join neighboring fibers. A smaller one preserves gaps. |
| **Minimum segmented area** · 10 px² | Removes small connected regions before tracing. A short branch attached to a large network counts as part of that network at this stage. |
| **Minimum points for branch direction** · 5 | More points smooth out irregularities. Fewer points follow tight bends more closely but also pick up noise. Local width affects how many points are used. |
| **Direction guidance for object boundaries** · 1 | Raising it encourages the region to grow perpendicular to the path. Lowering it gives distance and intensity more influence. Zero turns off direction weighting. |
| **Lower threshold bound** and **Upper threshold bound** · 0 and 1 | Raise the lower bound to prevent very low automatic thresholds. Lower the upper bound to cap very high thresholds. These settings only affect values outside the limits. |
| **Neighbor search radius** · 30 px | A larger radius includes more centroids and reduces the number of isolated fibers. This only affects neighborhood measurements. |

Except for the deflection angle, the settings in this table apply only to 2D.

### The count can stay the same while measured length changes

Open **Parallel fibers** in the [local comparison](../examples/Checks/Inspect.html). Both panels contain two objects, but one line stops early. How would that affect a comparison of mean lengths if it happened only in the treated sample?

Select **Show advanced settings?**. Use a copy of your pipeline, keep the same field and change one setting at a time. If you analyze **Within objects**, check the parent boundaries. A fiber that crosses one may be measured in fragments. [Repeat the examples](../examples/Checks/README.md).

| What you see | Option to try | What to check on the original image |
|---|---|---|
| A path turns onto the other arm of an X | **Reassess four-arm junctions?** | Follow both sides of the contact. A Y can be a real branch. Review paths with `Fiber_JunctionRefined` equal to 1. |
| One parallel path ends early | **Separate parallel ridges with a valley?** | Look for two peaks separated by a darker band in several cross-sections. A hollow structure can have this profile too. Review `Fiber_ValleyRefined` equal to 1. |
| Aligned tips have faint signal between them | **Link tips across weak signal?** | Include an actual break as a control. Blur from two separate tips can mimic continuity. Sort by `Fiber_InferredLength`. |
| Contrast fades progressively along Z | **Compensate for contrast loss with depth?** | Compare shallow and deep planes using a uniformly labeled control if available. Fluorophore abundance may change with depth for biological reasons. |

**Where are the controls?** In 2D the tip and junction checks require a grayscale analysis. The parallel check requires **Ridge hysteresis** or **Ridge + contact check**. Use **Sato + ridge hysteresis** or **Sato + continuity** in 3D. An enabled option stays visible when you close the advanced controls. Recheck stored selections after switching methods and switching back.

**Which length should I use?** In 2D, `Fiber_CenterlineLength` follows the whole path. For a linked object, `Fiber_ObservedLength` sums the observed arcs and `Fiber_InferredLength` measures the connector in pixels. Only observed length counts toward the minimum. A link can give two disconnected regions one ID without adding foreground pixels between them. Keep linking off for analyses requiring connected objects. For length directly supported by the signal, use the observed column and report the inferred fraction separately.

**Width and intensity.** When testing parallel fibers, `Fiber_AssignedWidthMean` estimates width inside the region assigned exclusively to each object. It is twice the mean distance to the outside of that region at the object's own centerline pixels. A width based on the entire foreground may include a neighbor. Intensity comes from original pixels or voxels. A change in the region boundary can change integrated values.

**How can I check depth compensation?** Detection reduces the contribution of brighter regions toward the dimmer supported end. It also subtracts a consistent background drift if it exceeds the noise envelope. `Fiber3D_DepthLogSlopePerUm` is the slope of log contrast per µm. A negative value indicates fading toward increasing Z. Zero means the algorithm abstained. `Fiber3D_DepthBackgroundRange` reports the range of the applied background offset in image intensity units. Estimates are shared within an analysis region and repeated on the corresponding object rows. Avoid counting those rows as independent replicates.

The flags describe algorithm decisions. Inspect both ends and the intervening path to assess identity. Save the pipeline and report the enabled checks even if the final count looks correct.

## 6. Choose the measurement that answers your question

### Check the survey in Image.csv

In the preview look for `FiberSurvey_Supported`. A value of 1 indicates support. In the tracing pipeline look for `FiberSetup_*`. Suffixes `_px` and `_um` distinguish pixels from micrometers. Multiple module instances may add identifiers.

| After `FiberSetup_` | Meaning |
|---|---|
| `Source` | 0 for fixed widths, 1 for per-image setup, 2 for a reference. |
| `Applied` and `Fallback` | A value of 1 indicates that the estimate was applied or that the standard range was used after an unsupported estimate, respectively. Both are 0 for fixed widths. |
| `Profiles` and `DoublePeaks` | Accepted profile count and, in 2D, the number of double peaks. |
| `Q25FWHM`, `MedianFWHM` and `Q75FWHM` | Quartiles and median of sampled widths. With `Source = 2` these refer to the reference. |
| `MinWidth`, `MaxWidth` and `Scales` | Applied range and scale count. Zero scales means **Oriented tracks**. |
| `MinimumLength` | The minimum length selected in the pipeline. |
| `ThresholdRegions`, `MedianLowCut` and `MedianHighCut` | Number of regions with recorded thresholds and median low and high cuts on the processed signal. |

In fixed mode turn on **Export setup measurements for fixed widths?** in **Show advanced settings** to review the range. Profile widths are missing because this mode does not resample profiles.

In the interactive guide, open **Measurements and CSV** and select `Image.csv`. Your browser reads the file locally. Start with the example of 66 microtubule fields. Set aside fallback cases and compare the supported medians with the images. Only compare fields sampled on the same grid. The chart does not test biological differences.

With at least three supported fields and some spread, the cards locate narrow, central and broad examples. The middle card points to an actual field, the lower middle one for an even number of fields. This selection has no knowledge of experimental groups.

**[Compare 12 results on one annotated field](assets/Compare.html)**

Switch between three detectors and four sources of width settings. Zoom in on a tip or crossing. The two views move together. The viewer uses recorded results from IRM_000 and opens locally in a browser.

**Try the three cards.** In the example CSV, find images 40, 22 and 45. Ridge proposed 1–4, 1–5 and 1–8 px, respectively. When we applied each range to the same 63 remaining fields, we counted 4,186, 5,181 and 8,196 objects in total. Changing the width range alone changed the count. Inspect these three examples. Before fixing the range, check that it preserves tips and separates adjacent fibers in fields from each group.

With the default object name **Fibers**, each row in `Fibers.csv` describes one object. Each row in `Image.csv` summarizes one image or volume. Use `ImageNumber` and `ObjectNumber` together to locate a fiber. Object numbers can change between runs.

| Question | 2D column | 3D column |
|---|---|---|
| How many objects were accepted? | `Count_Fibers` | `Count_Fibers` |
| How long is the path along the fiber? | `Fiber_CenterlineLength` in px | `Fiber3D_PathLength_um` in µm |
| How far apart are the endpoints in a straight line? | `Fiber_EndToEndLength` in px | `Fiber3D_EndToEnd_um` in µm |
| How straight is the path? | `Fiber_Straightness` | `Fiber3D_Straightness` |
| What is the mean apparent width? | `Fiber_WidthMean` in px | `Fiber3D_ApparentWidth_um` in µm |
| What is the mean intensity of the region? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |
| How much signal was assigned to the region? | `Fiber_IntensityIntegrated` | `Fiber3D_IntensityIntegrated` |

### How to check a doubtful trace

**Do two paths use the same connected region?** In `Fibers.csv`, filter `Fiber_ComponentPathCount` (2D) or `Fiber3D_ComponentPathCount` (3D) for values above 1. This counts accepted paths in the connected mask component, including the current path. A 2D path seeding several components reports the largest group. Follow each arm through the junction on the input image. Many paths in a dense network may have the same count. Use it to prioritize review. Avoid automatically discarding those rows. Even a count of 1 can hide an unresolved bundle.

**Did the mask miss signal?** Check `FiberQC_AssignedContrastPercent` in `Image.csv` (2D). For bright fibers we sum positive intensity above each region’s median and report the percentage of that total inside objects. Each pixel contributes once. A field with no contrast gives a missing value. Noise and diffuse signal also contribute. Compare settings on the same image. Skeleton coverage can reach 100% even after the mask misses an entire fiber.

**Is the center brighter than both sides?** In 2D Coherence hysteresis, `Fiber_FlankSupportFraction` is the fraction of path points where the center and both side bands have valid samples. A value of 1 means that both sides could be checked everywhere. A narrow mask can leave only a few usable profiles. Inspect the overlay before keeping those fibers. This is a sampling fraction, not a confidence score.

**Do two branches separate and meet again?** In 3D, `Fiber3D_RejoiningPathCount` counts distinct partners for which both tips of one open path lie on the other, with at least one point off it. The count is symmetric. Inspect successive Z planes to distinguish a loop from a gap in the mask. The flag leaves both paths intact. Zero does not exclude other kinds of overlap.

**Comparing versions?** At a 3D junction with equally plausible directions, this version takes voxel differences before calibration. Branch choices can change. Use the same plugin version and calibration for all groups, and check the original slices.

**Is a dim parallel fiber missing?** In 2D Ridge hysteresis with crossing reconstruction, `Fiber_RidgePairWarning` equals 1 when a local group has two persistent transverse ridges but the support test fails to trace both. Check the flagged object and its neighbors in the input. Values of 0 include methods and regions where this check did not run. A warning can occur for a genuine interruption. Do not add a fiber to the count on this basis. A lower threshold may join both sides of a gap.

**Was the fiber clipped?** A value of 1 in `Fiber_TouchesAnalysisEdge` (2D) or `Fiber3D_TouchesAnalysisEdge` (3D) means the assigned region touches the image boundary, an excluded sample or a parent object boundary across a pixel edge or voxel face. A fiber can run along the boundary without being cut. Inspect its ends and compare the length distribution with and without flagged objects. The plugin keeps both groups.

For a separate inspection list, run `python tools/review_objects.py Fibers.csv review.csv` from the full source directory with a copy of your object CSV. Include the review fields and path length. The new file preserves all object IDs and lists flagged objects first for each image. An unflagged object can still contain an error.

**Where does the fiber end?** Use `Fiber3D_PathLength_um` for the centerline length. In **Sato + ridge hysteresis**, compare it with `Fiber3D_HalfHeightLength_um`. This estimates the extent along the trace to the point where contrast falls to half the interior level at each end. It assumes a fairly uniform, abruptly ending emitter. Rounded ends can appear longer. Clipped, faint or ambiguous profiles may give missing values. Report how many were unavailable. Length filtering and summaries still use centerline length.

**Length.** In the 2D Otsu example, `FiberSummary_MeanCenterlineLength` is 45.502 px and `FiberSummary_MeanLength` is 46.693 px. The second is the mean of `Fiber_Length`, the major axis of the region. For a curved path, use the first measurement. If your pixels are square, multiply the path length in pixels by the pixel size in µm. In 3D, `Fiber3D_VoxelPathLength_um` follows the steps between voxels. `Fiber3D_PathLength_um` follows the smoothed curve.

**Shape and width.** Straightness is the distance between endpoints divided by path length. Values closer to 1 indicate straighter fibers. In 2D, `Fiber_Tortuosity` is the reciprocal when defined. `Fiber_CurvatureMean` and `Fiber_CurvatureMaximum` measure changes in direction per unit length. Both are sensitive to sampling. Width comes from the distance to the mask background before the mask is divided into regions. Crossings, blur and bundles can increase the estimate.

**Intensity and region size.** Each assigned pixel or voxel belongs to one object. Integrated intensity sums the input signal at those points. Compare images with similar exposure, gain and sampling. To measure area in 2D, apply **MeasureObjectSizeShape** to **Fibers**. In 3D, use `Fiber3D_Volume_um3`.

**Neighbors in 2D.** `Fiber_NearestCentroidDistance` measures the distance to the closest other centroid in the same region, even if it falls outside the search radius. `Fiber_Isolated` indicates that no neighbors fall within the radius. `Fiber_NeighborAlignment` measures how closely the fiber's orientation matches those neighbors.

**Same paths but different intensities?** Check the intensity scale used on import and inspect the boundaries between objects. In 25 eight-bit stacks, importing through CellProfiler preserved all paths from the engine run on integer data. In 11 of those stacks, a few voxels changed owners. A single voxel can contribute a larger share of the signal in a small object. Use the same import settings for all groups.

### Summaries and output images

- For total length, use `FiberSummary_TotalCenterlineLength` in 2D and `FiberSummary_TotalPathLength_um` in 3D. With **Within objects**, look for `Children_Fibers_Count` in the region table and `Parent_` followed by the region object name in the fiber table.
- In 3D, `FiberSummary_MeanObjectIntensity` gives each fiber equal weight. `FiberSummary_TotalIntegratedIntensity` sums the signal across all assigned regions. `FiberSummary_TotalVolume_um3` sums the volumes. With no fibers, totals are zero and means and medians are undefined (`NaN`).
- Check `Fiber3D_TouchesImageEdge` and `Fiber3D_FallbackTrace`. The first flags contact with the edge of the acquired volume. The second flags an alternative path. Inspect these traces before interpreting unusually long or short lengths.
- In 2D, `FiberSkeleton` includes paths before length filtering. In 3D, it shows the accepted centerlines. The 2D example saves this image. To keep the enhancement, diagnostic image or report as well, configure **SaveImages** for each output.
- Choose a different object name and different output image names for each instance of IdentifyFibers, including hidden settings. The first instance keeps its previous column names. Later instances append the object name to image and parent summaries, quality control and FFT columns, for example `_Actin`. Custom 3D names still suffix summaries. Disabled instances count toward the order. Check downstream columns after upgrading, reordering or removing modules.

## 7. Interpret orientation and alignment

Imagine two groups with the same number of fibers. One group runs horizontally and the other vertically. Overall alignment can be close to zero even when the fibers in each group are well aligned. Look at the distribution of angles before concluding that the network has become less organized.

**Individual fibers in 2D.** `Fiber_Orientation` describes the principal axis of the path. Horizontal is 0°, vertical is 90° and Y increases downward. Either end of a fiber can be the starting point, so 0° and 180° represent the same axis. `FiberSummary_AlignmentCoefficient` gives each valid orientation equal weight. It approaches 1 when the axes agree. If the orientations cancel out, the mean axial orientation and `FiberSummary_OrientationSD` are undefined.

**The 2D image.** The fast Fourier transform (FFT) estimates orientation from the distribution of power in the original signal. The red line marks the weighted axial mean. The tallest bar can fall at a different angle. In all three runs in section 2, `FiberFFT_Orientation` was 58.05° and `FiberFFT_Alignment` was 0.530. Changing the segmentation left the input to the FFT unchanged.

FFT is off in a new module and on in the 2D examples. The default range is 0.02 to 0.45 cycles per pixel. Raising **FFT minimum frequency** reduces the contribution of broad background variations. Lowering **FFT maximum frequency** excludes fine detail and some noise. With **Within objects**, the plugin exports measurements for each region separately. `FiberFFTReport` and `FiberFFTDistribution` still show the whole field. Mask edges can affect the orientation estimate.

**Paths in 3D.** `Fiber3D_Azimuth_deg` describes the direction of the axis projected onto the XY plane. `Fiber3D_Inclination_deg` gives the signed angle relative to that plane. A fiber parallel to Z has an inclination of 90° and an undefined azimuth. A single direction summarizes the whole path, even when it curves. Avoid taking the arithmetic mean of azimuths.

## 8. Understand the processing steps and document your analysis

### How the survey chooses scales

In 2D the module samples bright ridges along both grid axes. It checks the flanks, contrast and evidence along the fiber, correcting the transverse profile for local inclination. In 3D it selects sites on acquired XY planes, estimates local direction in physical coordinates and measures the lateral width perpendicular to the projected direction. It pools valid profiles across the volume without synthesizing additional Z planes.

For a nearly axial fiber there is no preferred lateral normal. With square pixels the module requires valid widths along both X and Y and takes their geometric mean. For rectangular pixels it uses the better sampled axis. In dense volumes, the sampling budget covers the contrast distribution to reduce dependence on the order of slices.

Each detector uses apparent width differently. **Ridge** keeps the lower limit at 1 px. The upper limit is the third quartile multiplied by √(2/ln 2), rounded up. This rule approximates the response of a Gaussian ridge after a square-root contrast transformation. **Coherence** and **Oriented tracks** use the median as the geometric center subject to a 1 px floor. Where applicable, 2D proposals use up to four scales.

In 3D, if the interquartile interval touches the 0.5–2 µm range, the algorithm keeps that range and extends it to cover the quartiles. Otherwise it seeks to cover the quartiles and the range from half to twice the median. The larger lateral pixel dimension sets the floor for a supported estimate. This search range describes the detector. A physical diameter would require additional information about the acquisition and structure.

**Oriented tracks · 2D**

This detector uses elongated Gaussian filters at multiple angles. It retains distinct orientation peaks at one pixel, links reciprocal neighbors and solves for a maximum-weight set of compatible connections per small group. Exact ties keep only connections common to all optimum solutions. The detector checks endpoints and flank contrast on the normalized signal. A resolved valley can separate adjacent filaments. It does not estimate the microscope point spread function or recover subresolution structure.


### How the Sato modes produce measurements

1. **Select the signal.** The module uses the area inside the image mask and excludes nonfinite values. With **Within objects**, it processes each region separately. It retains the input signal for intensity measurements.
2. **Enhance and segment.** The Sato filter highlights elongated structures at the selected widths. A threshold defines the mask. In 2D, closing and area filtering can change how branches connect. If you supply a mask, the module skips thresholding.
3. **Trace paths.** In 2D, local maxima in the distance to the background provide starting points. Paths extend in both directions inside the mask. In 3D, the module extracts centerlines, organizes the branches into a graph and uses the physical spacing between voxels to assess continuity. For some reconnections and for the 3D fallback, Dijkstra’s algorithm searches within the permitted mask. The cost of a step is its length times the mean cost at its two ends. In 3D this length accounts for the spacing along each axis. Equal-cost routes are resolved in a fixed order and can differ from those in older releases. Inspect the centerline at symmetric forks.
4. **Resolve junctions.** At low-angle junctions, ridge mode checks the terminal arms and looks for a sustained intensity valley between two peaks. A persistent dip supports keeping each path on its own side. Where the dip disappears, geometry, brightness and depth may support an inferred crossing. Check adjacent planes. For a truncated hairpin the module also tests alternative scan directions on the same mask. It accepts a replacement only if it follows the previous path and covers the mask within the expected width.
5. **Divide the mask and measure.** After length filtering, the accepted centerlines guide the division of the mask. Distance and changes in intensity influence the boundaries. In 2D, local direction also contributes. Pixels from a rejected short branch may be assigned to a neighboring region if the two are connected.

### Two cases to check in the original image

**Why did the program pick up one faint fiber and miss another just as dim?** In 2D directional hysteresis, the higher threshold identifies possible starting points. The lower threshold lets the trace continue into weak signal if the direction agrees. A dim stretch attached to a bright fiber can enter the mask while an isolated fiber of the same intensity stays out. Check both cases if treatment changes the brightness of the label.

**How does the plugin separate two curved fibers that touch?** Picture a U-shaped fiber. Its geometric center might lie in the empty space between its arms. That’s why the plugin uses whole centerlines to divide the region. If two lines appear to run together, check the intensity across them in several places. A persistent dip between two peaks supports the interpretation that there are two fibers. Saturation can make them impossible to distinguish.

### Before you run a batch

Record the width source, bounds, calibration and frequency of fallback. For a treatment comparison, also examine how a common range affects the outcome. Report any sensitivity of your conclusion to the choice of scale.

Repeat the inspection in representative fields from each group, including those with the weakest signal. Save the `.cppipe` pipeline, calibration, channel, preprocessing details and example overlays. Document ambiguous cases. Keep the analysis criteria comparable across groups.

If the treated group appears to have shorter fibers, revisit the dim regions. When one trace stops where the signal fades and another begins just beyond it, fragmentation could still explain the result. Check for these breaks before attributing the difference in length to treatment.

### How to cite the hysteresis modes

When reporting your analysis, give the software name and version (**IdentifyFibers 2.0.0rc1**), the image dimensionality and the exact option you selected. Each option below names a combination of steps specific to this plugin.

Mário Costa Cruz and contributors. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](../CITATION.cff).

For Ridge and Directional hysteresis in 2D, the plugin applies the criterion described by **Otsu (1979)** to positive Sato responses. If any fall below the first threshold, it applies Otsu again to that subset to estimate the lower threshold. **Canny (1986)** described using two thresholds to follow edges. **Steger (1998, Section 3.1)** described linking points along a line using local direction. These papers provide methodological background. IdentifyFibers uses its own rules to select and connect fiber segments.

- **Ridge + transverse support** combines the initial ridge mask with local direction and transverse intensity curvature. Components supported by the signal enter tracing. A persistent dip can separate two ridges.
- **Sato + continuity** keeps the Ridge support mask. It uses physical voxel spacing when estimating the direction of a bend across a weak interval. For candidate pairs it predicts peak locations from alternating sections and checks the original signal for evidence of two maxima in intervening sections. This is an internal consistency check.
- **Coherence hysteresis** in 2D weights Sato enhancement by local contrast and the anisotropy of the gradient structure tensor. Otsu first splits the combined response within the analysis area. A second split above this value selects seeds. A split below the seed threshold sets the growth limit when values vary. Connected support grows from the seeds. A final comparison of center and side bands tests whether contrast persists along each path. This combination was developed for IdentifyFibers.
- **Directional hysteresis** in 2D accepts weak signals connected to a strong signal by steps that follow the local fiber direction.
- **Ridge hysteresis** in 2D also examines intensity profiles in the input image. If two peaks are separated by a dip, it restricts mask growth to help preserve that separation.
- **Sato + hysteresis** in 3D propagates the mask through each voxel’s 26 neighbors without requiring local alignment at this step. **Sato + ridge hysteresis** also considers local contrast and physical spacing when looking for faint stretches or neighboring ridges.

### References

IdentifyFibers 2.0.0rc1 is an independent Python implementation that combines Sato enhancement with tracing inspired by FIRE (*Fiber Extraction*). The original FIRE method informed the tracing strategy. Numerical equivalence to CT-FIRE has not been established.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Tests and limitations](../VALIDATION.md) · [Credits](../NOTICE.txt) · [FIRE license](../LICENSE_FIRE.txt)
