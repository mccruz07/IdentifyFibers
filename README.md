# IdentifyFibers 2.0.0rc1

[Português](README.pt-BR.md) · **English** · [Español](README.es.md)

Trace fibers and measure their geometry and intensity in 2D images and calibrated 3D volumes with **CellProfiler 4.2.8**. A new module estimates the working range of fiber widths from the grayscale channel. You choose the shortest path relevant to your question. The plugin runs locally without training, model downloads or extra libraries.

**Pre-release · Mário Costa Cruz and contributors · Research microscopy**

[GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases) · [SHA-256](SHA256SUMS.txt) · [Privacy](docs/privacy.en.md) · [User guide](docs/manual.en.md) · [Release notes](RELEASE.md) · [CITATION.cff](CITATION.cff)

Choose `2.0.0rc1` to test pre-analysis or `1.0.1` for the previous reference. Under **Assets**, select the `-Plugin.zip` file and check its SHA-256 digest before extraction.

[Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/) · [Browse topics on GitHub](docs/wiki/en-home.md) · [Publishing to GitHub Pages](PUBLICAR.md)

To view this candidate before publication, open `docs/en/index.html` in the full package. Under **Measurements and CSV**, open `Image.csv` to review the widths used for each field. The data stay in your browser.

Open `Start.html` in the compact package. **[Compare 12 results on one annotated field](docs/assets/Compare.html)**

![Three simulated fibers. The cyan rings mark 57 profiles, giving a median apparent width of 7.24 pixels and a working range of 1–13 pixels.](docs/assets/preview2d.png)

## Install the plugin

1. Unzip the package. Keep `identifyfibers.py`, `estimatefiberwidths.py` and the complete `identifyfibers_engine` folder together inside `active_plugins`. Move older copies elsewhere.
2. Set **Plugins Directory** to that folder in CellProfiler preferences. Restart the application.
3. Find **IdentifyFibers** under **Object Processing**. The optional **EstimateFiberWidths** module appears under **Measurement**.

## Test one image

Open [Run.cppipe](examples/QuickStart/2D/Run.cppipe). Add only [Field.tif](examples/QuickStart/2D/input/Field.tif) to **Images**. Choose an empty output directory. In **Test Mode**, step through IdentifyFibers. Expect **three paths**. Exit test mode and run **Analyze Images** for CSV output.

| Goal | What to do |
|---|---|
| Get a first result | Leave **Parameter setup → Estimate per image** on. Select the channel and set minimum length. |
| Check the sampled sites | Try [Preview.cppipe](examples/QuickStart/2D/Preview.cppipe) with the same image. Each cyan ring marks one cross section. |
| Compare groups at the same scale | Run **IdentifyFibers** on a representative field in **Test Mode**, reselect the module and click **Fix last estimate**. Save a copy of the pipeline and check both groups. |
| Try 3D or a separate reference | See [all eight examples](examples/QuickStart/README.md). For a volume, enter the actual voxel spacing. |

Inspect dim ends, bundles and crossings. Use `FiberSetup_Fallback` to flag fields where estimation failed. Width selection can affect which fibers enter the analysis. The optical width includes blur.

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

![Collagen image in CellProfiler showing colored fiber regions, centerlines and the measurement table](docs/assets/representative.png)

*How to read the figure.* Pick one fiber in the original image and follow its colored line in **Centerlines**. For length, check that the line reaches both ends. For intensity, look at **Fiber regions**. Has the region picked up part of a neighboring fiber? The screenshot shows 79 objects. The examples below use different images.

## Upgrading from 1.0.1

This is a test candidate. Settings revision 19 opens older pipelines in **Fixed widths** and preserves their existing settings. To opt in, select **Estimate per image** on a grayscale input. Save as a new file. Linux command-line runs were verified. Native macOS and Windows testing remains open.

[VALIDATION.md](VALIDATION.md) · [RELATORIO.md](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Software citation

Cite the exact plugin version, the CellProfiler version and the selected tracing method. The Sato modes use tracing inspired by FIRE. The alternative Oriented tracks detector works in 2D. Include the voxel calibration for volumes.

Mário Costa Cruz and contributors. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)
