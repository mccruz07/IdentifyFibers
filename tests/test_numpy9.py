"""Numerical compatibility checks independent of NumPy's promotion rules."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
from skimage.filters import threshold_otsu

from audits.sato_reference import cp428_sato
from identifyfibers_engine import core, thresholds


@pytest.mark.parametrize("width,expected", [
    (8., "3a32458d7fc948d4114807e5127e0579408dc1df1a6b664df1000c5a7931b948"),
    (15., "966df88b3bb5a10e11da985d67b2dd638f83d67f3dcd906d348450aa6583f21a"),
])
def test_numpy_scalar_scales_preserve_cellprofiler_response(monkeypatch, width, expected):
    with np.load(Path(__file__).parent / "fixtures" / "sato_cp428.npz") as ref:
        signal = ref["input"]
    scales = np.linspace(.5, width / 2, 4)
    # Frozen from skimage 0.18.3 with NumPy 1.23.5 on Python 3.9.25:
    # raw = filters.sato(signal, sigmas=scales, black_ridges=False, mode="constant")
    # expected = sha256(raw.astype("<f4").tobytes()).hexdigest()
    reference = cp428_sato(signal, scales)
    assert sha256(reference.astype("<f4").tobytes()).hexdigest() == expected
    for step in (13, 1024):
        monkeypatch.setattr(core, "_TILE_SIDE", step)
        actual = core._sato_response(signal, scales)
        np.testing.assert_array_equal(actual, reference)


@pytest.mark.parametrize("values", [
    np.array([0., 0., .25, .5, 1.], np.float32),
    np.array([1., 1., 1.], np.float32),
    np.array([.15, .8, .82], np.float64),
])
def test_valid_otsu_result_keeps_dtype_and_bytes(values):
    result = thresholds.threshold_otsu(values)
    reference = threshold_otsu(values)
    assert result.dtype == reference.dtype
    assert result.tobytes() == reference.tobytes()


def test_recover_indistinguishable_histogram_edges_only(monkeypatch):
    values = np.array([.29427135, .29427135, .29427522, .29427522], np.float32)
    initial = values.copy()
    calls = []

    def limited_histogram(data):
        calls.append(data)
        if data.dtype == np.float32:
            raise ValueError("Too many bins for data range. Cannot create 256 finite-sized bins.")
        return threshold_otsu(data)

    monkeypatch.setattr(thresholds, "_otsu", limited_histogram)
    result = thresholds.threshold_otsu(values)
    assert len(calls) == 2
    np.testing.assert_array_equal(calls[1], [0., 0., 1., 1.])
    assert calls[1].dtype == np.float64
    assert result == threshold_otsu(values.astype(np.float64))
    np.testing.assert_array_equal(values, initial)


def test_otsu_propagates_other_errors(monkeypatch):
    def broken(data):
        raise ValueError("invalid histogram")

    monkeypatch.setattr(thresholds, "_otsu", broken)
    with pytest.raises(ValueError, match="invalid histogram"):
        thresholds.threshold_otsu(np.array([0., 1.], np.float32))
