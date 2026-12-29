"""Transverse support for weak 2D ridges anchored by Ridge hysteresis.

The structure tensor estimates the normal independently of the Hessian.
This lets the local transverse curvature reject a bright shoulder between
parallel lines, even if the longitudinal intensity also varies. The
procedure restricts the support available to the existing FIRE tracer.
"""

import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtri
from skimage import morphology

from .coherence import _differences


def _noise(signal, region):
    """Robust single-pixel noise estimate from adjacent raw samples.

    For independent Gaussian noise, differences have SD sqrt(2) times
    the population SD. The median magnitude of centered Gaussian noise
    is Phi^-1(.75) times its SD. Gradients and spatial correlations can
    bias this estimate, so we also keep the low-class estimate as a floor.
    """
    scales = []
    for axis in (0, 1):
        x = np.moveaxis(signal, axis, 0)
        keep = np.moveaxis(region, axis, 0)
        d = np.diff(x, axis=0)[keep[1:] & keep[:-1]]
        if d.size:
            np.abs(d, out=d)
            scales.append(np.median(d, overwrite_input=True))
    return float(np.mean(scales)) / (np.sqrt(2.) * ndtri(.75)) if scales else 0.


def _normal(gx, gy, scale, index):
    """Unit doubled angles of the gradient tensor's principal eigenvector."""
    c = ndi.gaussian_filter(gx * gx - gy * gy, scale).ravel()[index]
    s = ndi.gaussian_filter(2 * gx * gy, scale).ravel()[index]
    norm = np.hypot(c, s)
    np.divide(c, norm, out=c, where=norm > 0)
    np.divide(s, norm, out=s, where=norm > 0)
    return c, s


def _curvature(signal, region, radius, support):
    """Test local curvature and rule out false turns at end caps."""
    index = np.flatnonzero(support)
    if not index.size:
        return
    # For a Gaussian line with intrinsic sigma s, the scale-normalized
    # transverse response peaks at smoothing sigma sqrt(2) * s.
    fine = radius / np.sqrt(2.)
    image = ndi.gaussian_filter(signal, fine)
    if not region.all():
        weight = ndi.gaussian_filter(region.astype(np.float32), fine)
        np.divide(image, weight, out=image, where=weight > 0.)
        del weight
    gy = _differences(image, region, 0)
    gx = _differences(image, region, 1)
    dxx = ndi.correlate1d(image, [1., -2., 1.], axis=1).ravel()[index]
    dyy = ndi.correlate1d(image, [1., -2., 1.], axis=0).ravel()[index]
    dxy = ndi.correlate1d(image, [-.5, 0., .5], axis=0)
    dxy = ndi.correlate1d(dxy, [-.5, 0., .5], axis=1).ravel()[index]
    del image
    # H_nn - H_tt = (H_xx - H_yy) cos(2a) + 2 H_xy sin(2a).
    # At a local ridge the transverse curvature is nonpositive and no
    # greater than the axial curvature. If isotropic, use the Laplacian.
    trace = dxx + dyy
    diff = dxx - dyy
    del dxx, dyy
    c, s = _normal(gx, gy, radius, index)
    delta = diff * c + 2 * s * dxy
    keep = (delta <= 0) & (trace + delta <= 0)
    del c, s, delta
    # A terminal edge can rotate the normal towards the end of the line,
    # making two adjacent ends look like a turn. Recheck concavity over a
    # full width. If axial curvature now dominates, require a transverse
    # maximum within one radius, using the Taylor offset -I_n / H_nn.
    c, s = _normal(gx, gy, 2 * radius, index)
    delta = diff * c + 2 * s * dxy
    twice = trace + delta
    keep &= twice <= 0
    ambiguous = keep & (delta > 0)
    if ambiguous.any():
        at = index[ambiguous]
        x, y = gx.ravel()[at], gy.ravel()[at]
        # I_n**2 from n n^T. Avoid division by a small curvature.
        projection = (x*x + y*y + c[ambiguous]*(x*x - y*y) + 2*s[ambiguous]*x*y) / 2
        h = twice[ambiguous] / 2
        keep[ambiguous] = (h < 0) & (projection <= (h * radius)**2)
    support.flat[index] = keep


def _gain(radius):
    """SD gain of the same finite, separable Gaussian in two dimensions."""
    half = int(4 * radius + .5)
    kernel = np.exp(-.5 * (np.arange(-half, half + 1) / radius) ** 2)
    kernel /= kernel.sum()
    return float(kernel @ kernel)


def refine(binary, enhanced, region, cfg, evidence):
    """Return only supported components anchored by the first Ridge pass.

    Keep weak continuations and close gaps only inside the eligible domain.
    Update the local evidence so that a subsequent two-track fit cannot
    reinstate a rejected valley using a broader raw foreground class.
    """
    if not binary.any() or "signal" not in evidence or "low" not in evidence:
        return binary
    signal = evidence["signal"]
    radius = evidence["radius"]
    # The low Otsu class may contain just the lower tail of a noisy
    # background. Estimate its center outside the accepted mask as well.
    # A dense bundle should not contribute its bright interior twice.
    outside = signal[region & ~binary]
    bg = max(evidence["bg"], np.median(outside, overwrite_input=True)) if outside.size else evidence["bg"]
    del outside
    noise = max(evidence["noise"], _noise(signal, region))
    # Universal noise envelope for the smoothed support, not a p-value.
    limit = bg + noise * _gain(radius) * np.sqrt(2 * np.log(region.sum()))
    support = region & (signal > bg) & (evidence["smooth"] > limit)
    _curvature(signal, region, radius, support)
    eligible = support & (enhanced > 0) & (enhanced >= evidence["low"])
    if cfg.closing_radius > 0:
        eligible = morphology.closing(eligible, morphology.disk(cfg.closing_radius)) & support
    components, n = ndi.label(eligible, structure=np.ones((3, 3), bool))
    keep = np.zeros(n + 1, bool)
    keep[components[binary]] = True
    keep[0] = False
    keep &= np.bincount(components.ravel(), minlength=n + 1) >= cfg.minimum_area
    refined = keep[components]
    evidence.update(bg=bg, noise=noise, foreground=refined.copy())
    return refined
