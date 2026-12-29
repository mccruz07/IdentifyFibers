# IdentifyFibers 1.0.1

[Português](README.pt-BR.md) · **English** · [Español](README.es.md)

Measure fiber paths in 2D images and calibrated 3D volumes using **CellProfiler 4.2.8**. Each accepted fiber has a centerline for geometry and an exclusive region for measuring signal.

[Download only the plugin](docs/downloads/IdentifyFibers-1.0.1-Plugin.zip) · [manual on GitHub](docs/manual.en.md) · [v1.0.1](RELEASE.md) · [CITATION.cff](CITATION.cff)

This version uses image filters, intensity profiles and geometric rules. It runs locally with the libraries in CellProfiler. It needs no trained model, extra installation or MATLAB. You can supply a separate score map. For a workflow without machine learning at any stage, use the raw microscopy channel or a mask obtained by thresholding.

**Open the guide offline.** After extracting the full package, open `docs/index.html` in a browser. Read the [manual on GitHub](docs/manual.en.md).

![Collagen image in CellProfiler showing colored fiber regions, centerlines and the measurement table](docs/assets/representative.png)

*How to read the figure.* Pick one fiber in the original image and follow its colored line in **Centerlines**. For length, check that the line reaches both ends. For intensity, look at **Fiber regions**. Has the region picked up part of a neighboring fiber? The screenshot shows 79 objects. The examples below use different images.

## Install the plugin

1. Extract the ZIP. Keep `identifyfibers.py` and the complete `identifyfibers_engine` folder together inside `active_plugins`.
2. In CellProfiler preferences, set **Plugins Directory** to the folder containing both items and restart CellProfiler.
3. Look for **IdentifyFibers** under **Object Processing**. If you already use other plugins, copy both items into your existing plugins folder and restart. Keep any previous version elsewhere.

## Try an example

Open one pipeline and add **only the image in the same row** to the **Images** module. Choose an empty output folder, inspect the overlay in **Test Mode**, then run **Analyze Images** to write the CSV files.

| I want to try | Pipeline | Image | Expected result |
|---|---|---|---|
| A 2D image | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objects, mean centerline length 45.502 px on Linux |
| Two nearby fibers | [Fiber2D_contact.cppipe](demo/Fiber2D_contact.cppipe) | [Approach.tif](examples/Contact/input/Approach.tif) | 2 refitted traces |
| A Z-stack | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 paths measuring 19.25, 20.50 and 23.68 µm |

Use these values to check your installation. Before analyzing your own images, measure the width of an isolated fiber. For 3D images, also check the pixel size and Z spacing. The demo calibration applies to the example stack.

[2D threshold](docs/manual.en.md#2-choose-the-scale-and-threshold-in-2d) · [3D calibration](docs/manual.en.md#3-calibrate-a-z-stack) · [Troubleshooting](docs/manual.en.md#5-troubleshoot-what-you-see) · [CSV columns](docs/manual.en.md#6-choose-the-measurement-that-answers-your-question) · [How to cite the hysteresis modes](docs/manual.en.md#how-to-cite-the-hysteresis-modes)

## Choose a method

| Choose a method | Start here | Example to inspect |
|---|---|---|
| Dense collagen or bundles | Ridge hysteresis | [2D](examples/Contact/README.md) |
| Nearby parallel ridges | Ridge + transverse support | [Compare](examples/Checks/README.md) |
| Sparse microtubules or crossings | Coherence hysteresis · Oriented tracks | [IRM](examples/Tracks/README.md) |
| Fading curve in a Z-stack | Sato + ridge hysteresis · Sato + continuity | [3D](examples/Review3D/Inspect.html) |

Check the original signal in consecutive slices. The centerline can pass through a crossing while every labeled pixel still belongs to one region. Neither observation establishes biological identity on its own.

## Which column should I use?

| Question | 2D image | 3D volume |
|---|---|---|
| How long is the fiber along its curve? | `Fiber_CenterlineLength` in px | `Fiber3D_PathLength_um` in µm |
| What is its mean apparent width? | `Fiber_WidthMean` in px | `Fiber3D_ApparentWidth_um` in µm |
| What is the mean intensity in the region? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Watch out for `Fiber_Length`.** It measures the major axis of the 2D region. For a curved fiber, this can differ considerably from the path length. If a bundle appears as one bright band, the image may not reveal how many fibers it contains.

## Reference release

The software version and settings revision are independent. Version 1.0.1 uses revision 18. Move previous copies out of the plugins folder and save an upgraded pipeline under a new name. Use different object and output image names for each instance. Renaming or reordering modules can change the exported summary column names.

The analysis code is preserved from 1.0.1rc12. Linux runs are documented. Native macOS and Windows checks for this release are pending. [VALIDATION.md](VALIDATION.md) · [Study in Portuguese](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Software citation

Cite the exact plugin version, the CellProfiler version and the selected tracing method. The Sato modes use tracing inspired by FIRE. The alternative Oriented tracks detector works in 2D. Include the voxel calibration for volumes.

IdentifyFibers contributors. *IdentifyFibers* (1.0.1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)
