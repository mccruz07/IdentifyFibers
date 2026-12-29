"""Exercise the probability and sensitivity workflows in an installed CellProfiler."""
import argparse
import csv
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

from check_options import staging


def check_case(root, output, dim, name, base):
    folder = root / "examples" / "Workflow11" / dim
    output.mkdir(parents=True, exist_ok=False)
    with staging(output) as tmp:
        src = Path(tmp) / "input"
        shutil.copytree(folder / "input", src)
        cmd = base + ["-c", "-r", "--plugins-directory=" + str(root / "active_plugins"),
                      "-p", str(folder / (name + ".cppipe")), "-i", str(src), "-o", str(output)]
        with (output / "cellprofiler.log").open("wb") as log:
            subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    def rows(which):
        with (output / (which + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    image, = rows("Image")
    parts = rows("Fibers")
    errors = [v for k, v in image.items() if k.startswith("ModuleError_")]
    if not errors or any(float(v) != 0 for v in errors):
        raise ValueError("A CellProfiler module reported an error")
    if len(parts) != 2 or int(image["Count_Fibers"]) != 2:
        raise ValueError("Expected both synthetic fibers")
    if dim == "2D" and not any(p.stat().st_size for p in output.glob("*_Review.tif*")):
        raise ValueError("The RGB review image was not saved")
    key = "FiberNetwork_MeanVoidClearance_" + ("px" if dim == "2D" else "um")
    if not math.isfinite(float(image[key])) or float(image[key]) <= 0:
        raise ValueError("No usable background clearance")
    result = dict(case=dim+"_"+name, count=len(parts), clearance=float(image[key]))
    if name == "Probability":
        if float(image["FiberEvidence_ProbabilityCutoff"]) != .5:
            raise ValueError("Unexpected map threshold")
        feature = ("Fiber_" if dim == "2D" else "Fiber3D_") + "IntensityMean"
        means = sorted(float(row[feature]) for row in parts)
        # The low-amplitude synthetic signal peaks below the probability cutoff.
        # A measurement on the score map itself would violate this ordering.
        if not 0 < means[0] < .5 < means[1] <= 1:
            raise ValueError("Check raw intensity measurements")
        result["mean_signals"] = means
    else:
        scores = [float(o["Fiber_StabilityScore"]) for o in parts]
        differences = [float(o["Fiber_LengthRange_px"]) for o in parts]
        if float(image["FiberEvidence_ThresholdChangePct"]) != 5 or any(
                not (0 < s <= 1 and math.isfinite(d) and d >= 0) for s, d in zip(scores, differences)):
            raise ValueError("Check sensitivity columns")
        result.update(scores=scores, length_range_px=differences)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output folder")
    parser.add_argument("--executable", type=Path, help="Path to the installed CellProfiler executable")
    args = parser.parse_args()
    base = [str(args.executable.resolve())] if args.executable else [sys.executable, "-m", "cellprofiler"]
    root = Path(__file__).resolve().parents[1]
    for dim, name in (("2D", "Probability"), ("3D", "Probability"), ("2D", "Sensitivity")):
        print(json.dumps(check_case(root, args.output.resolve() / (dim+"_"+name), dim, name, base)), flush=True)
