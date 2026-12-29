# Troubleshoot what you see

[PT](pt-troubleshoot.md) · [ES](es-troubleshoot.md) · **EN**

[Overview](en-home.md) · [Interactive guide](https://mccruz07.github.io/IdentifyFibers/en/troubleshoot/)

### Did the survey have enough support?

At least three valid profiles are required. In 2D single peaks must outnumber double peaks. These rules guard against sparse samples and poorly separated neighbors. Multiple profiles can come from a single fiber.

- **Fallback** means per-image setup used the standard range of 1–8 px in 2D or 0.5–2 µm in 3D. Check the channel and contrast before accepting this result.
- If the fallback falls entirely outside the lateral sampling or field size of a volume, analysis stops. An unsupported reference also stops analysis. Check units, select a different field or enter fixed widths.
- **Fix last estimate** appears after a supported estimate in **IdentifyFibers** itself in **Test Mode**. Run it again if you changed a setting. The preview only exports measurements.

Check the same places before and after each change. Set **Show advanced settings?** to **Yes** to see more controls. Hiding them preserves the values you set.

| What you see | What to try first | What to check next |
|---|---|---|
| A trace stops while the fiber is still visible | Compare the enhancement with the original image. Try hysteresis before lowering the minimum length. | Does the recovered path follow the signal? Does any connection cross a gap with no signal? |
| Two parallel fibers form one broad band | Inspect intensity profiles across the fibers at several points. In 2D, try setting **Closing radius** to 0. | If you keep seeing two peaks, try the ridge method. If you see only one, record the separation as uncertain. |
| Two colors follow the same fiber | Follow each color to both ends. In 3D, scroll through adjacent planes. | A brief overlap may be a crossing. A long shared stretch may indicate a duplicate trace. |
| The centerline looks right, but the region extends into its neighbor | In 2D, adjust **Direction guidance for object boundaries**. | Check whether the boundary follows the signal. This setting leaves the path and mask-based width unchanged. |
| Many small spots or short paths appear | For isolated spots in 2D, raise the minimum area. For short paths, raise the minimum length. | Check that you kept the short branches you want to measure. |

**How can I speed up a 2D run?** If you need individual lengths and widths only, turn off **Calculate image-based FFT orientation?** and remove any **SaveImages** steps that require its outputs. Keep FFT on for whole-image orientation. Measurements are calculated immediately. Plots are normally drawn on first use. When the input copy and spectrum together exceed 64 MiB, the report is drawn immediately to release those arrays. Time the full pipeline, including any saved images. Downsampling can make nearby fibers indistinguishable. [Timings and checks](../../VALIDATION.md#english)

### Advanced settings

| Setting and default | How to choose |
|---|---|
| **Maximum crossing deflection** · 35° in 2D and 3D | Lower it if a trace switches fibers at a crossing. Raise it if the trace leaves a visible curve. Check another crossing after the change. |
| **Number of enhancement scales** · 4 | More scales sample intermediate widths more closely and take longer. If you set this to 1, the filter uses only the minimum width. |
| **Closing radius** · 1 px | A larger radius fills small gaps and can join neighboring fibers. A smaller one preserves gaps. |
| **Minimum segmented area** · 10 px² | Removes small connected regions before tracing. A short branch attached to a large network counts as part of that network at this stage. |
| **Minimum points for branch direction** · 5 | More points smooth out irregularities. Fewer points follow tight bends more closely but also pick up noise. Local width affects how many points are used. |
| **Direction guidance for object boundaries** · 1 | Raising it encourages the region to grow perpendicular to the path. Lowering it gives distance and intensity more influence. Zero turns off direction weighting. |
| **Lower threshold bound** and **Upper threshold bound** · 0 and 1 | Raise the lower bound to prevent very low automatic thresholds. Lower the upper bound to cap very high thresholds. These settings only affect values outside the limits. |
| **Neighbor search radius** · 30 px | A larger radius includes more centroids and reduces the number of isolated fibers. This only affects neighborhood measurements. |

Except for the deflection angle, the settings in this table apply only to 2D.

### The count can stay the same while measured length changes

Open **Parallel fibers** in the [local comparison](../../examples/Checks/Inspect.html). Both panels contain two objects, but one line stops early. How would that affect a comparison of mean lengths if it happened only in the treated sample?

Select **Show advanced settings?**. Use a copy of your pipeline, keep the same field and change one setting at a time. If you analyze **Within objects**, check the parent boundaries. A fiber that crosses one may be measured in fragments. [Repeat the examples](../../examples/Checks/README.md).

| What you see | Option to try | What to check on the original image |
|---|---|---|
| A path turns onto the other arm of an X | **Reassess four-arm junctions?** | Follow both sides of the contact. A Y can be a real branch. Review paths with `Fiber_JunctionRefined` equal to 1. |
| One parallel path ends early | **Separate parallel ridges with a valley?** | Look for two peaks separated by a darker band in several cross-sections. A hollow structure can have this profile too. Review `Fiber_ValleyRefined` equal to 1. |
| Aligned tips have faint signal between them | **Link tips across weak signal?** | Include an actual break as a control. Blur from two separate tips can mimic continuity. Sort by `Fiber_InferredLength`. |
| Contrast fades progressively along Z | **Compensate for contrast loss with depth?** | Compare shallow and deep planes using a uniformly labeled control if available. Fluorophore abundance may change with depth for biological reasons. |

**Where are the controls?** In 2D the tip and junction checks require a grayscale analysis. The parallel check requires **Ridge hysteresis** or **Ridge + contact check**. Use **Sato + ridge hysteresis** or **Sato + continuity** in 3D. An enabled option stays visible when you close the advanced controls. Recheck stored selections after switching methods and switching back.

**Which length should I use?** In 2D, `Fiber_CenterlineLength` follows the whole path. For a linked object, `Fiber_ObservedLength` sums the observed arcs and `Fiber_InferredLength` measures the connector in pixels. Only observed length counts toward the minimum. A link can give two disconnected regions one ID without adding foreground pixels between them. Keep linking off for analyses requiring connected objects. For length directly supported by the signal, use the observed column and report the inferred fraction separately.

**Width and intensity.** When testing parallel fibers, `Fiber_AssignedWidthMean` estimates width inside the region assigned exclusively to each object. It is twice the mean distance to the outside of that region at the object's own centerline pixels. A width based on the entire foreground may include a neighbor. Intensity comes from original pixels or voxels. A change in the region boundary can change integrated values.

**How can I check depth compensation?** Detection reduces the contribution of brighter regions toward the dimmer supported end. It also subtracts a consistent background drift if it exceeds the noise envelope. `Fiber3D_DepthLogSlopePerUm` is the slope of log contrast per µm. A negative value indicates fading toward increasing Z. Zero means the algorithm abstained. `Fiber3D_DepthBackgroundRange` reports the range of the applied background offset in image intensity units. Estimates are shared within an analysis region and repeated on the corresponding object rows. Avoid counting those rows as independent replicates.

The flags describe algorithm decisions. Inspect both ends and the intervening path to assess identity. Save the pipeline and report the enabled checks even if the final count looks correct.

---

[Regions and masks](en-masks.md) · [Measurements and CSV →](en-metrics.md)
