"""Run the four paired IdentifyFibers examples via the actual CellProfiler CLI.

Examples (from the extracted package):
  python tools/check_options.py . checks
  python3 tools/check_options.py . checks --executable /Applications/CellProfiler.app/Contents/MacOS/cp
Only the first command imports CellProfiler through the calling Python environment.
Use a fresh output directory. Progress and summaries go to stdout as JSON lines.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile

OPTION_COLUMNS = {
    "Fiber_JunctionRefined": {"Junctions", "Combined"},
    "Fiber_InferredLength": {"Gaps", "Combined"},
    "Fiber_ObservedLength": {"Gaps", "Combined"},
    "Fiber_ValleyRefined": {"Valleys", "Combined"},
    "Fiber_AssignedWidthMean": {"Valleys", "Combined"},
    "Fiber3D_DepthBackgroundRange": {"Depth"},
    "Fiber3D_DepthLogSlopePerUm": {"Depth"},
}
REFERENCE = {
    "Reference": (37, 2, 6), "Junctions": (32, 2, 6), "Valleys": (37, 2, 6),
    "Combined": (32, 2, 6), "Otsu": (38, 1, 10), "Gaps": (38, 1, 7),
    "Continuity": (4,), "Depth": (2,),
}
NAMES = {"2D": ["Crossings.tif", "Neighbors.tif", "Tips.tif"], "3D": ["Depth.ome.tif"]}


def compare(output, dim, name, strict):
    with (output / "Image.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    table_path = output / "Fibers.csv"
    with table_path.open(newline="") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames
        objects = list(reader)
    ids = NAMES[dim]
    assert sorted(r["FileName_FiberSignal"] for r in rows) == ids, (name, ids)
    for key, choices in OPTION_COLUMNS.items():
        assert (key in columns) == (name in choices), (name, key)
    assert len(objects) == sum(int(r["Count_Fibers"]) for r in rows)
    for row in rows:
        image = row["FileName_FiberSignal"]
        n = int(row["Count_Fibers"])
        errors = [float(v) for k, v in row.items() if k.startswith("ModuleError_")]
        assert errors and all(v == 0 for v in errors), (name, image, errors)
        subset = [o for o in objects if o["ImageNumber"] == row["ImageNumber"]]
        assert sorted(int(o["ObjectNumber"]) for o in subset) == list(range(1, n + 1))
        for o in subset:
            if "Fiber_InferredLength" in o:
                inferred = float(o["Fiber_InferredLength"])
                observed = float(o["Fiber_ObservedLength"])
                assert math.isclose(float(o["Fiber_CenterlineLength"]), observed + inferred)
                assert observed >= 15 and inferred >= 0
            if "Fiber_AssignedWidthMean" in o:
                assert float(o["Fiber_AssignedWidthMean"]) > 0
            if "Fiber3D_DepthLogSlopePerUm" in o:
                assert math.isfinite(float(o["Fiber3D_DepthLogSlopePerUm"]))
                assert float(o["Fiber3D_DepthBackgroundRange"]) >= 0
        expected = REFERENCE[name][ids.index(image)]
        stats = dict(dim=dim, pipeline=name, image=image, n=n, reference=expected,
                     csv=hashlib.sha256(table_path.read_bytes()).hexdigest())
        for key in OPTION_COLUMNS:
            if key in columns and key not in ("Fiber_ObservedLength", "Fiber_AssignedWidthMean"):
                stats[key] = [float(o[key]) for o in subset if float(o[key])]
        print(json.dumps(stats), flush=True)
        if n != expected:
            print("Review differing count for %s / %s" % (name, image), file=sys.stderr)
            if strict:
                raise ValueError((name, image, n, expected))
        if strict and name == "Valleys" and image == "Neighbors.tif":
            assert stats["Fiber_ValleyRefined"] == [1., 1.]
        if strict and name == "Gaps" and image == "Tips.tif":
            assert sorted(stats["Fiber_InferredLength"]) == [8., 10., 10.]


def staging(dest):
    # CP's standard filename filter ignores inputs below any hidden directory.
    for folder in (dest, Path(tempfile.gettempdir()), Path("/tmp")):
        if folder.is_dir() and not any(k.startswith(".") for k in folder.resolve().parts):
            try:
                return tempfile.TemporaryDirectory(prefix="IdentifyFibers-", dir=str(folder.resolve()))
            except OSError:
                pass
    raise OSError("No writable, visible folder for staging the four images.")


def check(plugin, dest, executable=None, strict=False):
    if not __debug__:
        raise RuntimeError("Run Python without -O")
    base = [str(executable)] if executable else [sys.executable, "-m", "cellprofiler"]
    pipelines = sorted((plugin / "examples/Checks").glob("*D/*.cppipe"))
    if sorted(p.stem for p in pipelines) != sorted(REFERENCE):
        raise ValueError("Expected all eight teaching pipelines beneath examples/Checks")
    dest.mkdir(parents=True, exist_ok=False)
    with staging(dest) as tmp:
        for dim, images in NAMES.items():
            inputs = Path(tmp) / dim
            inputs.mkdir()
            for image in images:
                shutil.copyfile(plugin / "examples/Checks" / dim / "input" / image, inputs / image)
        for p in pipelines:
            dim = p.parent.name
            output = dest / dim / p.stem
            output.mkdir(parents=True)
            cmd = base + ["-c", "-r", "--plugins-directory=" + str(plugin / "active_plugins"),
                          "-p", str(p), "-i", str(Path(tmp) / dim), "-o", str(output)]
            with (output / "cp.log").open("w") as log:
                subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
            compare(output, dim, p.stem, strict)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("plugin", type=Path, help="Extracted package root")
    a.add_argument("output", type=Path, help="New output directory")
    a.add_argument("--executable", type=Path, help="Path to the native CP executable")
    a.add_argument("--strict", action="store_true", help="Require reference counts and selected flags")
    args = a.parse_args()
    check(args.plugin.resolve(), args.output.resolve(), args.executable, args.strict)
