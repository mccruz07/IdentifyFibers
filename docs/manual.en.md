# IdentifyFibers 1.0

[Português](manual.pt-BR.md) · **English** · [Español](manual.es.md) · [Home](../README.md)

You want to know whether a treatment made the fibers shorter. The staining is also dimmer in the treated sample. If the software loses the signal halfway along a fiber, it may count two short fragments. **How can you tell a shorter fiber from a broken trace?**

Pick an isolated fiber, a dim stretch and a crossing. Mark where you expect each fiber to end. Return to the same three places every time you change a setting. The control names in this guide match CellProfiler 4.2.8.

**Jump to** · [First example](#1-run-your-first-example) · [2D threshold](#2-choose-the-scale-and-threshold-in-2d) · [3D calibration](#3-calibrate-a-z-stack) · [Masks](#4-use-a-region-or-a-mask) · [Troubleshooting](#5-troubleshoot-what-you-see) · [CSV columns](#6-choose-the-measurement-that-answers-your-question) · [Orientation](#7-interpret-orientation-and-alignment) · [Methods and references](#8-understand-the-processing-steps-and-document-your-analysis)

## 1. Run your first example

1. Extract the package. In CellProfiler preferences, select `active_plugins` as your plugins folder. Keep `identifyfibers.py` and the `identifyfibers_engine` folder together. Restart CellProfiler.
2. Open [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe). In **Images**, add only [tests/fixtures/2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). Choose an empty output folder.
3. Enter **Test Mode**. Turn on the display for **IdentifyFibers** and click **Step** until you see the result. Inspect the three places you chose.
4. Exit test mode and run **Analyze Images**. Open `Image.csv` for the summary and `Fibers.csv` to examine individual paths. Expect **105 objects** with a mean path length of **45.502 px** in this example.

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

In the original image, measure across several isolated fibers at right angles to their long axes. If the fibers you want to measure are 2–5 px wide, try that range. Using the width of an entire bundle can make it harder to separate the fibers within it.

![Width is measured across a fiber. Path length follows its curve. A brief crossing differs from a shared segment](assets/geometry.en.svg)

### Start with four settings

The defaults below apply to a newly added module. The width settings guide enhancement. Measured widths can fall outside this range.

| Setting | Default | What happens when you change it |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Raising it gives fine structures less weight. Lowering it can recover thin fibers along with noise. Below 1 px, the finest filter scale stays the same. |
| **Maximum expected fiber width** | 8 px | Raising it favors broad structures and can merge neighbors. Lowering it helps keep fibers apart but can miss thick fibers. |
| **Threshold correction factor** | 1 | Lowering it includes dim stretches and more background. Raising it removes background and can shorten fiber tips. Check for both effects. |
| **Minimum fiber length** | 15 px | Raising it removes short paths, including real branches. Lowering it keeps more fragments. This filter acts after tracing. |

### When to switch methods

Start with **Otsu** under **Threshold method**. If the mask includes background, compare it with **Li**. If you can follow a fiber through a dim stretch, try **Directional hysteresis**. For two nearby ridges or a curve that fades, try **Ridge hysteresis**. Both hysteresis methods use stronger signal to help retain weaker signal. The correction factor applies to both thresholds. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

**Manual** sets a cutoff on the normalized enhancement scale from 0 to 1. The default is 0.15. **Percentile** uses a position in the distribution of enhancement values and defaults to the 75th percentile. Higher settings are more selective. The 75th percentile does not mean that 75% of fibers will be kept.

### Try three methods on the same image

Use the image from your first example. Run [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) and [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) in separate output folders.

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

## 3. Calibrate a Z-stack

Open [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) and load only [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). The synthetic volume contains three fibers. Two appear to cross in the XY projection. In the XZ view, you can see that they pass at different depths.

![XY projection, traced paths in XY and an XZ view of the synthetic volume](../demo/phantom_views.png)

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

Under **3D segmentation source**, try [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) if a visible stretch disappears and [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) if two fibers approach one another or a curve fades. Inspect the planes on either side of the break. The table summarizes the entire stack. The 3D examples export measurements. Add **SaveImages** to save the traced paths. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

For two real type I collagen volumes, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) with the [two external TIFFs](../demo/gel_sources.json). The calibration is specific to those files.

## 4. Use a region or a mask

**I want to measure fibers in each tissue region.** Under **Analyze fibers in**, choose **Within objects**. In **Select parent objects**, choose the objects that define the regions. These objects must come from an earlier step in the pipeline and cannot overlap. A fiber that crosses two regions can contribute a segment to each. To follow it across the field, use **Entire image**.

**I already have a binary mask.** Keep the grayscale image as the input for intensity measurements and select the mask in the separate field. Check that the images are aligned and have the same dimensions.

