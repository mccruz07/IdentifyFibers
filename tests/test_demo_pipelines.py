"""Verify the ten saved workflows and reproduce them with CellProfiler."""
import io
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest
from tifffile import TiffFile

DEMO = Path(__file__).resolve().parents[1] / "demo"
CASES = {
    "Fiber2D_demo": "Otsu",
    "Fiber2D_hysteresis": "Directional hysteresis",
    "Fiber2D_ridge": "Ridge hysteresis",
    "Fiber2D_contact": "Ridge + contact check",
    "Fiber2D_transverse": "Ridge + transverse support",
    "Fiber3D_demo": "Sato + Otsu",
    "Fiber3D_hysteresis": "Sato + hysteresis",
    "Fiber3D_ridge": "Sato + ridge hysteresis",
    "Fiber3D_gel_Rossen": "Sato + ridge hysteresis",
    "Fiber3D_continuity": "Sato + continuity",
}


@pytest.mark.parametrize("name,method", CASES.items())
def test_saved_workflow_settings(name, method):
    text = (DEMO / (name + ".cppipe")).read_text(encoding="utf-8")
    header = next(line for line in text.splitlines() if line.startswith("IdentifyFibers:["))
    assert "|variable_revision_number:19|" in header
    fields = dict(line.strip().split(":", 1) for line in text.splitlines()
                  if line.startswith("    ") and ":" in line)
    volume = name.startswith("Fiber3D")
    assert fields["Image dimensionality"] == ("3D volume" if volume else "2D image")
    assert fields["Process as 3D?"] == ("Yes" if volume else "No")
    assert fields["Calculate image-based FFT orientation?"] == ("No" if volume else "Yes")
    assert fields["3D segmentation source" if volume else "Threshold method"] == method
    assert ("SaveImages:[" in text) == (not volume)
    if volume:
        gel = name == "Fiber3D_gel_Rossen"
        y_um = float(fields["Y pixel size (µm)"])
        spacing = [y_um * float(fields["Relative pixel spacing in " + k]) for k in "ZYX"]
        expected = (0.2, 0.082, 0.082) if gel else (0.8, 0.25, 0.25)
        assert spacing == pytest.approx(expected, rel=1e-14, abs=0.0)
        parameters = [float(fields[k + " (µm)"]) for k in (
            "Minimum expected width", "Maximum expected width", "Minimum traced length"
        )]
        assert parameters == pytest.approx((0.5, 2.0, 3.0) if gel else (0.6, 1.5, 4.0))


def test_build_demo_reproduces_all_ten_workflows_and_phantom(tmp_path):
    pytest.importorskip("cellprofiler")
    pytest.importorskip("cellprofiler_core")
    subprocess.run(
        [sys.executable, str(DEMO / "build_demo.py"), "--output-dir", str(tmp_path)],
        check=True,
    )
    for directory in (DEMO, tmp_path):
        assert {p.stem for p in directory.glob("*.cppipe")} == set(CASES)
    for name in CASES:
        path = name + ".cppipe"
        assert (tmp_path / path).read_text(encoding="utf-8") == (
            DEMO / path
        ).read_text(encoding="utf-8")

    # TIFF containers can differ in their generated UUID and compression.
    name = "fiber_phantom.ome.tif"
    with TiffFile(tmp_path / name) as new, TiffFile(DEMO / name) as original:
        np.testing.assert_array_equal(new.asarray(), original.asarray())
        for source in (new, original):
            assert source.series[0].axes == "ZYX"
            pixels = ET.fromstring(source.ome_metadata).find(".//{*}Pixels")
            sizes = [float(pixels.attrib["PhysicalSize" + a]) for a in "ZYX"]
            assert sizes == pytest.approx((0.8, 0.25, 0.25))
            assert all(pixels.attrib["PhysicalSize" + a + "Unit"] == "µm" for a in "ZYX")


def test_cellprofiler_roundtrip_revisions_15_to_19():
    pytest.importorskip("cellprofiler")
    pytest.importorskip("cellprofiler_core")
    # CellProfiler discovers plugins once per process. Keep that state local.
    subprocess.run([sys.executable, str(Path(__file__).resolve())], check=True)


def _roundtrip():
    from cellprofiler_core.preferences import set_headless, set_plugin_directory

    set_headless()
    set_plugin_directory(str(DEMO.parent / "active_plugins"), globally=False)
    from cellprofiler_core.pipeline import Pipeline

    for name in CASES:
        current = (DEMO / (name + ".cppipe")).read_text(encoding="utf-8")
        expected = current
        full = current.splitlines(keepends=True)
        start = next(i for i, line in enumerate(full) if line.startswith("IdentifyFibers:[")) + 1
        assert [s.strip().split(":", 1)[1] for s in full[start+47:start+53]] == [
            "Fixed widths", "None", "No", "No", "0.0", "0.0"]
        del full[start+47:start+53]
        full[start-1] = full[start-1].replace("revision_number:19|", "revision_number:18|")
        current = "".join(full)
        header = next(line for line in current.splitlines() if line.startswith("IdentifyFibers:["))
        legacy_header = header.replace("|variable_revision_number:18|", "|variable_revision_number:15|")
        assert header != legacy_header, name
        lines = current.splitlines(keepends=True)
        first = lines.index(header+"\n")+1
        assert len(lines[first+40:first+47]) == 7
        del lines[first+40:first+47]
        prior = "".join(lines).replace(header, header.replace("revision_number:18|","revision_number:17|"))
        extra = lines[first+36:first+40]
        assert len(extra) == 4 and all(x.strip().endswith(":No") for x in extra)
        del lines[first+36:first+40]
        old = "".join(lines).replace(header, header.replace("revision_number:18|", "revision_number:16|"))
        legacy = "".join(lines).replace(header, legacy_header).replace(
            "Image dimensionality:3D volume\n", "Image dimensionality:3D volume (test candidate)\n"
        )
        if name.startswith("Fiber3D"):
            assert "3D volume (test candidate)" in legacy, name
        for revision, text in ((15, legacy), (16, old), (17, prior), (18, current), (19, expected)):
            pipeline = Pipeline()
            pipeline.load(io.StringIO(text))
            saved = io.StringIO()
            pipeline.dump(saved, save_image_plane_details=False)
            assert saved.getvalue() == expected, (name, revision)


if __name__ == "__main__":
    _roundtrip()
