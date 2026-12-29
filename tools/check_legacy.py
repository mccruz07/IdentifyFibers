"""Load and re-save single-step IdentifyFibers (15–19) and EstimateFiberWidths (1) pipelines in ZIPs."""
import argparse
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

from cellprofiler_core.preferences import set_headless, set_plugin_directory
set_headless()
set_plugin_directory(str(Path(__file__).resolve().parents[1] / "active_plugins"), globally=False)
from cellprofiler_core.pipeline import Pipeline


def settings(text, module="IdentifyFibers"):
    lines = text.replace("\r\n", "\n").split("\n"+module+":[")
    if len(lines) != 2:
        raise ValueError("Expected exactly one instance of this module")
    fields = lines[1].split("\n\n", 1)[0].splitlines()
    return fields[0], [field.split(":", 1)[1] for field in fields[1:]]


def check(text):
    if "\nEstimateFiberWidths:[" in text:
        header, expected = settings(text, "EstimateFiberWidths")
        if "|variable_revision_number:1|" not in header or len(expected) != 9:
            raise ValueError("Incomplete width preview")
        if expected[0] not in ("2D image", "3D volume"):
            raise ValueError("Unknown dimensionality")
        for _ in range(2):
            pipeline = Pipeline()
            pipeline.loadtxt(io.StringIO(text), raise_on_error=True)
            sink = io.StringIO()
            pipeline.dump(sink, save_image_plane_details=False)
            text = sink.getvalue()
            current, values = settings(text, "EstimateFiberWidths")
            if values != expected or "|variable_revision_number:1|" not in current:
                raise ValueError("Changed preview settings")
        if "\nIdentifyFibers:[" not in text:
            return expected[0]
    header, expected = settings(text)
    revision = next((r for r in (15, 16, 17, 18, 19) if f"|variable_revision_number:{r}|" in header), None)
    if not revision or len(expected) != {15:36,16:36,17:40,18:47,19:53}[revision]:
        raise ValueError("Expected an intact revision 15, 16, 17, 18 or 19 pipeline")
    if revision == 15 and expected[30] == "3D volume (test candidate)":
        expected[30] = "3D volume"
    if expected[30] not in ("2D image", "3D volume"):
        raise ValueError("Unknown dimensionality")
    if revision < 17:
        expected.extend(["No"] * 4)
    if revision < 18:
        expected.extend(["None","0.5","No","No","FiberReview","No","5.0"])
    if revision < 19:
        expected.extend(["Fixed widths", "None", "No", "No", "0.0", "0.0"])
    for _ in range(2):
        pipeline = Pipeline()
        pipeline.loadtxt(io.StringIO(text), raise_on_error=True)
        sink = io.StringIO()
        pipeline.dump(sink, save_image_plane_details=False)
        text = sink.getvalue()
        current, result = settings(text)
        if "|variable_revision_number:19|" not in current or result != expected:
            raise ValueError(f"Changed settings: {[(k, x, y) for k, (x, y) in enumerate(zip(expected, result)) if x != y]}")
    return expected[30]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    print("archive,pipeline,dimension,sha256")
    for path in args.archives:
        with ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if not name.endswith(".cppipe"):
                    continue
                data = archive.read(name)
                dimension = check(data.decode("utf-8-sig"))
                print(path.name, name, dimension, hashlib.sha256(data).hexdigest(), sep=",")


if __name__ == "__main__":
    main()
