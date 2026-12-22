# Processing steps

[Overview](en-home.md)　/　[Português](pt-methods.md) · [Español](es-methods.md) · **English**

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

[Orientation and FFT](en-orientation.md) · [Overview](en-home.md) · [How to cite](en-cite.md)
