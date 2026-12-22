# How to cite

[Overview](en-home.md)　/　[Português](pt-cite.md) · [Español](es-cite.md) · **English**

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

[Tests and limitations](../../VALIDATION.md) · [Credits](../../NOTICE.txt) · [FIRE license](../../LICENSE_FIRE.txt)

[Processing steps](en-methods.md) · [Overview](en-home.md)
