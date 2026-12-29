"""Check native launchers with a stub and run Workflow11 images in the real engine."""
import csv
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

import numpy as np
import pytest
from tifffile import imread

from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.network11 import network_metrics
from identifyfibers_engine.probability11 import probability_mask
from identifyfibers_engine.stability11 import audit
from identifyfibers_engine.volume import Settings3D, analyze_volume


ROOT = Path(__file__).resolve().parents[1]
CASES = ("2D_demo", "2D_ridge", "3D_continuity")
SHELLS = ["powershell.exe"] if os.name == "nt" else ["bash"]
if os.name != "nt" and shutil.which("pwsh"):
    SHELLS.append("pwsh")


@pytest.fixture(scope="module")
def package(tmp_path_factory):
    root = tmp_path_factory.mktemp("app").resolve() / "Package with spaces"
    files = ["tools/check_app.sh", "tools/check_app.ps1", "demo/candidate_reference.json",
             "tests/fixtures/2B_D9_ROI2.tif", "demo/fiber_phantom.ome.tif", "active_plugins/identifyfibers.py"]
    for item in files + ["demo/Fiber" + name + ".cppipe" for name in CASES]:
        (root / item).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / item, root / item)
    # Echo the exact argv and replay canned tables. No CellProfiler code is run here.
    if os.name == "nt":
        exe = root / "Simulated CP.exe"
        # Compile a console stub using Windows PowerShell and its built-in .NET compiler.
        source = r"""
using System;
using System.IO;
public class SimulatedCP {
    public static int Main(string[] args) {
        if (args.Length != 9) return 41;
        Console.WriteLine("Simulated CellProfiler");
        File.WriteAllLines(Path.Combine(args[8], "arguments.txt"), args);
        string src = Path.Combine(Environment.GetEnvironmentVariable("IF_TABLES"),
                                  Path.GetFileNameWithoutExtension(args[4]));
        foreach (string file in Directory.GetFiles(src, "*.csv"))
            File.Copy(file, Path.Combine(args[8], Path.GetFileName(file)));
        return File.Exists(Path.Combine(src, "failed")) ? 42 : 0;
    }
}
"""
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        "$ErrorActionPreference = 'Stop'\n"
                        "Add-Type -TypeDefinition $env:IF_STUB -OutputAssembly $env:IF_EXE "
                        "-OutputType ConsoleApplication"],
                       env=dict(os.environ, IF_STUB=source, IF_EXE=str(exe)), check=True)
    else:
        exe = root / "Simulated CP.app/Contents/MacOS/cp"
        exe.parent.mkdir(parents=True)
        exe.write_text(r"""#!/bin/bash
set -eu
[ "$#" = 9 ]
printf 'Simulated CellProfiler\n'
printf '%s\n' "$@" > "$9/arguments.txt"
src="$IF_TABLES/$(basename "$5" .cppipe)"
cp "$src/"*.csv "$9/"
if [ -f "$src/failed" ]; then exit 42; fi
""")
        exe.chmod(0o755)
    return root, exe


def launch(shell, root, exe):
    if shell == "bash":
        return [shell, str(root / "tools/check_app.sh"), str(exe)]
    return [shell, "-NoProfile", "-NonInteractive", "-File", str(root / "tools/check_app.ps1"),
            "-Executable", str(exe)]


def write_fixtures(folder, fault):
    refs = json.loads((ROOT / "demo/linux_exports.json").read_text(encoding="utf-8"))
    for name in CASES:
        data = refs[name]
        job = folder / ("Fiber" + name)
        job.mkdir()
        image = dict(data["image"], ImageNumber="1")
        change = fault if name == CASES[0] else ""
        if change == "failure":
            (job / "failed").touch()
        if change == "count":
            data["rows"].pop()
        if change == "feature":
            data["columns"][data["columns"].index("Fiber_CenterlineLength")] = "Missing"
        # A subsequent harmless byte difference must never hide an earlier failure.
        lf = change == "newline" or (fault == "failure" and name == CASES[-1])
        with (job / "Fibers.csv").open("w", newline="") as f:
            csv.writer(f, lineterminator="\n" if lf else "\r\n").writerows([data["columns"]] + data["rows"])
        if change != "missing":
            with (job / "Image.csv").open("w", newline="") as f:
                csv.writer(f).writerows([image.keys(), image.values()])


@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("fault,expected", [("match", 0), ("newline", 2), ("count", 1), ("missing", 1),
                                            ("feature", 1), ("failure", 1)])
