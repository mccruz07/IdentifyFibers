# Understand the processing steps and document your analysis

[PT](pt-methods.md) · [ES](es-methods.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/methods/)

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



**[How to cite](en-cite.md)**

---

[Orientation and FFT](en-orientation.md) · [How to cite →](en-cite.md)
