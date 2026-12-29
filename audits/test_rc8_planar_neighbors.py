"""Transverse crest separation under rotation, with matched single emitters."""
import numpy as np
import pytest

from identifyfibers_engine.core import analyze_fibers
from audits.synthetic import stress


@pytest.mark.parametrize("angle", range(0, 180, 15))
@pytest.mark.parametrize("case", ["faint_neighbor", "parallel", "no_neighbor"])
def test_planar_pair_and_absent_neighbor(angle, case, monkeypatch):
    rotations = tuple((i, 1., (5., 6., 7.)[(i // 15) % 3], 20., 10.)
                      for i in range(0, 180, 15))
    index = len(stress.DESIGNS) + angle // 15
    monkeypatch.setattr(stress, "DESIGNS", stress.DESIGNS + rotations)
    image, pitch, refs, ghost = stress.generate(2, index, case)
    result = analyze_fibers(image, settings=stress.PLANAR)
    paths = [f.coordinates * pitch for f in result.fibers]
    score = stress.evaluate(refs, paths, ghost)
    assert score["paired"] == len(refs) == len(paths)
    assert not (score["mixed_paths"] or score["ghost"])
    labels = result.label_image
    for f in result.fibers:
        assert np.all(labels[tuple(f.coordinates.T)] == f.number)
        assert np.isclose(f.intensity_integrated, image[labels == f.number].sum(dtype=float))