def test_launcher(package, shell, tmp_path, fault, expected):
    root, exe = package
    tmp_path = tmp_path.resolve()
    write_fixtures(tmp_path, fault)
    hidden = tmp_path / ".hidden" / "nested directory"
    visible = tmp_path / "visible tmp"
    hidden.mkdir(parents=True)
    visible.mkdir()
    env = dict(os.environ, IF_TABLES=str(tmp_path), TMPDIR=str(visible), TEMP=str(visible), TMP=str(visible))
    # On macOS, the real PlistBuddy must accept both observed bundle formats.
    target = exe
    if shell == "bash" and sys.platform == "darwin":
        key = "cp" if fault == "match" else "MacOS/cp"
        (exe.parents[1] / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": key}))
        target = exe.parents[2]
    result = subprocess.run(launch(shell, root, target), env=env, cwd=hidden,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == expected, (result.stdout, result.stderr)
    out, = visible.glob("IdentifyFibers-check.*")
    assert not list(hidden.glob("IdentifyFibers-check.*"))
    for name in CASES:
        job = out / name
        assert (job / "cli.log").stat().st_size > 0
        args = (job / "output/arguments.txt").read_text(encoding="utf-8-sig").splitlines()
        assert args[:2] == ["-c", "-r"] and args[3::2] == ["-p", "-i", "-o"]
        assert args[2].startswith("--plugins-directory=")
        assert Path(args[2].split("=", 1)[1]) == root / "active_plugins"
        assert list(map(Path, args[4::2])) == [root / "demo" / ("Fiber" + name + ".cppipe"),
                                               job / "input", job / "output"]
        image = "fiber_phantom.ome.tif" if name.startswith("3D") else "2B_D9_ROI2.tif"
        assert [f.name for f in (job / "input").iterdir()] == [image]
    if expected == 0:
        assert result.stdout.count("matches the Linux reference") == 3
    if expected == 2:
        assert "compare_exports.py" in result.stdout
        subprocess.run([sys.executable, str(ROOT / "tools/compare_exports.py"), str(out)], check=True)


@pytest.mark.parametrize("shell", SHELLS)
def test_missing_executable(package, shell, tmp_path):
    root, _ = package
    result = subprocess.run(launch(shell, root, tmp_path / "absent.exe"), cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 1
    assert "CellProfiler executable not found" in result.stderr
    if shell != "bash":
        assert "-Executable" in result.stderr
        # A missing argument must also give instructions without opening a prompt.
        result = subprocess.run(launch(shell, root, "")[:-2], cwd=tmp_path,
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == 1 and "-Executable" in result.stderr
    assert not list(tmp_path.glob("IdentifyFibers-check.*"))


def signal(dim, channel):
    suffix = ".ome.tif" if dim == "3D" else ".tif"
    path = ROOT / "examples/Workflow11" / dim / "input" / ("Fiber" + channel + suffix)
    return imread(path).astype(np.float32) / 65535.0


@pytest.mark.parametrize("dim", ["2D", "3D"])
def test_probability_fixture_without_cellprofiler(dim):
    raw = signal(dim, "Signal")
    mask = probability_mask(signal(dim, "Score"), .5)
    if dim == "2D":
        settings = FiberSettings(tracing_method="fire2d", closing_radius=0)
        result = analyze_fibers(raw, settings=settings, segmentation_mask=mask)
        labels, spacing = result.label_image, (1., 1.)
        means = [f.intensity_mean for f in result.fibers]
    else:
        spacing = (.8, .25, .25)
        result = analyze_volume(raw, spacing, Settings3D(1.5, 1.5, 4.), binary=mask)
        labels = result.labels
        means = [f["IntensityMean"] for f in result.fibers]
    assert len(means) == 2 and min(means) < .5 < max(means)
    assert not np.any((labels > 0) & ~mask)
    np.testing.assert_allclose(means, [raw[labels == n].mean(dtype=float) for n in (1, 2)], rtol=1e-6)
    occupancy, eligible, clearance = network_metrics(labels, spacing=spacing)
    assert 0 < occupancy < 1 and 0 < eligible < 1 and np.isfinite(clearance) and clearance > 0


def test_sensitivity_fixture_without_cellprofiler():
    raw = signal("2D", "Signal")
    settings = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")
    result = analyze_fibers(raw, settings=settings)
    scores, ranges = audit(result, raw, None, None, settings, 5.)
    np.testing.assert_array_equal(scores, [1., 1.])
    np.testing.assert_array_equal(ranges, [0., 0.])
