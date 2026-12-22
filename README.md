# IdentifyFibers 1.0

[Português](README.pt-BR.md) · **English** · [Español](README.es.md)

Trace fibers in a microscopy image or Z-stack and measure the length, apparent width, orientation and intensity of each object. IdentifyFibers combines Sato enhancement with tracing inspired by FIRE. It runs in **CellProfiler 4.2.8** using the libraries that come with CellProfiler. No MATLAB installation is needed.

**[Wiki em português](docs/wiki/pt-home.md) · [Wiki en español](docs/wiki/es-home.md) · [Wiki in English](docs/wiki/en-home.md)**

Extract the ZIP and open `docs/index.html` in your browser to search, compare traces and calculate 3D spacing.

[Manual em português](docs/manual.pt-BR.md) · [English manual](docs/manual.en.md) · [Manual en español](docs/manual.es.md)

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
| A 2D image | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objects, mean path length of 45.502 px |
| A Z-stack | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 paths measuring 19.25, 20.50 and 23.68 µm |

Use these values to check your installation. Before analyzing your own images, measure the width of an isolated fiber. For 3D images, also check the pixel size and Z spacing. The demo calibration applies to the example stack.

[2D threshold](docs/manual.en.md#2-choose-the-scale-and-threshold-in-2d) · [3D calibration](docs/manual.en.md#3-calibrate-a-z-stack) · [Troubleshooting](docs/manual.en.md#5-troubleshoot-what-you-see) · [CSV columns](docs/manual.en.md#6-choose-the-measurement-that-answers-your-question) · [How to cite the hysteresis modes](docs/manual.en.md#how-to-cite-the-hysteresis-modes)

## Which column should I use?

| Question | 2D image | 3D volume |
|---|---|---|
| How long is the fiber along its curve? | `Fiber_CenterlineLength` in px | `Fiber3D_PathLength_um` in µm |
| What is its mean apparent width? | `Fiber_WidthMean` in px | `Fiber3D_ApparentWidth_um` in µm |
| What is the mean intensity in the region? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Watch out for `Fiber_Length`.** It measures the major axis of the 2D region. For a curved fiber, this can differ considerably from the path length. If a bundle appears as one bright band, the image may not reveal how many fibers it contains.

## Upgrading

Version 1.0 uses module revision 16 and opens earlier pipelines. Check the dimensionality and calibration, then save a copy. To verify the plugin files, run `python verify_package.py` from the package root.

[Tests and limitations](VALIDATION.md) · [Changes](CHANGELOG.md) · [FIRE attribution and reference](NOTICE.txt) · [BSD license](LICENSE) · [FIRE license](LICENSE_FIRE.txt)
