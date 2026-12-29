"""Run the eight v2 controls with a local CellProfiler 4.2.8 application."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess

from check_pipelines import ROOT, read_csv
from check_options import staging


def one(folder):
    rows = read_csv(folder/"Image.csv")
    if len(rows) != 1:
        raise ValueError("Expected exactly one field in " + str(folder))
    errors = [float(value) for key, value in rows[0].items() if key.startswith("ModuleError_")]
    if not errors or any(errors):
        raise ValueError("A module failed in " + str(folder))
    return rows[0]


def _fields(row, category):
    prefix = category + "_"
    return {k[len(prefix):]: float(v) for k, v in row.items() if k.startswith(prefix)}


def check_exports(root, dim):
    folder = root / dim
    preview = _fields(one(folder/"Preview"), "FiberSurvey")
    stack = dim == "3D"
    unit = "um" if stack else "px"
    expected = 2 if stack else 3
    measured = {}
    keys = ("MinWidth_"+unit, "MaxWidth_"+unit, "Scales")
    fwhm = "MedianFWHM_"+unit
    if preview["Supported"] != 1 or preview["Profiles"] < 3 or (folder/"Preview"/"Fibers.csv").exists():
        raise ValueError("Width survey failed or ran object extraction unexpectedly")
    for case, code in (("Run", 1), ("Reference", 2), ("Fixed", 0)):
        row = one(folder / case)
        setup = measured[case] = _fields(row, "FiberSetup")
        if int(row["Count_Fibers"]) != expected or len(read_csv(folder/case/"Fibers.csv")) != expected:
            raise ValueError("Check the count in " + case)
        if setup["Fallback"] or setup["Source"] != code or setup["Applied"] != int(code != 0):
            raise ValueError("Check the source or fallback state in " + case)
        if not (setup["ThresholdRegions"] == 1 and 0 <= setup["MedianLowCut"] <= setup["MedianHighCut"]):
            raise ValueError("Missing or invalid detector thresholds in " + case)
        if stack:
            for axis, pitch in zip("ZYX", (.8, .25, .50)):
                key = "VoxelSize" + axis + "_um"
                if float(row["Fiber3D_"+key]) != pitch or preview[key] != pitch:
                    raise ValueError("Direct physical calibration was lost at " + axis)
    observed, fixed, ref = measured["Run"], measured["Fixed"], measured["Reference"]
    for key in keys + ("Profiles", fwhm, "Q25FWHM_"+unit, "Q75FWHM_"+unit):
        if observed[key] != preview[key]:
            raise ValueError("Survey and tracing disagree on " + key)
    for key in keys + ("MedianLowCut", "MedianHighCut", "MinimumLength_"+unit):
        if not math.isclose(observed[key], fixed[key], abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError("Check the fixed-width result at " + key)
    if not (ref["Profiles"] >= 3 and 0 < ref[fwhm] < observed[fwhm] and
            ref["MaxWidth_"+unit] < observed["MaxWidth_"+unit]):
        raise ValueError("The narrow reference channel did not guide the widths")
    if fixed["Profiles"] or not math.isnan(fixed[fwhm]):
        raise ValueError("Fixed widths must not claim to have sampled any profiles")
    if (folder/"Fixed"/"Fibers.csv").read_bytes() != (folder/"Run"/"Fibers.csv").read_bytes():
        raise ValueError("Automatic and fixed object tables differ on this machine")
    return {"field_count": expected, "unit": unit, "automatic": observed, "reference": ref,
            "preview_agrees": True, "same_fixed_objects": True}


def run(root, program):
    root.mkdir(parents=True, exist_ok=False)
    checks = {}
    for dim in ("2D", "3D"):
        data = ROOT / "examples" / "QuickStart" / dim
        for case in ("Preview", "Run", "Fixed", "Reference"):
            folder = root / dim / case
            folder.mkdir(parents=True)
            with staging(root) as temp, (folder/"cli.log").open("wb") as log:
                for group in (("input", "reference") if case == "Reference" else ("input",)):
                    for path in (data / group).glob("*.tif"):
                        shutil.copyfile(path, Path(temp) / path.name)
                subprocess.run([str(program), "-c", "-r", "--plugins-directory="+str(ROOT/"active_plugins"),
                                "-p", str(data/(case+".cppipe")), "-i", str(temp), "-o", str(folder)],
                               stdout=log, stderr=subprocess.STDOUT, check=True)
        checks[dim] = check_exports(root, dim)
    (root/"setup_results.json").write_text(json.dumps(checks, indent=2, allow_nan=False)+"\n", "utf-8")
    return checks


if __name__ == "__main__":
    from check_native import executable
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--executable", help="Path to the installed executable or .app")
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), executable(args.executable)), indent=2))
