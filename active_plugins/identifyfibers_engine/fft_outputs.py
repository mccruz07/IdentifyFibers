"""CellProfiler images whose pixels are drawn on demand, with bounded source retention.

The numerical FFT measurements are always ready at the end of run(). A
pipeline that exports measurements alone usually skips both Matplotlib RGB canvases.
"""
from cellprofiler_core.image import Image

from .fft_orientation import distribution_image, report_image


# Per pending report. A 2048-square float32 field plus float64 spectrum
# fits. For larger inputs return the fixed-size RGB result immediately.
# This is a storage budget only. No pixel data is discarded or subsampled.
_MAX_PENDING_BYTES = 64 * 1024**2


class _Chart(Image):
    """Register like a normal Image, including replacement and release."""

    def __init__(self, draw, *args, **kwargs):
        super().__init__()
        self._pending = (draw, args, kwargs)

    def get_image(self):
        if self._pending is not None:
            draw, args, kwargs = self._pending
            self.set_image(draw(*args, **kwargs))
        return super().get_image()

    def set_image(self, image, convert=True):
        super().set_image(image, convert)
        self._pending = None

    # Both spellings in CP4 are properties bound to the base getter.
    image = pixel_data = property(get_image, set_image)


def charts(input_data, distribution, angle, alignment, low, high, power):
    """Freeze the signal at measurement time in case a later module edits it."""
    plot = _Chart(distribution_image, distribution, angle, alignment)
    # When power is supplied the renderer uses the valid field already
    # encoded in it. No input mask or workspace reference needs to survive.
    args = (None, distribution, angle, alignment, low, high)
    retained = input_data.nbytes + (0 if power is None else power.nbytes)
    if retained > _MAX_PENDING_BYTES:
        report = Image(report_image(input_data, *args, power=power))
    else:
        report = _Chart(report_image, input_data.copy(), *args, power=power)
    return plot, report
