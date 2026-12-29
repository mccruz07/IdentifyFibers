"""Tangent-aligned evidence for a dim interval between two bright 3-D arms."""
import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtri
from scipy.spatial import cKDTree

from .volume_fade import _extended, _kernel
from .volume_geometry import _curve_metrics
from .volume_ridges import _CONNECTED, acceptable, supported_path


def _cylinder(center, direction, half_length, radius, sigma2, spacing, shape):
    """Matched radial weights on measured voxel centers inside a finite cylinder."""
    reach = np.abs(direction)*half_length + radius*np.sqrt(np.maximum(0., 1-direction**2))
    lo = np.maximum(np.floor((center-reach)/spacing).astype(int), 0)
    hi = np.minimum(np.ceil((center+reach)/spacing).astype(int)+1, shape)
    box = tuple(slice(a, b) for a, b in zip(lo, hi))
    # Broadcast three short vectors instead of materializing N x 3 coordinates.
    axes = [np.arange(a, b)*d-x for a, b, d, x in zip(lo, hi, spacing, center)]
    z, y, x = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    t = z*direction[0] + y*direction[1] + x*direction[2]
    radial2 = np.maximum(0., (z*z+y*y+x*x) - t*t)
    weights = np.exp(-.5*radial2/sigma2)
    weights[(np.abs(t) > half_length) | (radial2 > radius**2)] = 0.
    return box, weights


