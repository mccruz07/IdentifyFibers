import numpy as np
import pytest
from identifyfibers_engine.volume import analyze_volume, Settings3D


def measured(mask, spacing=(1.0, 1.0, 1.0)):
    return analyze_volume(
        mask.astype(float), spacing, Settings3D(min_length=0), binary=mask
    )


@pytest.mark.parametrize(
    "axis,expected", [(0, (np.nan, 90)), (1, (90, 0)), (2, (0, 0))]
)
def test_same_physical_length_along_three_axes(axis, expected):
    spacing = np.array([2.0, 1.0, 0.5])
    mask = np.zeros((17, 23, 36), bool)
    p = [3, 3, 3]
    p[axis] = slice(3, 4 + int(12 / spacing[axis]))
    mask[tuple(p)] = True
    r = measured(mask, spacing)
    assert len(r.fibers) == 1
    f = r.fibers[0]
    assert f["PathLength_um"] == pytest.approx(12)
    assert f["EndToEnd_um"] == pytest.approx(12)
    assert np.allclose(
        (f["Azimuth_deg"], f["Inclination_deg"]), expected, equal_nan=True
    )
    assert f["Volume_um3"] == pytest.approx(mask.sum() * spacing.prod())


def test_signed_inclination_and_diagonal_length():
    m = np.zeros((20, 20, 20), bool)
    i = np.arange(3, 14)
    m[16 - i, i, i] = True
    f = measured(m, (2.0, 1.0, 1.0)).fibers[0]
    assert f["PathLength_um"] == pytest.approx(10 * np.sqrt(6))
    assert f["Inclination_deg"] == pytest.approx(-np.degrees(np.arctan(np.sqrt(2))))
    assert f["Azimuth_deg"] == pytest.approx(45)


@pytest.mark.parametrize("spacing", [(0, 1, 1), (-1, 2, 1), (1, np.nan, 2), (1, 1)])
def test_invalid_spacing_rejected(spacing):
    with pytest.raises(ValueError, match="voxel"):
        measured(np.ones((5, 7, 9), bool), spacing)
