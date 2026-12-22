# 2D segmentation

[Overview](en-home.md)　/　[Português](pt-2d.md) · [Español](es-2d.md) · **English**

In the original image, measure across several isolated fibers at right angles to their long axes. If the fibers you want to measure are 2–5 px wide, try that range. Using the width of an entire bundle can make it harder to separate the fibers within it.

![Width is measured across a fiber. Path length follows its curve. A brief crossing differs from a shared segment](../assets/geometry.en.svg)

### Start with four settings

The defaults below apply to a newly added module. The width settings guide enhancement. Measured widths can fall outside this range.

| Setting | Default | What happens when you change it |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Raising it gives fine structures less weight. Lowering it can recover thin fibers along with noise. Below 1 px, the finest filter scale stays the same. |
| **Maximum expected fiber width** | 8 px | Raising it favors broad structures and can merge neighbors. Lowering it helps keep fibers apart but can miss thick fibers. |
| **Threshold correction factor** | 1 | Lowering it includes dim stretches and more background. Raising it removes background and can shorten fiber tips. Check for both effects. |
| **Minimum fiber length** | 15 px | Raising it removes short paths, including real branches. Lowering it keeps more fragments. This filter acts after tracing. |

### When to switch methods

Start with **Otsu** under **Threshold method**. If the mask includes background, compare it with **Li**. If you can follow a fiber through a dim stretch, try **Directional hysteresis**. For two nearby ridges or a curve that fades, try **Ridge hysteresis**. Both hysteresis methods use stronger signal to help retain weaker signal. The correction factor applies to both thresholds. [How to cite the hysteresis modes](en-cite.md).

**Manual** sets a cutoff on the normalized enhancement scale from 0 to 1. The default is 0.15. **Percentile** uses a position in the distribution of enhancement values and defaults to the 75th percentile. Higher settings are more selective. The 75th percentile does not mean that 75% of fibers will be kept.

[Getting started](en-start.md) · [Overview](en-home.md) · [Compare methods](en-compare.md)
