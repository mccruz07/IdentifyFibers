# Troubleshooting

[Overview](en-home.md)　/　[Português](pt-troubleshoot.md) · [Español](es-troubleshoot.md) · **English**

Check the same places before and after each change. Set **Show advanced settings?** to **Yes** to see more controls. Hiding them preserves the values you set.

| What you see | What to try first | What to check next |
|---|---|---|
| A trace stops while the fiber is still visible | Compare the enhancement with the original image. Try hysteresis before lowering the minimum length. | Does the recovered path follow the signal? Does any connection cross a gap with no signal? |
| Two parallel fibers form one broad band | Inspect intensity profiles across the fibers at several points. In 2D, try setting **Closing radius** to 0. | If you keep seeing two peaks, try the ridge method. If you see only one, record the separation as uncertain. |
| Two colors follow the same fiber | Follow each color to both ends. In 3D, scroll through adjacent planes. | A brief overlap may be a crossing. A long shared stretch may indicate a duplicate trace. |
| The centerline looks right, but the region extends into its neighbor | In 2D, adjust **Direction guidance for object boundaries**. | Check whether the boundary follows the signal. This setting leaves the path and mask-based width unchanged. |
| Many small spots or short paths appear | For isolated spots in 2D, raise the minimum area. For short paths, raise the minimum length. | Check that you kept the short branches you want to measure. |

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

[Regions and masks](en-masks.md) · [Overview](en-home.md) · [Measurements and CSV](en-metrics.md)
