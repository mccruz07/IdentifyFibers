"""Photometric support and end association for isolated 3-D tubes."""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.special import ndtr

from .geodesic import shortest_path
from .volume_geometry import OFFSETS, _curve_metrics

_CONNECTED = np.ones((3, 3, 3), bool)


def spatial_support(raw, valid):
    """Apply the planar independent-noise screen over 13 undirected voxel offsets.

    For E valid pairs the null standard deviation of their sum of centered
    products is variance * sqrt(E). Use the same field-size envelope as the
    raw signal seeds. Structured background can also pass this test.
    """
    values = raw if valid.all() else raw[valid]
    n = values.size
    if n < 2 or values.min() == values.max():
        return False
    envelope = np.var(values, dtype=float) * np.sqrt(2 * np.log(n))
    centered = np.zeros(raw.shape, dtype=np.float32)
    np.subtract(raw, np.mean(values, dtype=float), out=centered, where=valid, dtype=float)
    for offset in OFFSETS:
        if offset <= (0, 0, 0):
            continue
        a = tuple(slice(max(0, -u), k - max(0, u)) for u, k in zip(offset, raw.shape))
        b = tuple(slice(max(0, u), k - max(0, -u)) for u, k in zip(offset, raw.shape))
        pairs = np.count_nonzero(valid[a] & valid[b])
        if pairs and np.einsum("ijk,ijk->", centered[a], centered[b], dtype=float) > envelope * np.sqrt(pairs):
            return True
    return False


def _ends(points, projection, contrast, radius):
    """Pick the brightest core voxel near each end of the main axis."""
    ends = []
    for t in (projection, -projection):
        cap = points[t >= t.max() - radius]
        ends.append(tuple(cap[np.argmax(contrast[tuple(cap.T)])]))
    return ends


def _has_arms(core, point, axis, spacing, width):
    """Veto a persistent pair of disconnected lobes in transverse sections.

    Stop 26-connectivity at section boundaries. A second long arm, loop or
    parallel crest should not be consumed as a single continuous tube.
    """
    cross = np.moveaxis(core, axis, 0)
    adjacent = np.zeros_like(_CONNECTED)
    adjacent[1] = True
    regions, n = ndi.label(cross, adjacent)
    if n == len(cross) and np.all(cross.any(axis=(1, 2))):
        return False
    # Count connected pieces separately per plane.
    ids = regions[tuple(point.T[[axis] + [i for i in range(3) if i != axis]])]
    plane = np.empty(n + 1, dtype=int)
    plane[ids] = point[:,axis]
    multiple = np.bincount(plane[1:], minlength=len(cross)) > 1
    return np.count_nonzero(multiple)*spacing[axis] >= width


def _paired_outliers(stray):
    """An isolated boundary measurement alone does not establish a side branch."""
    if len(stray) < 2:
        return False
    seen = set()
    for p in map(tuple, stray):
        if any((p[0]+a, p[1]+b, p[2]+c) in seen for a, b, c in OFFSETS):
            return True
        seen.add(p)
    return False


def _axial_outliers(edge, center, signal, support, spacing, radius):
    """Test boundary voxels against a subvoxel estimate of the axial crest.

    A geodesic samples actual voxels. Its measured trajectory is unchanged.
    Along a coarse Z axis a bright crest between planes can cause the
    boundary cells opposite the chosen sample to appear beyond the width.
    Use a concave fit only inside the measured three-voxel support and never
    allow the guide outside the original center voxel.
    """
    outside = np.ones(len(edge), bool)
    z, y, x = center.T
    k = np.flatnonzero((z > 0) & (z + 1 < len(signal)))
    if not len(k):
        return outside
    z, y, x = center[k].T
    valid = support[z-1, y, x] & support[z, y, x] & support[z+1, y, x]
    low = signal[z-1, y, x].astype(float)
    top = signal[z, y, x].astype(float)
    high = signal[z+1, y, x].astype(float)
    curvature = 2*top - low - high
    slope = (high-low)/2
    valid &= (curvature > 0) & (abs(slope) <= curvature)
    shift = np.clip(slope[valid]/curvature[valid], -.5, .5)
    k = k[valid]
    offset = (edge[k] - center[k]).astype(float)
    offset[:, 0] -= shift
    physical = np.maximum(abs(offset)-.5, 0.) * spacing
    outside[k] = np.sum(physical**2, axis=1) > radius**2
    return outside


def turn_span(cfg, spacing):
    """For a dim bend, compare tangents across one nominal width.

    Using the widest admissible bundle to measure the turn of a thin
    filament can turn a succession of small bends into a single corner.
    Resolve at least one sample on the coarsest axis. Only the direction
    estimator uses this span. Keep the angle and the notch veto unchanged.
    """
    return max(np.sqrt(cfg.width_min * cfg.width_max), max(spacing))


