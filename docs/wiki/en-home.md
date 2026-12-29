# Overview

[PT](pt-home.md) · [ES](es-home.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/) · [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases)

You want to know whether a treatment made the fibers shorter. The staining is also dimmer in the treated sample. If the software loses the signal halfway along a fiber, it may count two short fragments. **How can you tell a shorter fiber from a broken trace?**

Pick an isolated fiber, a dim stretch and a crossing. Mark where you expect each fiber to end. Return to the same three places every time you change a setting. The control names in this guide match CellProfiler 4.2.8.

Select the grayscale channel and check which minimum path length is meaningful for your question. A new **IdentifyFibers** module uses **Estimate per image** to measure apparent widths and set its filter range. It starts with **Ridge hysteresis** in 2D and **Sato + ridge hysteresis** in 3D.

This version uses image filters, intensity profiles and geometric rules. It runs locally with the libraries in CellProfiler. It needs no trained model, extra installation or MATLAB. You can supply a separate score map. For a workflow without machine learning at any stage, use the raw microscopy channel or a mask obtained by thresholding.

We tested this candidate with CellProfiler 4.2.8 on Linux. Native tests on Windows and macOS are pending. Pipelines from 1.0.1 keep their detector and fixed widths. Save any changes in a new file.



- [Getting started](en-start.md)
- [Width survey](en-preanalysis.md)
- [2D segmentation](en-2d.md)
- [Compare methods](en-compare.md)
- [3D calibration](en-3d.md)
- [Regions and masks](en-masks.md)
- [Troubleshooting](en-troubleshoot.md)
- [Measurements and CSV](en-metrics.md)
- [Orientation and FFT](en-orientation.md)
- [Processing steps](en-methods.md)
- [How to cite](en-cite.md)
- [Privacy](en-privacy.md)

---

[Privacy](en-privacy.md) · [Getting started →](en-start.md)
