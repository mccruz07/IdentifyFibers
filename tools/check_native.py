"""Run all bundled workflows with a local CellProfiler executable.

Uses the Python standard library. No package installation, network, or upload.
Example: python3 tools/check_native.py report --executable /Applications/CellProfiler.app
Outputs are written to a new directory. A byte difference in demo tables, with
otherwise valid results, is reported separately (exit 2). Exit 1 indicates a
failed check. Counts and hashes alone do not establish biological accuracy.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys

from check_pipelines import ROOT, DEMO, check_outputs, read_csv
from check_options import check as check_pairs, staging
from check_workflow11 import check_case


def executable(name):
    if not name:
        name = os.environ.get("CELLPROFILER_EXECUTABLE")
    if not name and sys.platform == "darwin":
        name = "/Applications/CellProfiler.app"
    if not name:
        name = shutil.which("CellProfiler.exe" if os.name == "nt" else "cellprofiler")
    if not name:
        raise ValueError("Supply --executable with the full path to the CellProfiler executable.")
    path = Path(name).expanduser().resolve()
    if path.is_dir() and path.suffix == ".app":
        with (path / "Contents/Info.plist").open("rb") as f:
            component = plistlib.load(f)["CFBundleExecutable"]
        if component.startswith("MacOS/"):
            component = component[len("MacOS/"):]
        if component in ("", ".", "..") or "/" in component or "\\" in component:
            raise ValueError("Unexpected macOS executable name.")
        path = path / "Contents/MacOS" / component
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Supply --executable with the installed CellProfiler executable or .app.")
    return path


def demo_cases(gels):
    references = json.loads((DEMO/"candidate_reference.json").read_text(encoding="utf-8"))
    for case, reference in sorted(references.items()):
        if case == "3D_gel_Rossen":
            if not gels:
                continue
            specs = json.loads((DEMO/"gel_sources.json").read_text(encoding="utf-8"))
            files = [gels / f for f in sorted(specs)]
            for path in files:
                if sha(path) != specs[path.name]["sha256"]:
                    raise ValueError("Incorrect gel input: " + path.name)
        else:
            files = [ROOT/"tests/fixtures/2B_D9_ROI2.tif" if case.startswith("2D") else DEMO/"fiber_phantom.ome.tif"]
        yield case, DEMO/("Fiber"+case+".cppipe"), files, reference
    yield "Tracks", ROOT/"examples/Tracks/IRM_Oriented.cppipe", [ROOT/"examples/IRM/input/IRM_000_inverted.tif"], None
    yield "IRM", ROOT/"examples/IRM/IRM_Coherence.cppipe", [ROOT/"examples/IRM/input/IRM_000_inverted.tif"], None


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(d):
    image, fibers = read_csv(d/"Image.csv"), read_csv(d/"Fibers.csv")
    numbers = [r["ImageNumber"] for r in image]
    if not image or len(set(numbers)) != len(numbers) or any(f["ImageNumber"] not in numbers for f in fibers):
        raise ValueError("Invalid image cycle numbers")
    for row in image:
        errors = [float(v) for k, v in row.items() if k.startswith("ModuleError_")]
        if not errors or any(errors):
            raise ValueError("Module error in " + d.name)
        if sum(f["ImageNumber"] == row["ImageNumber"] for f in fibers) != int(row["Count_Fibers"]):
            raise ValueError("Count mismatch in " + d.name)
    return dict(counts=[int(x["Count_Fibers"]) for x in image], objects_sha256=sha(d/"Fibers.csv"),
                mean_centerline_px=[x.get("FiberSummary_MeanCenterlineLength") for x in image])


def run(root, program, gels):
    root.mkdir(parents=True, exist_ok=False)
    report = dict(system=platform.system(), architecture=platform.machine(),
                  version=(ROOT/"VERSION.txt").read_text().splitlines()[0],
                  application=program.name, plugin_manifest_sha256=sha(ROOT/"PLUGIN_SHA256.json"),
                  cases={}, workflows=[], different_demo_tables=[], complete=False)
    for k, v in json.loads((ROOT/"PLUGIN_SHA256.json").read_text()).items():
        if sha(ROOT/"active_plugins"/k) != v:
            raise ValueError("Plugin file changed: " + k)
    try:
        for case, pipe, paths, reference in demo_cases(gels):
            out = root / case
            out.mkdir()
            with staging(root) as temp, (out/"cli.log").open("wb") as log:
                for path in paths:
                    shutil.copyfile(path, Path(temp)/path.name)
                subprocess.run([str(program), "-c", "-r", "--plugins-directory="+str(ROOT/"active_plugins"),
                                "-p", str(pipe), "-i", str(temp), "-o", str(out)],
                               stdout=log, stderr=subprocess.STDOUT, check=True)
            row = measure(out)
            if reference:
                check_outputs(out, case, reference, False)
                if row["objects_sha256"] != reference["sha256"]:
                    report["different_demo_tables"].append(case)
            elif case == "Tracks":
                objects = read_csv(out/"Fibers.csv")
                shared = [int(float(r["Fiber_SharedCenterPixels"])) for r in objects]
                groups = float(read_csv(out/"Image.csv")[0]["FiberEvidence_CrowdedGroups"])
                if row["counts"] != [80] or min(shared) < 0 or groups < 0:
                    raise ValueError("Check the oriented tracing control and instrumentation")
                row["shared_centers_sum"] = sum(shared)
                row["crowded_groups"] = groups
            elif row["counts"] != [71]:
                raise ValueError("Unexpected IRM control count")
            report["cases"][case] = row
        check_pairs(ROOT, root/"pairs", program, strict=True)
        for folder in sorted((root/"pairs").glob("*D/*")):
            if folder.is_dir():
                report["cases"]["pairs/"+folder.parent.name+"/"+folder.name] = measure(folder)
        for dim, name in (("2D", "Probability"), ("3D", "Probability"), ("2D", "Sensitivity")):
            case = dim+"_"+name
            checked = check_case(ROOT, root/case, dim, name, [str(program)])
            report["cases"][case] = measure(root/case)
            report["workflows"].append(checked)
        if len(report["cases"]) != (23 if gels else 22):
            raise ValueError("Incomplete pipeline set")
        from check_setup import run as run_setup
        report["preanalysis"] = run_setup(root/"preanalysis", program)
        report["complete"] = True
        return 2 if report["different_demo_tables"] else 0
    finally:
        file = root/"native_results.json"
        file.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print("Checked", len(report["cases"]) + 4*len(report.get("preanalysis", {})), "pipelines. See", file)
        if report["different_demo_tables"]:
            print("Inspect differing demo tables:", ", ".join(report["different_demo_tables"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--executable", help="Installed executable or macOS application bundle")
    parser.add_argument("--gels", type=Path, help="Optional directory of two Rossen controls")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Enable Python assertions.")
    sys.exit(run(args.output.resolve(), executable(args.executable), args.gels))
