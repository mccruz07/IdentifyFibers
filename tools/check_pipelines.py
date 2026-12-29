"""Replay the bundled .cppipe files headlessly and check exports against the reference export."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check_volume(row, objects):
    """Independently recompute all ten summaries using the exported objects."""
    fields = {
        "MeanPathLength_um": ("PathLength_um", statistics.mean),
        "MedianPathLength_um": ("PathLength_um", statistics.median),
        "TotalPathLength_um": ("PathLength_um", math.fsum),
        "MeanApparentWidth_um": ("ApparentWidth_um", statistics.mean),
        "MeanStraightness": ("Straightness", statistics.mean),
        "MeanObjectIntensity": ("IntensityMean", statistics.mean),
        "TotalVolume_um3": ("Volume_um3", math.fsum),
        "TotalIntegratedIntensity": ("IntensityIntegrated", math.fsum),
        "EdgeCount": ("TouchesImageEdge", sum),
        "FallbackCount": ("FallbackTrace", sum),
    }
    for key, (source, op) in fields.items():
        found = float(row["FiberSummary_" + key])
        if not objects and op not in (sum, math.fsum):
            if not math.isnan(found):
                raise ValueError(f"Expected missing {key} for empty volume")
            continue
        expected = op(float(item["Fiber3D_" + source]) for item in objects)
        if not math.isclose(found, expected, rel_tol=1e-12):
            raise ValueError(f"{key}: {found} vs {expected}")


def check_outputs(folder, case, reference, strict):
    fibers = read_csv(folder / "Fibers.csv")
    images = read_csv(folder / "Image.csv")
    counts = []
    for row in images:
        if any(float(v) for k, v in row.items() if k.startswith("ModuleError_")):
            raise ValueError(f"CellProfiler module error in {case}")
        items = [f for f in fibers if f["ImageNumber"] == row["ImageNumber"]]
        counts.append(len(items))
        if int(row["Count_Fibers"]) != len(items):
            raise ValueError(f"Object count mismatch in {case}")
        if case.startswith("3D"):
            check_volume(row, items)
            sizes = tuple(float(row[f"Fiber3D_VoxelSize{x}_um"]) for x in "ZYX")
            target = (.2, .082, .082) if case.endswith("Rossen") else (.8, .25, .25)
            if not all(math.isclose(a, b, rel_tol=1e-12) for a, b in zip(sizes, target)):
                raise ValueError(f"Unexpected spacing in {case}: {sizes}")
    if counts != reference["counts"] or sum(counts) != len(fibers):
        raise ValueError(f"Unexpected counts in {case}: {counts}")
    if case == "2D_contact":
        shared = sum(float(item["Fiber_SharedCenterlineFraction"]) > 0 for item in fibers)
        revised = sum(int(float(item["Fiber_ContactRefined"])) for item in fibers)
        if (shared, revised) != (71, 0):
            raise ValueError(f"Unexpected contact statistics in {case}: {(shared, revised)}")
    digest = hashlib.sha256((folder / "Fibers.csv").read_bytes()).hexdigest()
    match = digest == reference["sha256"]
    if strict and not match:
        raise ValueError(f"Fibers.csv differs from the reference export in {case}: {digest}")
    print(f"{case}: {counts}, Fibers.csv matches the reference export = {match}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for inputs, logs and exported tables")
    parser.add_argument("--pipelines", type=Path, default=DEMO, help="Override only the .cppipe directory")
    parser.add_argument("--gels", type=Path, help="Directory with both TIFFs listed in demo/gel_sources.json")
    parser.add_argument("--strict-hashes", action="store_true", help="Require identical CSV bytes on the reference platform")
    args = parser.parse_args()
    sources = json.loads((DEMO / "gel_sources.json").read_text())
    refs = json.loads((DEMO / "candidate_reference.json").read_text())
    if args.gels:
        for name, info in sources.items():
            if hashlib.sha256((args.gels / name).read_bytes()).hexdigest() != info["sha256"]:
                raise ValueError(f"Incorrect gel input: {name}")
    args.output.mkdir(parents=True, exist_ok=False)
    for case, ref in refs.items():
        if case == "3D_gel_Rossen":
            if not args.gels:
                print("External gel case omitted. Supply --gels for all ten.")
                continue
            paths = [args.gels / name for name in sorted(sources)]
        elif case.startswith("2D"):
            paths = [ROOT / "tests" / "fixtures" / "2B_D9_ROI2.tif"]
        else:
            paths = [DEMO / "fiber_phantom.ome.tif"]
        job = args.output.resolve() / case
        src, dst = job / "input", job / "output"
        src.mkdir(parents=True)
        dst.mkdir()
        for path in paths:
            shutil.copyfile(path, src / path.name)
        pipeline = args.pipelines.resolve() / ("Fiber" + case + ".cppipe")
        command = [sys.executable, "-m", "cellprofiler", "-c", "-r", "--plugins-directory=" + str(ROOT / "active_plugins"),
                   "-p", str(pipeline), "-i", str(src), "-o", str(dst)]
        with (job / "cli.log").open("w") as log:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
        check_outputs(dst, case, ref, args.strict_hashes)


if __name__ == "__main__":
    main()
