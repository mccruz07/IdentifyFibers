# Choose the scale and threshold in 2D

[PT](pt-2d.md) · [ES](es-2d.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/2d/)

**Before working on small crops**, try a reference with more isolated fibers at the same sampling. Only 22.2% of 12,641 skin patches acquired by second harmonic generation supported estimation. Automatic setup reduced overlap with annotated area. Where available, inspect full fields and test transfer of the range to the crops.

**Inspect the edges.** We divided three UW–LOCI collagen images into nonoverlapping crops. The survey found enough profiles in all 24 crops of 128 × 128 px and in 54 of 96 crops of 64 × 64 px. Even with widths from the entire field, centerlines agreed less closely with the annotations in the smaller crops. If fibers cross the region of interest, retain the surrounding image while tracing. Document how you handle objects that cross its edge.

Inspect the rings on isolated fibers in the analysis channel. If most land on bundles or bright spots, measure across a few isolated fibers. For example, if their widths are 2–5 px, try those bounds in **Fixed widths**.

![Width is measured across a fiber. Path length follows its curve. A brief crossing differs from a shared segment](../assets/geometry.en.svg)

**[Compare traces](en-compare.md)**

### Four settings that change your result

Choose **Fixed widths** to see the width settings. The table gives their initial values in 2D. With **Estimate per image**, the range can change. Open **Show advanced settings** for the threshold correction and scale count where applicable. Measured widths may lie outside the filter range.

| Setting | Default | What happens when you change it |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Raising it gives fine structures less weight. Lowering it can recover thin fibers along with noise. Below 1 px, the finest filter scale stays the same. |
| **Maximum expected fiber width** | 8 px | Raising it favors broad structures and can merge neighbors. Lowering it helps keep fibers apart but can miss thick fibers. |
| **Threshold correction factor** | 1 | Lowering it includes dim stretches and more background. Raising it removes background and can shorten fiber tips. Check for both effects. |
| **Minimum fiber length** | 15 px | Raising it removes short paths, including real branches. Lowering it keeps more fragments. In Coherence hysteresis it also changes background estimation. |

### When to switch methods

Start with **Ridge hysteresis** under **Threshold method**. Compare **Otsu** or **Li** for a uniform background. Try **Directional hysteresis** when you see a dim continuation. The correction factor scales both thresholds in all three 2D hysteresis modes. [How to cite the hysteresis modes](#how-to-cite-the-hysteresis-modes).

[Oriented tracks](../../examples/Tracks/README.md)

**Does a trace switch to a neighboring filament?** Open **IRM_Oriented.cppipe**. Add only the already inverted TIFF from **examples/IRM/input**. Run **IRM_Coherence.cppipe** on the same field in a different directory. The Linux controls return 80 and 71 objects, respectively, for 65 annotated masks. Use counts to check installation. Follow the two ends of one microtubule to check identity.

Choose **Oriented tracks** in **Threshold method**. Measure width across an isolated filament. Increasing the widths favors thicker structures and may merge neighbors. Increasing **Minimum fiber length** also lengthens the filter and can hide bends. Reduce it for short fibers, then look for new fragments. **Maximum crossing deflection** limits changes in direction. Increase it cautiously when paths stop at bends. Change one setting at a time and verify on separate images.

Under **Show advanced settings**, enable **Create a 2D tracing review image?**. White marks shared center pixels. Each region pixel still has one owner. **Fiber_SharedCenterPixels** counts the distinct pixels an accepted path shares with other accepted paths. **FiberEvidence_CrowdedGroups** counts competing groups with over 16 tips where additional joining was skipped. Zero does not guarantee correct identities.

**Are there many short tracks in the granular background?** Try **Coherence hysteresis** on isolated bright filaments. Follow a short fiber and two neighboring fibers before and after the change. This option worked well on [inverted microtubule images](../../examples/IRM/README.md). It often missed real signal in collagen and actin networks. A lower count alone cannot distinguish removal of background from loss of fibers.

In this mode, **Minimum fiber length** also sets the scale for estimating the background and the span used to estimate direction. Changing it can move the boundary of a surviving object. Intensities come from the input. If you invert the image, the measurements refer to that inverted image.

**Manual** sets a cutoff on the normalized enhancement scale from 0 to 1. The default is 0.15. **Percentile** uses a position in the distribution of enhancement values and defaults to the 75th percentile. Higher settings are more selective. The 75th percentile does not mean that 75% of fibers will be kept.

### Checking a contact in 2D

When collagen bundles touch, the mask may look right even if the trace from one bundle ends on the other. Choose two ends before the contact and follow each one to the opposite side. Compare the input, centerlines and regions. A projection can bring fibers at different depths together.

Run **Ridge hysteresis** and save the result. In a copy of the pipeline select **Threshold method → Ridge + contact check**, leaving other settings unchanged. The plugin looks for four arms and two distinguishable intensity profiles through the contact. When the evidence supports two paths it refits them within the mask. Check the ends again. Object numbers can change between runs.

- **Fiber_ContactRefined** is 1 for a refitted trace. A 0 also occurs when the contact was unresolved.
- **Fiber_SharedCenterlineFraction** is the fraction of distinct center pixels also visited by another accepted trace within the same parent. A true crossing can yield a positive value. Parallel fibers can switch identity without sharing a pixel.

Both **Ridge + contact check** and **Ridge + transverse support** export these two columns. Use them for review. Removing all marked traces could eliminate real crossings. Record the mode and use consistent review criteria across groups.

Open the [contact example](../../examples/Contact/README.md) to compare two distinguishable sources with coincident signals.

### When a cross section can separate two fibers

Follow two collagen fibers that run side by side. Look across the bundle in the input image. Can you see two intensity peaks with a dip between them? If the dip persists along the bundle, try [Ridge + transverse support](../../demo/Fiber2D_transverse.cppipe) under **Threshold method** in a copy of the pipeline. Keep the width range, correction factor and minimum length fixed. Check whether each line reaches the expected endpoints and stays within its own object.

Include a faint, narrow fiber in your review. The same rule that detects a valley can thin the mask or remove a dim neighbor. In the actin fields, fewer pairs kept both labels. If your question concerns how much tissue is occupied by fibers, measure area agreement on annotated regions before choosing a mode.

In the supplied 2D image, **Ridge hysteresis** finds 225 objects and transverse support finds 224. Similar counts can hide different boundaries. [Compare regions and centerlines](../../tools/COMPARE.md).

---

[Width survey](en-preanalysis.md) · [Compare methods →](en-compare.md)
