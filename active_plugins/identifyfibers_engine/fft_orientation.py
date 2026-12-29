"""Experimental Fourier-based axial image orientation, not FiberFit."""
import numpy as np


def _windowed_power(data, region):
    """Scale the valid contrast before computing a relative power distribution."""
    # Boolean indexing makes a private copy. Reuse it when all pixels are
    # valid and free it before allocating the complex FFT workspace.
    relative = data[region]
    relative -= relative[0]
    scale = max(abs(relative.min()), abs(relative.max()))
    if scale > 0:
        relative /= scale
        relative -= relative.mean()
    if relative.size == data.size:
        centered = relative.reshape(data.shape)
    else:
        centered = np.zeros(data.shape, dtype=float)
        centered[region] = relative
    del relative
    # Preserve the outer product before multiplication (same rounding).
    y, x = np.hanning(data.shape[0]), np.hanning(data.shape[1])
    for i in range(0, data.shape[0], 64):
        centered[i:i+64] *= np.outer(y[i:i+64], x)
    return np.abs(np.fft.fft2(centered)) ** 2


def fft_orientation(image, mask=None, low_frequency=0.02, high_frequency=0.45, return_distribution=False):
    """Return dominant axial angle and power-weighted axial resultant.

    Frequencies are cycles/pixel. Image x points right and y points down.
    Regions are cropped to their bounding rectangle; mask edges can bias FFT.
    """
    if not (0 <= low_frequency < high_frequency <= 0.5):
        raise ValueError("Expected 0 <= low < high <= 0.5 cycles/pixel")
    return _power_orientation(_spectrum(image, mask), low_frequency, high_frequency, return_distribution)


def _spectrum(image, mask):
    """Compute the power once per field and share it with the FFT report."""
    image = np.asarray(image)
    if image.ndim != 2:
        raise ValueError("Expected a 2D image")
    if mask is not None and np.shape(mask) != image.shape:
        raise ValueError("FFT mask must match image dimensions")
    valid = np.isfinite(image)
    if mask is not None:
        valid &= np.asarray(mask, dtype=bool)
    if np.count_nonzero(valid) < 16:
        return None
    ys = np.flatnonzero(valid.any(axis=1))
    xs = np.flatnonzero(valid.any(axis=0))
    box = np.s_[ys[0]:ys[-1]+1, xs[0]:xs[-1]+1]
    return _windowed_power(np.asarray(image[box], dtype=float), valid[box])


def _power_orientation(power, low_frequency, high_frequency, return_distribution):
    if power is None or min(power.shape) < 4:
        return (np.nan, np.nan, None) if return_distribution else (np.nan, np.nan)
    fy = np.fft.fftfreq(power.shape[0])[:, None]
    fx = np.fft.fftfreq(power.shape[1])[None, :]
    radius = np.hypot(fy, fx)
    use = (radius >= low_frequency) & (radius <= high_frequency) & (radius > 0)
    del radius
    weights = np.where(use, power, 0.0)
    total = float(weights.sum())
    if not np.isfinite(total) or total <= np.finfo(float).eps:
        return (np.nan, np.nan, None) if return_distribution else (np.nan, np.nan)
    angle = np.arctan2(fy, fx)
    angle += np.pi / 2
    # Keep the full grid in C order to retain the original reduction tree.
    moment = np.empty_like(angle)

    def project(transform):
        np.multiply(angle, 2, out=moment)
        transform(moment, out=moment)
        np.multiply(weights, moment, out=moment)
        return float(moment.sum() / total)

    c = project(np.cos)
    s = project(np.sin)
    del moment
    alignment = float(np.clip(np.hypot(c, s), 0, 1))
    orientation = float((np.degrees(np.arctan2(s, c)) / 2) % 180) if alignment > 1e-12 else np.nan
    if return_distribution:
        np.degrees(angle, out=angle)
        np.mod(angle, 180, out=angle)
        histogram, edges = np.histogram(angle[use], bins=36, range=(0, 180), weights=weights[use])
        return orientation, alignment, (edges, histogram / total)
    return orientation, alignment


