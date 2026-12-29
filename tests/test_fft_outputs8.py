"""Exercise CP's actual image registry with and without downstream plots."""
import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.image import Image, ImageSetList
from identifyfibers_engine.fft_outputs import charts
from identifyfibers_engine import fft_orientation as fft


@pytest.mark.parametrize("has_signal", [False, True])
def test_chart_is_identical_after_input_changes_and_repeated_reads(has_signal):
    data = np.random.default_rng(42).normal(size=(51, 63)).astype(np.float32)
    valid = np.zeros_like(data, bool)
    if has_signal:
        valid[1:-2, 4:-7] = True
        valid[11, 12] = False
    power = fft._spectrum(data, valid)
    angle, align, dist = fft._power_orientation(power, .02, .45, True)
    expected = (fft.distribution_image(dist, angle, align),
                fft.report_image(data, valid, dist, angle, align, .02, .45, power=power))
    cases = charts(data, dist, angle, align, .02, .45, power)
    registry = ImageSetList().get_image_set(0)
    for name, img in zip(('plot','report'), cases):
        registry.add(name, img)
        assert img._pending is not None
    data.fill(-2)
    for i, name in enumerate(('plot','report')):
        img = registry.get_image(name, must_be_rgb=True)
        assert img._pending is None
        assert img.get_image() is img.pixel_data is img.image
        assert img.pixel_data.tobytes() == Image(expected[i]).pixel_data.tobytes()
        assert registry.get_image(name).pixel_data is img.pixel_data


def test_replacing_unread_chart_releases_its_pending_source():
    plot, report = charts(np.zeros((40, 40)), None, np.nan, np.nan, .02, .45, None)
    for img in (plot, report):
        img.pixel_data = np.ones((10, 11))
        assert img._pending is None
        assert np.all(img.image == 1)


@pytest.mark.parametrize('has_signal', [True, False])
def test_large_report_keeps_only_the_rendered_pixels(monkeypatch, has_signal):
    from identifyfibers_engine import fft_outputs
    image = np.random.default_rng(7).random((52, 60)).astype(np.float32)
    mask = np.full_like(image, has_signal, dtype=bool)
    power = fft._spectrum(image, mask)
    ang, align, dist = fft._power_orientation(power, .02, .45, True)
    budget = image.nbytes + (0 if power is None else power.nbytes)
    monkeypatch.setattr(fft_outputs, '_MAX_PENDING_BYTES', budget)
    _, lazy = charts(image, dist, ang, align, .02, .45, power)
    assert lazy._pending is not None
    monkeypatch.setattr(fft_outputs, '_MAX_PENDING_BYTES', budget - 1)
    plot, eager = charts(image, dist, ang, align, .02, .45, power)
    assert plot._pending is not None
    assert type(eager) is Image
    image.fill(-2)
    assert eager.pixel_data.tobytes() == lazy.pixel_data.tobytes()
