# Run your first example

[PT](pt-start.md) · [ES](es-start.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/start/) · [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases)

**Mário Costa Cruz and contributors · Research microscopy** · [Privacy](../privacy.en.md)

**How to get and verify the plugin.** On [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases), choose `2.0.0rc1` to test pre-analysis or `1.0.1` to reproduce the previous reference. Under **Assets**, choose the file ending in `-Plugin.zip`. The **Source code** archives are automatic snapshots of the repository. The examples below use release candidate 2.0.0rc1.

Before extracting the ZIP, compare its SHA-256 digest with the line for your version. Stop if they differ. A digest checks file integrity. It is not a digital signature.

```text
869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd  IdentifyFibers-1.0.1-Plugin.zip
4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002  IdentifyFibers-2.0.0rc1-Plugin.zip
```

Run one of these commands in the folder containing your ZIP. Adjust the file name if you use 1.0.1.

| System | SHA-256 |
|---|---|
| macOS | `shasum -a 256 IdentifyFibers-2.0.0rc1-Plugin.zip` |
| Windows PowerShell | `Get-FileHash .\IdentifyFibers-2.0.0rc1-Plugin.zip -Algorithm SHA256` |
| Linux | `sha256sum IdentifyFibers-2.0.0rc1-Plugin.zip` |

**Start with three simulated fibers.** When you raise the threshold, the dimmest one is likely to disappear first. Follow each one from end to end.

1. Unzip the package. Under **Preferences → Plugins Directory** select `active_plugins`. Keep `identifyfibers.py`, `estimatefiberwidths.py` and the complete `identifyfibers_engine` folder together. Remove older copies and restart CellProfiler.
2. Open [Run.cppipe](../../examples/QuickStart/2D/Run.cppipe). In **Images** add only [Field.tif](../../examples/QuickStart/2D/input/Field.tif). Select an empty output directory.
3. Enter **Test Mode**. Turn on the eye icon and click **Step** until **IdentifyFibers** runs. With **Parameter setup → Estimate per image**, look for three paths, including the dimmest fiber.
4. Exit test mode and click **Analyze Images**. In `Image.csv`, check the `FiberSetup_*` columns. In `Fibers.csv` each row describes one object.

**[EstimateFiberWidths · How did the plugin choose this range?](en-preanalysis.md)**

For a compatibility check, open [Fiber2D_demo](../../demo/Fiber2D_demo.cppipe) with [2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). That Otsu example uses fixed widths and produced 105 objects on Linux. The collagen screenshot below shows a different field.
To build your own pipeline, define the channel in **NamesAndTypes**, then add **Object Processing → IdentifyFibers**. Select a grayscale channel with bright fibers on a dark background. Add **ExportToSpreadsheet** to write tables and **SaveImages** for any images you want to keep.

### Look at the image before you check the count

![CellProfiler display showing the original image, enhanced image, fiber regions, centerlines and measurements](../assets/representative.png)

*An example from a different field.* This screenshot shows 79 objects with expected widths set to 1–4 px.

| Panel | What to check |
|---|---|
| **Input fiber image** | Where does the fiber start and end? Can you see a dark gap between neighboring fibers? |
| **Sato enhancement** | Can you still see the dim stretch? Did two nearby fibers become one band? |
| **Centerlines** | Does the colored line reach the right endpoint after the crossing? |
| **Fiber regions** | Does each region follow its centerline, or does it include part of a neighboring fiber? |

A centerline can follow a fiber correctly even when the region extends too far. This can change the intensity assigned to the fiber while leaving its length unchanged. The displayed count includes the entire analysis area, even when you zoom in.

---

[Overview](en-home.md) · [Width survey →](en-preanalysis.md)