def draw_distribution(ax, distribution, orientation, alignment, fontsize=10):
    """Draw into native axes: labels stay readable when the window resizes."""
    if distribution is None:
        ax.text(.5, .5, "No valid FFT signal", ha="center", va="center", transform=ax.transAxes)
    else:
        edges, weights = distribution
        ax.bar(edges[:-1], weights, width=np.diff(edges), align="edge", color="#428bca")
        if np.isfinite(orientation):
            ax.axvline(orientation, color="crimson", linestyle="--", linewidth=1.2)
            ax.text(.98, .96, f"Orientation: {orientation:.1f}°", ha="right", va="top",
                    transform=ax.transAxes, fontsize=fontsize,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=.8))
    label = f"{alignment:.3f}" if np.isfinite(alignment) else "undefined"
    ax.set(xlim=(0, 180), xlabel="Orientation (degrees)", ylabel="FFT power fraction",
           title=f"FFT alignment: {label}")
    ax.set_xticks(np.arange(0, 181, 30))
    ax.tick_params(labelsize=fontsize)
    ax.xaxis.label.set_size(fontsize)
    ax.yaxis.label.set_size(fontsize)
    ax.title.set_size(fontsize + 1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)


def distribution_image(distribution, orientation, alignment):
    """Render the binned axial spectrum as a CellProfiler-compatible RGB image."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(8, 5), dpi=150)
    canvas = FigureCanvasAgg(fig)
    draw_distribution(fig.add_subplot(111), distribution, orientation, alignment, fontsize=14)
    fig.tight_layout()
    canvas.draw()
    return np.asarray(canvas.buffer_rgba())[..., :3].astype(np.float32) / 255.0


_COMPUTE = object()


def report_image(image, mask, distribution, orientation, alignment, low, high, *, power=_COMPUTE):
    """Create an illustrative full-image FFT report, not a FiberFit fit."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    data = np.asarray(image, dtype=float)
    if power is _COMPUTE:
        power = _spectrum(data, mask)
    fig = Figure(figsize=(12, 12), dpi=150)
    canvas = FigureCanvasAgg(fig)
    grid = fig.add_gridspec(3, 2, height_ratios=[1, 1, .24])
    ax = fig.add_subplot(grid[0, 0]); ax.imshow(data, cmap="gray"); ax.set_title("Input image"); ax.axis("off")
    ax = fig.add_subplot(grid[0, 1])
    if power is not None:
        power = np.fft.fftshift(power)
        fy = np.fft.fftshift(np.fft.fftfreq(power.shape[0]))[:, None]
        fx = np.fft.fftshift(np.fft.fftfreq(power.shape[1]))[None, :]
        freq = np.hypot(fy, fx)
        power[(freq < low) | (freq > high)] = 0
        ax.imshow(np.log1p(power), cmap="gray")
        del freq, power
    ax.set_title("Band-pass FFT power (log)"); ax.axis("off")
    polar = fig.add_subplot(grid[1, 0], projection="polar")
    hist = fig.add_subplot(grid[1, 1])
    if distribution is not None:
        edges, weights = distribution
        centers = (edges[:-1] + edges[1:]) / 2
        theta = np.deg2rad(centers)
        polar.plot(np.r_[theta, theta + np.pi, theta[0] + 2*np.pi], np.r_[weights, weights, weights[0]], color="black")
        if np.isfinite(orientation):
            for direction in (orientation, orientation + 180):
                polar.axvline(np.deg2rad(direction), color="crimson", linestyle="--")
            hist.axvline(orientation, color="crimson", linestyle="--", label=f"Mean {orientation:.1f}°")
            hist.legend()
        hist.bar(edges[:-1], weights, width=np.diff(edges), align="edge", color="#428bca")
    else:
        hist.text(.5, .5, "No valid FFT signal", ha="center", transform=hist.transAxes)
    polar.set_theta_zero_location("E"); polar.set_theta_direction(-1); polar.set_title("Axial angular distribution")
    hist.set(xlim=(0, 180), xlabel="Orientation (degrees)", ylabel="FFT power fraction", title="Angular distribution")
    ax = fig.add_subplot(grid[2, :]); ax.axis("off")
    ax.text(.5, .7, f"Axial mean orientation: {orientation:.2f}°     Axial alignment: {alignment:.3f}", ha="center", fontsize=12)
    ax.text(.5, .25, f"Frequency band: {low:g}–{high:g} cycles/pixel", ha="center", fontsize=10)
    hist.tick_params(labelsize=12)
    hist.xaxis.label.set_size(13); hist.yaxis.label.set_size(13)
    hist.title.set_size(15); polar.title.set_size(15)
    fig.tight_layout(); canvas.draw()
    return np.asarray(canvas.buffer_rgba())[..., :3].astype(np.float32) / 255.0
