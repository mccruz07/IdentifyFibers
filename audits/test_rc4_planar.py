"""Test equivalence to the full-field algorithms and check exported quantities."""
import numpy as np
import pytest
from audits.sato_reference import cp428_sato
from scipy import ndimage as ndi

from identifyfibers_engine import core, fft_orientation as fft
from identifyfibers_engine.geometry import coverage_diagnostic


@pytest.mark.parametrize("size,maxwidth", [(37, 1.), (64, 8.), (70, 15.)])
def test_filter_block_faces_are_invisible(monkeypatch, size, maxwidth):
    signal = np.random.default_rng(43).random((157, 181), dtype=np.float32)
    signal[37:41, :] = 1
    signal[:, 62:68] = 1
    sigmas = np.linspace(.5, maxwidth / 2., 4)
    full = cp428_sato(signal, sigmas)
    monkeypatch.setattr(core, "_TILE_SIDE", size)
    np.testing.assert_array_equal(core._sato_response(signal, sigmas), full.astype(np.float32))


@pytest.mark.parametrize("binary_input", [True, False])
@pytest.mark.parametrize("sparse", [False, True])
def test_parent_optimization_matches_full_frame(monkeypatch, binary_input, sparse):
    # First parent touches two acquisition edges. The second has a hole,
    # a branching structure and a disconnected island of the same parent.
    shape = (234, 317)
    parents = np.zeros(shape, np.int64)
    a, b = (311, 10**10) if sparse else (1, 2)
    parents[:84, :115] = a
    parents[109:206, 148:278] = b
    parents[188:191, 214:220] = 0
    parents[76:101, 150:250] = b
    parents[52:63, 245:315] = b+1
    mask = np.ones(shape, bool)
    mask[147:152, 166:172] = False
    mask[parents == b+1] = False
    binary = np.zeros(shape, bool)
    binary[21:26, :126] = True
    binary[83:87, 143:222] = True
    binary[147:152, 130:300] = True
    binary[120:198, 201:205] = True
    signal = ndi.gaussian_filter(binary.astype(np.float32), .65)
    signal[171, 252] = np.nan
    signal[~mask] = 16
    settings = core.FiberSettings(minimum_length=9, tracing_method='fire2d', pixel_size=.7)
    args = signal, parents, mask, settings, binary if binary_input else None
    actual = core.analyze_fibers(*args)
    assert {f.parent_object for f in actual.fibers} == {a, b}
    assert not np.any(actual.label_image[~mask])
    for f in actual.fibers:
        assert np.all(parents[tuple(f.coordinates.T)] == f.parent_object)
        assert np.all(parents[actual.label_image == f.number] == f.parent_object)
    monkeypatch.setattr(core, "_parent_boxes", lambda labels, margin: [
        (k, (slice(0, shape[0]), slice(0, shape[1]))) for k in (a, b, b+1)])
    expected = core.analyze_fibers(*args)
    for key in vars(expected):
        if key != "fibers":
            np.testing.assert_array_equal(getattr(actual, key), getattr(expected, key), err_msg=key)
    assert len(actual.fibers) == len(expected.fibers)
    for left, right in zip(actual.fibers, expected.fibers):
        for key in vars(left):
            np.testing.assert_array_equal(getattr(left, key), getattr(right, key), err_msg=key)


@pytest.mark.parametrize("count", [0, 1, 45])
def test_coverage_uses_closed_euclidean_disk(count):
    rng = np.random.default_rng(9)
    ref = rng.random((61, 177)) > .7
    paths = np.zeros_like(ref)
    paths.flat[:count] = True
    rng.shuffle(paths, axis=1)
    score, uncovered = coverage_diagnostic(ref, paths)
    expected = ref & (ndi.distance_transform_edt(~paths) > 2) if count else ref
    np.testing.assert_array_equal(uncovered, expected)
    assert score == pytest.approx(100 * (1 - expected.sum() / ref.sum()))


def test_fft_report_reuses_spectrum_and_matches_fresh_render(monkeypatch):
    signal = np.random.default_rng(140).random((122, 176))
    mask = np.zeros(signal.shape, bool)
    mask[11:101, 21:92] = True
    mask[12, 23] = False
    angle, alignment, distribution = fft.fft_orientation(signal, mask, return_distribution=True)
    args = signal, mask, distribution, angle, alignment, .02, .45
    fresh = fft.report_image(*args)
    spectrum = fft._spectrum(signal, mask)
    before = spectrum.copy()
    monkeypatch.setattr(fft, "_windowed_power", lambda *a: pytest.fail("FFT computed twice"))
    np.testing.assert_array_equal(fft.report_image(*args, power=spectrum), fresh)
    np.testing.assert_array_equal(spectrum, before)


def test_curved_paths_and_major_axes_have_separate_summaries():
    pytest.importorskip('cellprofiler_core')
    from identifyfibers import IdentifyFibers
    module = IdentifyFibers()
    y, x = np.ogrid[:106, :105]
    radius = np.hypot(y - 53, x - 51)
    binary = (radius < 35) & (radius > 30) & (y < 53)
    result = core.analyze_fibers(binary.astype(np.float32), segmentation_mask=binary,
                                 settings=core.FiberSettings(tracing_method="fire2d"))
    assert result.fibers
    lengths = np.array([f.centerline_length for f in result.fibers])
    summary = module._summary_measurements(result.fibers)
    for prefix, operation in zip(("Total", "Mean", "Median", "Std"),
                                 (np.sum, np.mean, np.median, np.std)):
        assert summary[prefix+"CenterlineLength"] == pytest.approx(operation(lengths))
    assert summary["MeanLength"] != pytest.approx(summary["MeanCenterlineLength"])
    assert module._make_summary_rows(result.fibers)[1][1] == f"{lengths.mean():.3f}"
    empty = module._summary_measurements([])
    assert empty["TotalCenterlineLength"] == 0
    assert np.isnan(empty["MeanCenterlineLength"])


def test_no_preferred_axis_when_perpendicular_populations_cancel():
    pytest.importorskip('cellprofiler_core')
    from identifyfibers import IdentifyFibers
    mean, spread, alignment = IdentifyFibers._axial_orientation_statistics([0, 90])
    assert np.isnan(mean) and np.isnan(spread) and alignment == 0
    mean, spread, alignment = IdentifyFibers._axial_orientation_statistics([1, 179])
    assert min(mean, 180-mean) < 1e-8 and spread == pytest.approx(1, abs=.001)
    assert alignment > .999
