# Choose the measurement that answers your question

[PT](pt-metrics.md) · [ES](es-metrics.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/metrics/)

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

**[Compare 12 results on one annotated field](../assets/Compare.html)**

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



[Review a batch](https://mccruz07.github.io/IdentifyFibers/en/metrics/#survey)

---

[Troubleshooting](en-troubleshoot.md) · [Orientation and FFT →](en-orientation.md)