def cylindrical_support(path, test, spacing, contrast, valid, floor, n, cfg, span):
    """Check each weak sample using a tangent-aligned matched filter.

    Pool up to one width along the tangent at the middle enhancement scale.
    Limit positive evidence to the contrast cutoff. Propagate the effective
    small-scale noise through the composed discrete kernels. This is a
    screen for spatial support, not a p-value in correlated background.
    Smoothed positions only center the test, never the measured paths.
    """
    smooth, _, _ = _curve_metrics(path, spacing)
    xyz = path*spacing
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xyz, axis=0), axis=1))]
    grid = np.linspace(0., arc[-1], len(smooth))

    def sample(times, axis, coords):
        return np.column_stack([np.interp(times, axis, x) for x in coords.T])

    times = arc[test]
    width = cfg.width_max
    centers = sample(times, grid, smooth)
    directions = sample(times+width, arc, xyz) - sample(times-width, arc, xyz)
    lengths = np.linalg.norm(directions, axis=1)
    if not len(times) or np.any(lengths <= 0):
        return False
    directions /= lengths[:, None]

    sigma2 = cfg.width_min * width / 4
    small = cfg.width_min / (2*spacing)
    kernels = [_kernel(s) for s in small]
    gain = np.prod([np.linalg.norm(k) for k in kernels])
    padding = [(len(k)//2, len(k)//2) for k in kernels]
    envelope = (floor / 3) * np.sqrt(2*np.log(n)) / gain
    for center, direction in zip(centers, directions):
        box, weights = _cylinder(center, direction, min(span, width)/2,
                                 width/2, sigma2, spacing, contrast.shape)
        observed = np.minimum(floor, contrast[box])
        if valid is not None:
            # A hard ROI boundary removes a sample from both the
            # matched response and its propagated noise.
            outside = ~valid[box]
            weights[outside] = 0.
            observed[outside] = 0.
        total = np.sum(weights * observed)
        # Include convolution tails even at the local box edges.
        kernel = ndi.gaussian_filter(np.pad(weights, padding), small, mode='constant')
        if not total > envelope * np.linalg.norm(kernel.ravel()):
            return False
    return True


def _preserved(path, earlier, spacing):
    """Only replace a terminal subtrace covered to within one adjacent voxel."""
    if not np.any(np.all(path[[0, -1], None, :] == earlier[None, [0, -1], :], axis=2)):
        return False
    _, nearest = cKDTree(path*spacing).query(earlier*spacing)
    # At coarse Z sampling a closer point in physical space can lie two
    # lateral voxels away while an adjacent one sits in the next plane.
    # Search only the rejected matches again, within the original 26-cell
    # neighborhood. Still choose the closest physical point and check order.
    rejected = np.flatnonzero(np.any(np.abs(path[nearest]-earlier) > 1, axis=1))
    if len(rejected):
        nearby = cKDTree(path).query_ball_point(earlier[rejected], 1, p=np.inf)
        for i, ids in zip(rejected, nearby):
            if not ids:
                return False
            distances = np.linalg.norm((path[ids]-earlier[i])*spacing, axis=1)
            nearest[i] = ids[np.argmin(distances)]
    steps = np.diff(nearest)
    return (steps >= 0).all() or (steps <= 0).all()


def _clearance(path, bright, original, contrast, fixed, spacing, floor):
    """Limit the pooling length to the interval outside both bright tips.

    Use the same Gaussian blur proxy as the dip test. Remove from each
    side the distance at which its predicted tail reaches half the cutoff.
    """
    i = np.flatnonzero(bright & (original == original[0]))[-1]
    j = np.flatnonzero(bright & (original == original[-1]))[0]
    if j <= i+1:
        return 0.
    amp = np.median(contrast[tuple(path[bright].T)])
    radius = ndi.distance_transform_edt(np.pad(fixed, 1), sampling=spacing).max()
    sigma = 2*radius / np.sqrt(8*np.log(2.))
    return np.linalg.norm((path[j]-path[i])*spacing) + 2*sigma*ndtri(floor/(2*amp))


def extend(accepted, routes, contrast, floor, spacing, cfg, n, valid,
           strong, possible, groups, anchors):
    """Consider unresolved pairs only. Never chain accepted repairs."""
    if floor <= 0 or np.count_nonzero(anchors) < 2:
        return

    # Zero contrast, masked voxels and unsupported Sato responses are barriers.
    # Include previous repairs so a prior path cannot be consumed by two
    # different groups when its dim section falls below the low Sato cutoff.
    domain = accepted | (possible & (contrast > 0))
    if valid is not None:
        domain &= valid
    labels, count = ndi.label(domain, _CONNECTED)
    del domain
    bins = np.zeros(len(anchors), int)
    bins[groups[strong]] = labels[strong]
    multiplicity = np.bincount(bins[anchors], minlength=count+1)
    multiplicity[0] = 0
    old = {}
    for i, route in enumerate(routes):
        key = labels[tuple(route[0])]
        if groups[tuple(route[0])] != groups[tuple(route[-1])] or key in old:
            multiplicity[key] = 0
        old[key] = i
    keys = np.flatnonzero(multiplicity == 2)
    if not len(keys):
        return
    # Build boxes only for the eligible pairs, not every background speck.
    remap = np.zeros(count+1, labels.dtype)
    remap[keys] = np.arange(1, len(keys)+1)
    for plane in labels:
        plane[:] = remap[plane]
    boxes = ndi.find_objects(labels, max_label=len(keys))
    for local, (key, box) in enumerate(zip(keys, boxes), 1):
        component = labels[box] == local
        fixed = component & accepted[box]
        path = supported_path(contrast[box], component, fixed, spacing, cfg,
                              floor=floor)
        if path is None or not acceptable(path, contrast[box], floor, spacing, cfg):
            continue
        original = groups[box][tuple(path.T)]
        ends = original[[0, -1]]
        if ends[0] == ends[1] or not anchors[ends].all():
            continue
        bright = strong[box][tuple(path.T)]
        if not all(_extended(path, bright & (original == end), spacing, cfg.width_max)
                   for end in ends):
            continue
        span = _clearance(path, bright, original, contrast[box], fixed, spacing, floor)
        if not span > 0:
            continue
        test = ~fixed[tuple(path.T)]
        path += [s.start for s in box]
        if key in old and not _preserved(path, routes[old[key]], spacing):
            continue
        if not cylindrical_support(path, test, spacing, contrast, valid, floor, n, cfg, span):
            continue
        accepted[tuple(path.T)] = True
        if key in old:
            routes[old[key]] = path
        else:
            routes.append(path)
