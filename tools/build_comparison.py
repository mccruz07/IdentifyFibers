"""Plot the manual's 2D example using full-field tracing before cropping.

Run from the repository root with the same versions as the demos. The optional
--replay directory is the output of tools/check_pipelines.py. When provided,
every path length is checked against its CellProfiler export before plotting.
"""

import argparse
import csv
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import patheffects, pyplot as plt
import numpy as np
from tifffile import imread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "active_plugins"))
from identifyfibers_engine.core import FiberSettings, analyze_fibers

METHODS = (("Otsu", "demo"), ("Directional hysteresis", "hysteresis"),
           ("Ridge hysteresis", "ridge"))
COLORS = ("#48ebdb", "#ffc961", "#c19bff", "#ff7897", "#c7ec6c", "#8bc7ff")


def trace(image, name, suffix, replay):
    settings = FiberSettings(tracing_method="fire2d", threshold_method=name.lower())
    result = analyze_fibers(image, settings=settings)
    if replay is not None:
        path = replay / ("2D_" + suffix) / "output" / "Fibers.csv"
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reference = [float(row["Fiber_CenterlineLength"]) for row in csv.DictReader(handle)]
        np.testing.assert_array_equal([f.centerline_length for f in result.fibers], reference)
    print(name, len(result.fibers), "paths, coverage %.1f%%" % result.coverage_percent)
    return [fiber.coordinates for fiber in result.fibers]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    original = imread(ROOT / "tests/fixtures/2B_D9_ROI2.tif")
    image = original.astype(np.float32) / np.iinfo(original.dtype).max
    panels = [("2B_D9_ROI2", [])]
    for name, suffix in METHODS:
        panels.append((name, trace(image, name, suffix, args.replay)))

    x, y, width, height = 210, 125, 150, 122
    fig, axes = plt.subplots(1, 4, figsize=(12, 3 * height / width + .38), dpi=120)
    fig.subplots_adjust(0, 0, 1, 1 - .34 / fig.get_figheight(), wspace=.045)
    for axis, (title, paths) in zip(axes, panels):
        axis.imshow(image, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        for i, path in enumerate(paths):
            yy, xx = path.T
            axis.plot(xx, yy, linewidth=1.4, color=COLORS[i % len(COLORS)],
                      solid_capstyle="round",
                      path_effects=[patheffects.withStroke(linewidth=2.65, foreground="#101e29")])
        axis.set_xticks([])
        axis.set_yticks([])
        axis.set_xlim(x - .5, x + width - .5)
        axis.set_ylim(y + height - .5, y - .5)
        axis.set_title(title, fontweight="semibold", fontsize=12, color="#183642", pad=8)
        for spine in axis.spines.values():
            spine.set_visible(False)
    fig.savefig(args.output, bbox_inches="tight", pad_inches=.04)
    plt.close(fig)


if __name__ == "__main__":
    main()
