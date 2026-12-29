# Interpret orientation and alignment

[PT](pt-orientation.md) · [ES](es-orientation.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/orientation/)

Imagine two groups with the same number of fibers. One group runs horizontally and the other vertically. Overall alignment can be close to zero even when the fibers in each group are well aligned. Look at the distribution of angles before concluding that the network has become less organized.

**Individual fibers in 2D.** `Fiber_Orientation` describes the principal axis of the path. Horizontal is 0°, vertical is 90° and Y increases downward. Either end of a fiber can be the starting point, so 0° and 180° represent the same axis. `FiberSummary_AlignmentCoefficient` gives each valid orientation equal weight. It approaches 1 when the axes agree. If the orientations cancel out, the mean axial orientation and `FiberSummary_OrientationSD` are undefined.

**The 2D image.** The fast Fourier transform (FFT) estimates orientation from the distribution of power in the original signal. The red line marks the weighted axial mean. The tallest bar can fall at a different angle. In all three runs in section 2, `FiberFFT_Orientation` was 58.05° and `FiberFFT_Alignment` was 0.530. Changing the segmentation left the input to the FFT unchanged.

FFT is off in a new module and on in the 2D examples. The default range is 0.02 to 0.45 cycles per pixel. Raising **FFT minimum frequency** reduces the contribution of broad background variations. Lowering **FFT maximum frequency** excludes fine detail and some noise. With **Within objects**, the plugin exports measurements for each region separately. `FiberFFTReport` and `FiberFFTDistribution` still show the whole field. Mask edges can affect the orientation estimate.

**Paths in 3D.** `Fiber3D_Azimuth_deg` describes the direction of the axis projected onto the XY plane. `Fiber3D_Inclination_deg` gives the signed angle relative to that plane. A fiber parallel to Z has an inclination of 90° and an undefined azimuth. A single direction summarizes the whole path, even when it curves. Avoid taking the arithmetic mean of azimuths.

---

[Measurements and CSV](en-metrics.md) · [Processing steps →](en-methods.md)
