"""The inspection list flags specific review tasks without excluding any row."""
import importlib.util
from pathlib import Path
import csv

import pytest

path=Path(__file__).resolve().parents[1] / "tools" / "review_objects.py"
spec=importlib.util.spec_from_file_location("review_objects", path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.mark.parametrize("volume", [False, True])
def test_new_flags_preserve_all_rows(tmp_path, volume):
    src = tmp_path / "in.csv"
    dst = tmp_path / "out.csv"
    prefix, length, name, good, flagged = (
        ("Fiber3D_", "PathLength_um", "RejoiningPathCount", "0", "1")
        if volume else ("Fiber_", "CenterlineLength", "FlankSupportFraction", "1", "0.01")
    )
    head = ["ImageNumber", "ObjectNumber"] + [prefix + f for f in
                                             ("TouchesAnalysisEdge", "ComponentPathCount", length, name)]
    def write(value):
        with src.open("w", newline="") as handle:
            writer=csv.writer(handle)
            writer.writerows([head, [1,1,0,1,50,good], [1,2,0,2,50,value]])
    write("2")
    with pytest.raises(ValueError):
        module.review(src,dst)
    assert not dst.exists()
    write(flagged)
    assert module.review(src,dst)==2
    with dst.open() as f:
        rows=list(csv.DictReader(f))
    assert rows[0]["ObjectNumber"]=="2"
    assert ("rejoining" if volume else "side profiles") in rows[0]["Review"]
    assert rows[1]["Review"]=="no flag"
    with pytest.raises(FileExistsError):
        module.review(src,dst)


def test_contact_flags_and_truncated_row(tmp_path):
    src, dst = tmp_path/'in.csv', tmp_path/'out.csv'
    header = ('ImageNumber,ObjectNumber,Fiber_CenterlineLength,Fiber_TouchesAnalysisEdge,'
              'Fiber_ComponentPathCount,Fiber_ContactRefined,Fiber_SharedCenterlineFraction\n')
    src.write_text(header+'1,1,9,0,2,1\n')
    with pytest.raises(ValueError, match='line 2'):
        module.review(src, dst)
    src.write_text(header+'1,1,9,0,2,1,.1\n')
    assert module.review(src, dst)==1
    assert 'refitted contact' in dst.read_text() and 'shared centerline' in dst.read_text()