| Mode | How the plugin uses the mask |
|---|---|
| **CellProfiler binary image** in 2D | The mask defines the foreground. Closing and area filtering still apply. To avoid both changes, set the closing radius to 0 and the minimum area to 1 px². You can still inspect the Sato enhancement. |
| **CellProfiler binary volume** in 3D | The mask must have the same voxel spacing as the stack. The module skips enhancement and produces no `FiberEnhanced` image. Maximum width still helps estimate direction where fibers meet. |

## 5. Troubleshoot what you see

Check the same places before and after each change. Set **Show advanced settings?** to **Yes** to see more controls. Hiding them preserves the values you set.

| What you see | What to try first | What to check next |
|---|---|---|
| A trace stops while the fiber is still visible | Compare the enhancement with the original image. Try hysteresis before lowering the minimum length. | Does the recovered path follow the signal? Does any connection cross a gap with no signal? |
| Two parallel fibers form one broad band | Inspect intensity profiles across the fibers at several points. In 2D, try setting **Closing radius** to 0. | If you keep seeing two peaks, try the ridge method. If you see only one, record the separation as uncertain. |
| Two colors follow the same fiber | Follow each color to both ends. In 3D, scroll through adjacent planes. | A brief overlap may be a crossing. A long shared stretch may indicate a duplicate trace. |
| The centerline looks right, but the region extends into its neighbor | In 2D, adjust **Direction guidance for object boundaries**. | Check whether the boundary follows the signal. This setting leaves the path and mask-based width unchanged. |
| Many small spots or short paths appear | For isolated spots in 2D, raise the minimum area. For short paths, raise the minimum length. | Check that you kept the short branches you want to measure. |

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

## 6. Choose the measurement that answers your question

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

**Length.** In the 2D Otsu example, `FiberSummary_MeanCenterlineLength` is 45.502 px and `FiberSummary_MeanLength` is 46.693 px. The second is the mean of `Fiber_Length`, the major axis of the region. For a curved path, use the first measurement. If your pixels are square, multiply the path length in pixels by the pixel size in µm. In 3D, `Fiber3D_VoxelPathLength_um` follows the steps between voxels. `Fiber3D_PathLength_um` follows the smoothed curve.

**Shape and width.** Straightness is the distance between endpoints divided by path length. Values closer to 1 indicate straighter fibers. In 2D, `Fiber_Tortuosity` is the reciprocal when defined. `Fiber_CurvatureMean` and `Fiber_CurvatureMaximum` measure changes in direction per unit length. Both are sensitive to sampling. Width comes from the distance to the mask background before the mask is divided into regions. Crossings, blur and bundles can increase the estimate.

**Intensity and region size.** Each assigned pixel or voxel belongs to one object. Integrated intensity sums the input signal at those points. Compare images with similar exposure, gain and sampling. To measure area in 2D, apply **MeasureObjectSizeShape** to **Fibers**. In 3D, use `Fiber3D_Volume_um3`.

**Neighbors in 2D.** `Fiber_NearestCentroidDistance` measures the distance to the closest other centroid in the same region, even if it falls outside the search radius. `Fiber_Isolated` indicates that no neighbors fall within the radius. `Fiber_NeighborAlignment` measures how closely the fiber's orientation matches those neighbors.

### Summaries and output images

- For total length, use `FiberSummary_TotalCenterlineLength` in 2D and `FiberSummary_TotalPathLength_um` in 3D. With **Within objects**, look for `Children_Fibers_Count` in the region table and `Parent_` followed by the region object name in the fiber table.
- In 3D, `FiberSummary_MeanObjectIntensity` gives each fiber equal weight. `FiberSummary_TotalIntegratedIntensity` sums the signal across all assigned regions. `FiberSummary_TotalVolume_um3` sums the volumes. With no fibers, totals are zero and means and medians are undefined (`NaN`).
- Check `Fiber3D_TouchesImageEdge` and `Fiber3D_FallbackTrace`. The first flags contact with the edge of the acquired volume. The second flags an alternative path. Inspect these traces before interpreting unusually long or short lengths.
- In 2D, `FiberSkeleton` includes paths before length filtering. In 3D, it shows the accepted centerlines. The 2D example saves this image. To keep the enhancement, diagnostic image or report as well, configure **SaveImages** for each output.
- Compare 2D methods in separate runs. Two modules in the same pipeline can write summaries to the same columns. In 3D, custom object names appear as suffixes on summary fields. Give each object set and image a unique name.

## 7. Interpret orientation and alignment

Imagine two groups with the same number of fibers. One group runs horizontally and the other vertically. Overall alignment can be close to zero even when the fibers in each group are well aligned. Look at the distribution of angles before concluding that the network has become less organized.

**Individual fibers in 2D.** `Fiber_Orientation` describes the principal axis of the path. Horizontal is 0°, vertical is 90° and Y increases downward. Either end of a fiber can be the starting point, so 0° and 180° represent the same axis. `FiberSummary_AlignmentCoefficient` gives each valid orientation equal weight. It approaches 1 when the axes agree. If the orientations cancel out, the mean axial orientation and `FiberSummary_OrientationSD` are undefined.

