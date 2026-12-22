# Getting started

[Overview](en-home.md)　/　[Português](pt-start.md) · [Español](es-start.md) · **English**

You want to know whether a treatment made the fibers shorter. The staining is also dimmer in the treated sample. If the software loses the signal halfway along a fiber, it may count two short fragments. **How can you tell a shorter fiber from a broken trace?**

Pick an isolated fiber, a dim stretch and a crossing. Mark where you expect each fiber to end. Return to the same three places every time you change a setting. The control names in this guide match CellProfiler 4.2.8.

1. Extract the package. In CellProfiler preferences, select `active_plugins` as your plugins folder. Keep `identifyfibers.py` and the `identifyfibers_engine` folder together. Restart CellProfiler.
2. Open [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe). In **Images**, add only [tests/fixtures/2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). Choose an empty output folder.
3. Enter **Test Mode**. Turn on the display for **IdentifyFibers** and click **Step** until you see the result. Inspect the three places you chose.
4. Exit test mode and run **Analyze Images**. Open `Image.csv` for the summary and `Fibers.csv` to examine individual paths. Expect **105 objects** with a mean path length of **45.502 px** in this example.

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

[Overview](en-home.md) · [2D segmentation](en-2d.md)