def supported_path(signal, valid, core, spacing, cfg, *, distance=None, floor=None,
                   axial_refine=False):
    """Keep the graph whenever the isolated one-tube hypothesis fails."""
    contiguous = distance is not None
    width = cfg.width_max
    if not contiguous:
        labels, count = ndi.label(core, _CONNECTED)
        if count < 2:
            return
        # Ignore isolated specks when estimating the longitudinal axis.
        keep = np.zeros(count+1, bool)
        for key, box in enumerate(ndi.find_objects(labels), 1):
            extent = np.asarray([s.stop-s.start-1 for s in box])*spacing
            keep[key] = np.linalg.norm(extent) >= width
        if np.count_nonzero(keep) < 2:
            return
        core = keep[labels]
    point = np.argwhere(core)
    xyz = point * spacing
    delta = xyz - xyz.mean(axis=0)
    eigen, axes = np.linalg.eigh(delta.T @ delta)
    if eigen[-1] <= 4 * eigen[-2]:
        return
    t = delta @ axes[:, -1]
    if np.ptp(t) < max(cfg.min_length, 2 * width):
        return
    # A pair of side-by-side trunks cannot be two ends of a bend.
    if not contiguous:
        owner = labels[tuple(point.T)]
        lo, hi = np.full(count+1, np.inf), np.full(count+1, -np.inf)
        np.minimum.at(lo, owner, t)
        np.maximum.at(hi, owner, t)
        spans = sorted(zip(lo[keep], hi[keep]))
        if any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
            return
    axis = int(np.argmax(np.abs(axes[:, -1])))
    if _has_arms(core, point, axis, spacing, width):
        return
    first, last = _ends(point, t, signal, np.sqrt(cfg.width_min * width)/2)
    if not contiguous and labels[first] == labels[last]:
        return
    if distance is None:
        distance = ndi.distance_transform_edt(
            np.pad(valid, 1), sampling=spacing
        )[1:-1, 1:-1, 1:-1]
    costs = np.full(valid.shape, np.inf)
    costs[valid] = 1. / (distance[valid] * signal[valid].astype(float))
    path = shortest_path(costs, first, last, spacing)
    if path is None:
        return
    curve = path * spacing
    # Do not absorb side arms into a putative single tube.
    # The support of a measured voxel is its calibrated cell. Measure
    # from its nearest face/edge/corner rather than rounding Z to XY.
    _, nearest = cKDTree(curve).query(xyz)
    # When reconnecting separate arms we know both the boundary cell and
    # the path cell, but neither subvoxel location. Measure their minimum
    # separation. A resolved continuous shaft keeps the stricter test.
    slack = spacing if cfg.continuity and not contiguous else spacing/2
    offset = np.maximum(0., np.abs(xyz-curve[nearest]) - slack)
    outside = np.sum(offset*offset, axis=1) > (width/2)**2
    if np.any(outside):
        # A single protruding boundary sample cannot define a side
        # segment. Any connected extension with two voxels still vetoes.
        stray = point[outside]
        if len(stray) > 1 and axial_refine and spacing[0] > max(spacing[1:]):
            stray = stray[_axial_outliers(stray, path[nearest[outside]], signal,
                                           valid, spacing, width/2)]
        if _paired_outliers(stray):
            return
    if contiguous:
        return path
    del costs, distance
    test = ~core[tuple(path.T)]
    if unresolved_notch(signal[tuple(path.T)], curve, test, width,
                        floor=floor, core=core, spacing=spacing):
        return
    span = turn_span(cfg, spacing) if cfg.continuity else width
    if allowed_turns(path, curve, spacing, test, span, cfg.max_angle):
        return path


def allowed_turns(path, curve, spacing, test, width, max_angle):
    """Measure deflections on the same arc-length grid used for path length.

    A single Z step can look like a sharp turn under anisotropic sampling.
    Only use the smoothed positions for tangent estimation. The measured
    foreground coordinates of the geodesic itself are never displaced.
    """
    smooth, _, _ = _curve_metrics(path, spacing)
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
    grid = np.linspace(0., arc[-1], len(smooth))
    t = arc[test]

    def sample(d):
        return np.column_stack([np.interp(t + d, grid, coord) for coord in smooth.T])

    center = sample(0.)
    u, v = center - sample(-width), sample(width) - center
    scale = np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)
    projection = np.einsum("ij,ij->i", u, v)
    return np.all((scale > 0) & (projection >= np.cos(np.deg2rad(max_angle)) * scale))