**The 2D image.** The fast Fourier transform (FFT) estimates orientation from the distribution of power in the original signal. The red line marks the weighted axial mean. The tallest bar can fall at a different angle. In all three runs in section 2, `FiberFFT_Orientation` was 58.05° and `FiberFFT_Alignment` was 0.530. Changing the segmentation left the input to the FFT unchanged.

FFT is off in a new module and on in the 2D examples. The default range is 0.02 to 0.45 cycles per pixel. Raising **FFT minimum frequency** reduces the contribution of broad background variations. Lowering **FFT maximum frequency** excludes fine detail and some noise. With **Within objects**, the plugin exports measurements for each region separately. `FiberFFTReport` and `FiberFFTDistribution` still show the whole field. Mask edges can affect the orientation estimate.

**Paths in 3D.** `Fiber3D_Azimuth_deg` describes the direction of the axis projected onto the XY plane. `Fiber3D_Inclination_deg` gives the signed angle relative to that plane. A fiber parallel to Z has an inclination of 90° and an undefined azimuth. A single direction summarizes the whole path, even when it curves. Avoid taking the arithmetic mean of azimuths.

## 8. Understand the processing steps and document your analysis

### How the plugin turns an image into measurements

1. **Select the signal.** The module uses the area inside the image mask and excludes nonfinite values. With **Within objects**, it processes each region separately. It retains the input signal for intensity measurements.
2. **Enhance and segment.** The Sato filter highlights elongated structures at the selected widths. A threshold defines the mask. In 2D, closing and area filtering can change how branches connect. If you supply a mask, the module skips thresholding.
3. **Trace paths.** In 2D, local maxima in the distance to the background provide starting points. Paths extend in both directions inside the mask. In 3D, the module extracts centerlines, organizes the branches into a graph and uses the physical spacing between voxels to assess continuity.
4. **Resolve junctions.** Local direction helps the module decide which way to continue at a crossing. In 2D, paths that share a long stretch can be split to assign that stretch to one fiber. In ridge mode, the intensity profile helps distinguish two nearby ridges. Saturated or missing signal can leave fiber identity uncertain.
5. **Divide the mask and measure.** After length filtering, the accepted centerlines guide the division of the mask. Distance and changes in intensity influence the boundaries. In 2D, local direction also contributes. Pixels from a rejected short branch may be assigned to a neighboring region if the two are connected.

### Two cases to check in the original image

**Why did the program pick up one faint fiber and miss another just as dim?** In 2D directional hysteresis, the higher threshold identifies possible starting points. The lower threshold lets the trace continue into weak signal if the direction agrees. A dim stretch attached to a bright fiber can enter the mask while an isolated fiber of the same intensity stays out. Check both cases if treatment changes the brightness of the label.

**How does the plugin separate two curved fibers that touch?** Picture a U-shaped fiber. Its geometric center might lie in the empty space between its arms. That’s why the plugin uses whole centerlines to divide the region. If two lines appear to run together, check the intensity across them in several places. A persistent dip between two peaks supports the interpretation that there are two fibers. Saturation can make them impossible to distinguish.

### Before you run a batch

Repeat the inspection in representative fields from each group, including those with the weakest signal. Save the `.cppipe` pipeline, calibration, channel, preprocessing details and example overlays. Document ambiguous cases. Keep the analysis criteria comparable across groups.

If the treated group appears to have shorter fibers, revisit the dim regions. When one trace stops where the signal fades and another begins just beyond it, fragmentation could still explain the result. Check for these breaks before attributing the difference in length to treatment.

### How to cite the hysteresis modes

When reporting your analysis, give the software name and version (**IdentifyFibers 1.0**), the image dimensionality and the exact option you selected. Each option below names a combination of steps specific to this plugin.

The plugin applies the criterion described by **Otsu (1979)** to positive Sato responses. If any fall below the first threshold, it applies Otsu again to that subset to estimate the lower threshold. **Canny (1986)** described using two thresholds to follow edges. **Steger (1998, Section 3.1)** described linking points along a line using local direction. These papers provide methodological background. IdentifyFibers uses its own rules to select and connect fiber segments.

- **Directional hysteresis** in 2D accepts weak signals connected to a strong signal by steps that follow the local fiber direction.
- **Ridge hysteresis** in 2D also examines intensity profiles in the input image. If two peaks are separated by a dip, it restricts mask growth to help preserve that separation.
- **Sato + hysteresis** in 3D propagates the mask through each voxel’s 26 neighbors without requiring local alignment at this step. **Sato + ridge hysteresis** also considers local contrast and physical spacing when looking for faint stretches or neighboring ridges.

### References

IdentifyFibers 1.0 is an independent Python implementation that combines Sato enhancement with tracing inspired by FIRE (*Fiber Extraction*). The original FIRE method informed the tracing strategy. Numerical equivalence to CT-FIRE has not been established.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Tests and limitations](../VALIDATION.md) · [Credits](../NOTICE.txt) · [FIRE license](../LICENSE_FIRE.txt)
