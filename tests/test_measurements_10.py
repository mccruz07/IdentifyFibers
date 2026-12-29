"""Volume statistics and independent 2D reference data."""
import numpy as np
import pytest

from identifyfibers_engine import core
from identifyfibers_engine.volume_summary import summarize, parent_summaries, table_rows, SUMMARY_KEYS


def _fiber(parent, length, intensity, size):
    return dict(parent=parent, PathLength_um=length, ApparentWidth_um=2.,
                Volume_um3=.25*size, Straightness=.9, IntensityMean=intensity,
                IntensityIntegrated=intensity*size, TouchesImageEdge=1, FallbackTrace=0)


def test_statistics_preserve_physical_and_intensity_units_and_parent_order():
    fibers = [_fiber(3, 10, .25, 24), _fiber(1, 2, 1., 5), _fiber(1, 3, .25, 8)]
    summary = summarize(fibers)
    expected = dict(MeanPathLength_um=5., MedianPathLength_um=3., TotalPathLength_um=15.,
                    MeanApparentWidth_um=2., TotalVolume_um3=9.25, MeanStraightness=.9,
                    MeanObjectIntensity=.5, TotalIntegratedIntensity=13., EdgeCount=3,
                    FallbackCount=0)
    assert summary == pytest.approx(expected)
    grouped = parent_summaries(fibers, 3)
    np.testing.assert_equal(grouped['MeanPathLength_um'], [2.5, np.nan, 10.])
    np.testing.assert_equal(grouped['TotalIntegratedIntensity'], [7., 0., 6.])
    for k in ['TotalVolume_um3', 'TotalPathLength_um', 'TotalIntegratedIntensity', 'EdgeCount']:
        assert grouped[k].sum() == pytest.approx(summary[k])


def test_empty_summary_does_not_invent_zero_length_measurements():
    summary = summarize([])
    assert set(summary) == set(SUMMARY_KEYS)
    for k, value in summary.items():
        if k.startswith(("Mean", "Median")):
            assert np.isnan(value)
        else:
            assert value == 0.
    assert all(arr.shape == (0,) for arr in parent_summaries([], 0).values())
    rows = table_rows(0, summary, (.8, .25, .25))
    assert ["Mean length", "—", "µm"] in rows
    assert ["Total volume", "0", "µm³"] in rows
    assert ["Voxel size Z", "0.8", "µm"] in rows


def test_invalid_parent_cannot_be_moved_to_last_group():
    with pytest.raises(ValueError, match="parent"):
        parent_summaries([_fiber(0, 5, .1, 10)], 1)


def test_sato_against_frozen_cellprofiler_reference():
    from pathlib import Path

    with np.load(Path(__file__).parent / "fixtures" / "sato_cp428.npz") as ref:
        for scales, name in (([.5], "fine"), ([.5, 1., 2.25, 4.], "combined")):
            actual = core._sato_response(ref["input"], scales)
            assert actual.dtype == ref[name].dtype
            np.testing.assert_array_equal(actual, ref[name])
