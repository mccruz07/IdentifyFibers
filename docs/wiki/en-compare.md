# Compare methods

[Overview](en-home.md)　/　[Português](pt-compare.md) · [Español](es-compare.md) · **English**

Use the image from your first example. Run [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../../demo/Fiber2D_hysteresis.cppipe) and [demo/Fiber2D_ridge.cppipe](../../demo/Fiber2D_ridge.cppipe) in separate output folders.

| Method | Objects | Mean path length | Coverage |
|---|---:|---:|---:|
| Otsu | 105 | 45.502 px | 77.6% |
| Directional hysteresis | 221 | 48.094 px | 81.2% |
| Ridge hysteresis | 225 | 36.112 px | 65.7% |

**Follow the band that slopes down from left to right.** Where the Otsu trace breaks, can you see a signal in the original image? Zoom in and compare the route each method followed.

![Compare the diagonal fiber across the three thresholding methods](../assets/compare.png)

*All four panels show the same crop. Colors distinguish paths within a panel and can change between methods. The table summarizes the entire field.*

Which method would you choose? Go back to the three places you marked. The result with 225 objects might include fibers you missed before, or it might split long fibers into pieces. Follow each line from end to end and look for connections across the background.

**Geometric coverage** is the percentage of pixels in the mask skeleton that lie within 2 px of an accepted path. When the method changes the mask, the reference skeleton changes too. Two paths can switch identities at a crossing and still give high coverage. Use `FiberUncoveredSkeleton` to find areas worth checking. The 2 px tolerance applies only to this diagnostic. It sets no minimum distance between fibers.

[2D segmentation](en-2d.md) · [Overview](en-home.md) · [3D calibration](en-3d.md)
