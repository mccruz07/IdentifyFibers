"""Scalar summaries of calibrated objects, independent of CellProfiler."""

import numpy as np


# Source feature, statistic, exported name, table caption, physical unit.
# Directions are axial. An arithmetic average of 3D azimuths would be misleading.
METRICS = (
    ("PathLength_um", np.mean, "MeanPathLength_um", "Mean length", "µm"),
    ("PathLength_um", np.median, "MedianPathLength_um", "Median length", "µm"),
    ("PathLength_um", np.sum, "TotalPathLength_um", "Total length", "µm"),
    ("ApparentWidth_um", np.mean, "MeanApparentWidth_um", "Mean width", "µm"),
    ("Straightness", np.mean, "MeanStraightness", "Straightness", "0–1"),
    ("Volume_um3", np.sum, "TotalVolume_um3", "Total volume", "µm³"),
    ("IntensityMean", np.mean, "MeanObjectIntensity", "Mean intensity", "a.u."),
    ("IntensityIntegrated", np.sum, "TotalIntegratedIntensity", "Intensity sum", "a.u."),
    ("TouchesImageEdge", np.sum, "EdgeCount", "At image edge", "objects"),
    ("FallbackTrace", np.sum, "FallbackCount", "Fallback paths", "objects"),
)
SUMMARY_KEYS = tuple(row[2] for row in METRICS)


def summarize(fibers):
    """Each trace has one vote. Empty groups have zero sums and undefined means."""
    if not fibers:
        return {key: 0.0 if op is np.sum else np.nan for _, op, key, _, _ in METRICS}
    values = {}
    summary = {}
    for source, op, key, _, _ in METRICS:
        if source not in values:
            values[source] = np.fromiter((f[source] for f in fibers), dtype=float,
                                         count=len(fibers))
        summary[key] = float(op(values[source]))
    return summary


def parent_summaries(fibers, count):
    """Index by parent ID, preserving empty objects and object-number gaps."""
    groups = [[] for _ in range(count)]
    for fiber in fibers:
        parent = fiber["parent"]
        if not 1 <= parent <= count:
            raise ValueError("Fiber refers to a parent outside the object set.")
        groups[parent - 1].append(fiber)
    rows = [summarize(group) for group in groups]
    return {key: np.asarray([row[key] for row in rows], float) for key in SUMMARY_KEYS}


def table_rows(count, summary, spacing):
    """Format only for display. Keep the unrounded measurements in exports."""
    rows = [["Fiber count", str(count), "objects"]]
    for _, _, key, label, unit in METRICS:
        value = summary[key]
        rows.append([label, f"{value:.6g}" if np.isfinite(value) else "—", unit])
    rows.extend([f"Voxel size {axis}", f"{value:.6g}", "µm"]
                for axis, value in zip("ZYX", spacing))
    return rows