def unresolved_notch(signal, curve, missing, width, *, floor=None, core=None,
                     spacing=None):
    """Veto narrow resolved intensity minima between two bright arms.

    Optical spread from two nearby tips can generate a connected neck in
    the enhanced response, with no independent weak plateau. A dip below
    half the weaker flank contrast needs a plateau exceeding a two-tip blur
    model and the noise floor unless it spans an expected width and blur
    at its center is already below the noise floor.
    Estimate both flanks locally to avoid rejecting a sustained, weaker arm.
    """
    radius = None
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
    start, stop = np.flatnonzero(np.diff(np.r_[False, missing, False])).reshape(-1, 2).T
    for a, b in zip(start, stop):
        if not a or b == len(curve):
            continue
        left = np.searchsorted(arc, arc[a-1]-width)
        right = np.searchsorted(arc, arc[b]+width, side='right')
        A, B = np.median(signal[left:a]), np.median(signal[b:right])
        half = min(A, B)/2
        m = a + np.argmin(signal[a:b])
        if signal[m] >= half:
            continue
        i = j = m
        while i and signal[i-1] < half:
            i -= 1
        while j+1 < len(signal) and signal[j+1] < half:
            j += 1
        span = np.linalg.norm(curve[j]-curve[i])
        if (floor is None or floor <= 0 or core is None or spacing is None
                or not i or j+1 == len(curve)):
            # Without a noise estimate retain the original span guard.
            if span >= width:
                continue
            return True
        if radius is None:
            # Measure the bright arms, not the faint support halo. Compute
            # this only for an otherwise admissible unresolved transition.
            radius = ndi.distance_transform_edt(
                np.pad(core, 1), sampling=spacing
            ).max()
        if radius <= 0:
            return True
        if span >= width:
            # A broad optical footprint can cover more than one width.
            sigma = 2*radius / np.sqrt(8*np.log(2.))
            if (A+B)*ndtr(-span/(2*sigma)) <= floor:
                continue
        if not _above_tails(signal, curve, i, j, A, B, half, radius, floor):
            return True
    return False


def _above_tails(signal, curve, i, j, A, B, half, radius, floor):
    """Screen a short dim neck against two optically broadened bright ends.

    A Gaussian line spread integrated over a half-line gives a normal CDF.
    Estimate the tip positions by interpolation at half of the weaker flank.
    Use the widest observed tube diameter as a conservative blur proxy, not
    a measured PSF. Require every sample in the central half of the neck
    to exceed the sum of both tails by the original contrast floor.
    No intensity is replaced.
    """

    def edge(a, b):
        t = (half - signal[a]) / (signal[b] - signal[a])
        return curve[a] + t*(curve[b] - curve[a])

    left, right = edge(i, i-1), edge(j, j+1)
    chord = right - left
    length = np.linalg.norm(chord)
    if length == 0:
        return False
    t = (curve[i:j+1] - left) @ (chord / length)
    middle = np.abs(t - length/2) <= length/4
    if not middle.any():
        return False
    sigma = 2*radius / np.sqrt(8*np.log(2.))
    x = t[middle]
    tails = A*ndtr(-x/sigma) + B*ndtr((x-length)/sigma)
    return np.all(signal[i:j+1][middle] - tails > floor)


def acceptable(path, contrast, floor, spacing, cfg):
    """Apply final measurement criteria before a proposal can consume its arms."""
    if len(path) < 2 or np.median(contrast[tuple(path.T)]) < floor:
        return False
    # Physical end-to-end distance bounds the smoothed arc from below.
    chord = np.linalg.norm((path[0]-path[-1])*spacing)
    if chord >= cfg.min_length and chord > 0:
        return True
    length = _curve_metrics(path, spacing)[1]
    return length > 0 and length >= cfg.min_length


def separate_contact(mask, path, contrast, floor, spacing, cfg):
    """Recheck an apparent hairpin at a dim edge/corner contact.

    Keep normal 26-connectivity for tracing. Only reconsider a return
    trajectory if a single transition joins exactly two face-connected
    tubes and each independently supports a longitudinal path. The two
    paths still compete for *all* foreground voxels in the regular grower.
    """
    if len(path) < 4 or np.array_equal(path[0], path[-1]):
        return
    xyz = path * spacing
    # A step back from the far end is necessary, but not sufficient.
    delta = xyz - xyz[0]
    if np.linalg.norm(delta[-1]) >= np.linalg.norm(delta, axis=1).max():
        return
    faces, count = ndi.label(mask)
    if count != 2:
        return
    changes = np.flatnonzero(np.diff(faces[tuple(path.T)]))
    if len(changes) != 1:
        return
    cut = changes[0]+1
    arms = (xyz[:cut][::-1], xyz[cut:])
    vectors = np.array([arm[-1]-arm[0] for arm in arms])
    sizes = np.linalg.norm(vectors, axis=1)
    if sizes.min() < max(cfg.min_length, 2 * cfg.width_max):
        return
    if vectors[0] @ vectors[1] < np.cos(np.deg2rad(cfg.max_angle)) * sizes.prod():
        return
    # A real bright turn or a diagonal sample of a thin arch is not a gap.
    value = contrast[tuple(path.T)]
    for arm, levels in zip(arms, (value[:cut][::-1], value[cut:])):
        nearby = np.linalg.norm(arm[1:]-arm[0], axis=1) <= cfg.width_max
        if not nearby.any() or levels[0] >= np.median(levels[1:][nearby]):
            return
    traces = []
    for index in (1, 2):
        tube = faces == index
        distance = ndi.distance_transform_edt(np.pad(tube, 1), sampling=spacing)[
            1:-1, 1:-1, 1:-1]
        route = supported_path(contrast, tube, tube, spacing, cfg, distance=distance)
        if route is None or not acceptable(route, contrast, floor, spacing, cfg):
            return
        traces.append(route)
    return traces
