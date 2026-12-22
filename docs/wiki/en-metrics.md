# Measurements and CSV

[Overview](en-home.md)　/　[Português](pt-metrics.md) · [Español](es-metrics.md) · **English**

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

[Troubleshooting](en-troubleshoot.md) · [Overview](en-home.md) · [Orientation and FFT](en-orientation.md)
