"""Resolve long shared terminal and internal traces before object assignment.

This post-tracing stage changes centerline ownership, not the foreground mask.
Short crossing overlaps are retained. Internal identity ties use an explicit
geometric convention rather than allowing duplicate longitudinal ownership.
"""
from heapq import heappop, heappush

import numpy as np
from .spatial import PathBoxes
from .scanlines import _line_filter
from scipy.spatial import cKDTree
from scipy import ndimage as ndi
from skimage.draw import line


def _arc(p):
    """Cumulative distance of a 2D pixel path, beginning with its first sample."""
    steps = np.subtract(p[1:], p[:-1], dtype=float)
    arc = np.empty(len(steps) + 1, dtype=float)
    arc[0] = 0.
    np.cumsum(np.sqrt(steps[:, 0]**2 + steps[:, 1]**2), out=arc[1:])
    return arc


def _tangent(p, span=5):
    k = np.arange(len(p))
    v = p[np.minimum(k+span, len(p)-1)] - p[np.maximum(k-span, 0)]
    return v/np.maximum(np.linalg.norm(v, axis=1)[:, None], 1e-12)


def _turn(p, index, span):
    if index < 3 or len(p)-1-index < 3:
        return None
    incoming = p[index]-p[max(0, index-span)]
    outgoing = p[min(len(p)-1, index+span)]-p[index]
    norm = np.linalg.norm(incoming)*np.linalg.norm(outgoing)
    if norm == 0:
        return None
    return float(np.degrees(np.arccos(np.clip(np.dot(incoming, outgoing)/norm, -1, 1))))


def _tail(path, other, distance, mask, proximity=None):
    """Candidate shared tail of path (caller also checks reversed path)."""
    separation, indices = cKDTree(other).query(path) if proximity is None else proximity
    near = separation <= 1.5
    if not near[-3:].any():
        return None
    # Even if every nearby sample were both supported and parallel, the
    # accepted run must cover 8 px. Use the same oriented arclength as the
    # later decision; a run ending in any of the last three sites cannot
    # start before the last distant point preceding those sites.
    distant = np.flatnonzero(~near[:-3])
    first = distant[-1]+1 if len(distant) else 0
    arc = _arc(path)
    if arc[-1] - arc[first] < 8.:
        return None
    # A lattice segment of length <= 1.5 has no interior pixel.
    near &= ((separation == 0) | (mask[tuple(path.T)] & mask[tuple(other[indices].T)]))
    parallel = np.abs(np.sum(_tangent(path)*_tangent(other)[indices], axis=1)) >= np.cos(np.deg2rad(25))
    matched = near & parallel
    end = len(path)-1
    while end >= 0 and not matched[end] and len(path)-1-end <= 2:
        end -= 1
    if end < 0 or len(path)-1-end > 2 or not matched[end]:
        return None
    start = end
    while start > 0 and matched[start-1]:
        start -= 1
    if arc[end]-arc[start] < 8.:
        return None
    radius = float(np.median(distance[path[start:end+1, 0], path[start:end+1, 1]]))
    if arc[end]-arc[start] < max(8., 4*radius):
        return None
    # Tangent windows straddle the junction; recover the earlier meeting point
    # before assessing the incoming continuation, rather than cutting downstream.
    cut = start
    while cut > 0 and near[cut-1]:
        cut -= 1
    if cut < 3:
        return None  # whole-path duplicates belong to the existing deduplicator
    other_index = int(indices[cut])
    if indices[end] < other_index:
        other = other[::-1]
        other_index = len(other)-1-other_index
    span = max(8, int(np.ceil(4*radius)))
    turn = _turn(path, cut, span)
    other_turn = _turn(other, other_index, span)
    if turn is None or other_turn is None or turn-other_turn < 5.:
        return None
    # Preserve at least two points and never remove the entire incoming branch.
    return cut, turn-other_turn, arc[-1]-arc[cut]


def _owners(paths, components):
    """Index complete FIRE paths by foreground component.

    FIRE walks and their connectors never leave their component. Tails
    and splits can only shorten them. A path that starts alone in a
    component therefore cannot participate in any later conflict. Other
    tracers, which may cross gaps, omit components and retain all pairs.
    """
    if components is None:
        return [0] * len(paths), [len(paths)]
    ids = [int(components[p[0, 0], p[0, 1]]) for p in paths]
    # Only allocate storage for represented components.
    sizes = {}
    for cid in ids:
        sizes[cid] = sizes.get(cid, 0) + 1
    return ids, sizes


def resolve_shared_tails(paths, distance, mask, minimum_length=0., *, components=None):
    """Keep the smoother continuation when two traces reuse a long terminal arc.

    Matching requires <=1.5 px separation, axial agreement <=25 degrees,
    foreground support and shared length >=max(8 px, twice local full width).
    A >=5 degree continuation advantage is required; ties are not forced.
    Each accepted edit strictly shortens a tail, so iteration terminates.
    The winning path must satisfy minimum_length (in pixel arclength units).
    Returns paths and the number of resolved tail conflicts.
    """
    paths = [np.asarray(p, dtype=int).copy() for p in paths]
    boxes = PathBoxes()
    owners, counts = _owners(paths, components)
    lengths = [0.] * len(paths)
    versions = [0] * len(paths)
    trees = [None] * len(paths)
    queue = []

    def consider(i, j):
        if len(paths[i]) < 12 or len(paths[j]) < 12 or lengths[j] < minimum_length:
            return
        # A shared tail has to reach one of the first or last three
        # samples within 1.5 px. Rule out impossible endpoint pairs before
        # querying every vertex. Keep cached trees only for live paths.
        top, left, bottom, right = boxes.bounds[j]
        if not any(top-1 <= paths[i][k, 0] <= bottom+1 and left-1 <= paths[i][k, 1] <= right+1
                   for k in (0, -1, 1, -2, 2, -3)):
            return
        if trees[j] is None:
            trees[j] = cKDTree(paths[j])
        separation, indices = trees[j].query(paths[i])
        for reverse in (False, True):
            oriented = paths[i][::-1] if reverse else paths[i]
            ordered = (separation[::-1], indices[::-1]) if reverse else (separation, indices)
            candidate = _tail(oriented, paths[j], distance, mask, ordered)
            if candidate is not None:
                cut, advantage, removed_length = candidate
                key = tuple(oriented[0]) + tuple(oriented[-1])
                heappush(queue, (-advantage, -removed_length, key, i, reverse, cut,
                                 j, versions[i], versions[j]))

    for i, path in enumerate(paths):
        if len(path) < 12 or counts[owners[i]] < 2:
            continue
        lengths[i] = _arc(path)[-1]
        boxes.insert(i, path)
        for j in boxes.neighbors(i, 2):
            if owners[i] == owners[j]:
                consider(i, j)
                consider(j, i)

    resolved = 0
    while queue:
        _, _, _, i, reverse, cut, j, vi, vj = heappop(queue)
        if vi != versions[i] or vj != versions[j]:
            continue
        oriented = paths[i][::-1] if reverse else paths[i]
        shortened = oriented[:cut+1]
        paths[i] = shortened[::-1] if reverse else shortened
        lengths[i] = _arc(paths[i])[-1]
        trees[i] = None
        versions[i] += 1
        boxes.remove(i)
        boxes.insert(i, paths[i])
        for j in boxes.neighbors(i, 2):
            if owners[i] == owners[j]:
                consider(i, j)
                consider(j, i)
        resolved += 1
    return paths, resolved


def _canonical(path):
    """Make geometric tie breaks independent of tracing order and direction."""
    p = np.asarray(path, dtype=int)
    # Compare endpoints first. Only closed paths can tie on both.
    if len(p):
        a, b = (p[0, 0], p[0, 1]), (p[-1, 0], p[-1, 1])
        if a != b:
            return p if a < b else p[::-1].copy()
    return p if tuple(p.ravel()) <= tuple(p[::-1].ravel()) else p[::-1].copy()


def _prepare_signal(image, mask, region=None, *, dark=False):
    """Light denoising for transverse valley checks, never for measurements."""
    if image is None:
        return None
    image = np.asarray(image, float)
    # Both the duplicate filter and acute tip search expect bright peaks.
    # Reverse only this evidence, leaving raw photometry untouched.
    if dark:
        image = -image
    if image.shape != mask.shape:
        raise ValueError("Identity image and mask must have the same shape")
    valid = np.isfinite(image)
    if region is not None:
        valid &= region
    if not np.any(valid & mask):
        return None
    low, high = np.percentile(image[valid & mask], (1, 99.5))
    if high <= low:
        return None  # no photometric evidence for a wider matching tolerance
    # Normalize without upper clipping: a bright peak must not erase a valley.
    signal = np.maximum(np.where(valid, image, low)-low, 0)/(high-low)
    return _line_filter(ndi.gaussian_filter, signal, .6, mode="nearest")


def has_valley(signal, rows, cols):
    """Protect resolved parallel ridges at both stages of duplicate removal."""
    if signal is None or len(rows) < 3:
        return False
    profile = signal[rows, cols]
    peak = min(profile[0], profile[-1])
    valley = float(np.min(profile[1:-1]))
    return peak > 1e-6 and peak - valley > .20 * peak


def _corridor_matches(p, q, distance, mask, signal=None, expand=True, proximity=None):
    """Return nearby supported samples and their nearest points on the other path.

    Wide matching is enabled only with a usable original-intensity image.
    Cross-profile valleys veto matching even if thresholding/closing connected
    two bright fibers. This is an image-resolution convention, not a proof of
    biological identity.
    """
    separation, indices = cKDTree(q).query(p) if proximity is None else proximity
    tolerance = 1.5
    if signal is not None and expand:
        radius_p = distance[p[:, 0], p[:, 1]]
        radius_q = distance[q[indices, 0], q[indices, 1]]
        tolerance = np.maximum(1.5, np.minimum(4., .75*np.minimum(radius_p, radius_q)))
    near = separation <= tolerance
    near &= ((separation == 0) | (mask[tuple(p.T)] & mask[tuple(q[indices].T)]))
    for k in np.flatnonzero(near & (separation > 1.5)):
        rr, cc = line(*p[k], *q[indices[k]])
        if not np.all(mask[rr, cc]) or has_valley(signal, rr, cc):
            near[k] = False
    return near, indices, separation


def _candidate_runs(p, q, distance, mask, signal=None, expand=False, proximity=None, arcs=None):
    """Long, supported, parallel corridors, including internal overlaps.

    This is a centerline identity test, not an object-distance or dilation rule.
    Nearby fibers separated by background are never treated as one corridor.
    """
    near, indices, separation = _corridor_matches(p, q, distance, mask, signal, expand, proximity)
    if np.count_nonzero(near) < 5:
        return
    # Reject short runs before constructing tangent fields, querying
    # reciprocal support or evaluating the width of a candidate.
    edges = np.flatnonzero(near[1:] != near[:-1])+1
    if near[0]:
        edges = np.concatenate(([0], edges))
    if near[-1]:
        edges = np.concatenate((edges, [len(near)]))
    ap, aq = (_arc(p), _arc(q)) if arcs is None else arcs
    parallel = None
    for start, stop in zip(edges[::2], edges[1::2]):
        end = stop-1
        if end-start < 4 or ap[end]-ap[start] < 8.:
            continue
        j0, j1 = sorted((int(indices[start]), int(indices[end])))
        shared = min(ap[end]-ap[start], aq[j1]-aq[j0])
        if shared < 8.:
            continue
        if parallel is None:
            tangents = _tangent(p)
            parallel = np.abs(np.sum(tangents*_tangent(q)[indices], axis=1)) >= np.cos(np.deg2rad(25))
        if np.mean(parallel[start:stop]) < .8:
            continue
        # Require reciprocal support across the entire other interval: nearest
        # indices can jump over a real loop/detour and must not erase that arm.
        reverse_near, _, _ = _corridor_matches(q[j0:j1+1], p[start:stop], distance, mask, signal, expand)
        if not np.all(reverse_near):
            continue
        radius = float(np.median(distance[p[start:stop, 0], p[start:stop, 1]]))
        # Between nearby junctions a genuine duplicate can span only one
        # local width. Requiring two widths left these short trunks with two
        # owners. Keep the absolute 8 px floor and all direction/support tests
        # so an ordinary point crossing is not classified as a shared trunk.
        if shared < max(8., 2*radius):
            continue
        wide = np.any(separation[start:stop] > 1.5)
        if wide:
            # Longer evidence is required when the paths are not coincident:
            # at least three local full widths, and 12 pixels of common arc.
            if shared < max(12., 6*radius):
                continue
        if signal is not None:
            tangent = tangents[start:stop]
            delta = q[indices[start:stop]]-p[start:stop]
            signed = tangent[:, 0]*delta[:, 1]-tangent[:, 1]*delta[:, 0]
            # Passing from one side to the other is a crossing, not a retrace.
            signed = signed[parallel[start:stop]]
            edge = max(3, len(signed)//4)
            first, last = np.median(signed[:edge]), np.median(signed[-edge:])
            # A sustained side change distinguishes a shallow crossing from
            # one-pixel raster jitter along an otherwise coincident run.
            if first*last < 0 and min(abs(first), abs(last)) > .75:
                continue
        # A folded path visiting the other fiber twice is not a shared arc.
        traveled = np.sum(np.abs(np.diff(aq[indices[start:stop]])))
        if traveled > 1.25*max(aq[j1]-aq[j0], 1.):
            continue
        yield start, end, j0, j1, shared, radius


def _shared_runs(p, q, distance, mask, signal=None, tree=None, arcs=None):
    # Preserve established coincident-run repairs. Expanding the search alone
    # can otherwise join a valid narrow run to a nearby diverging arm, causing
    # the stricter wide-run tests to reject the entire original candidate.
    seen = set()
    proximity = (cKDTree(q) if tree is None else tree).query(p)
    sep = proximity[0]
    tight = np.count_nonzero(sep <= 1.5)
    # On the pixel grid, no distance lies strictly between sqrt(2) and
    # two. Compute the wider test only for genuinely new samples.
    wide = signal is not None and np.count_nonzero(sep <= 4.) >= max(5, tight+1)
    for expand in (False, True) if wide else (False,):
        if not expand and tight < 5:
            continue
        for run in _candidate_runs(p, q, distance, mask, signal, expand, proximity, arcs):
            key = run[:4]
            if key not in seen:
                seen.add(key)
                yield run


def resolve_shared_segments(paths, distance, mask, minimum_length=0., image=None, *, signal=None, components=None):
    """Give each long shared corridor one centerline owner before propagation.

    Retain the path with the smoother continuation through the corridor. If
    turns differ by less than 5 degrees, retain the longer path, then use a
    geometric tie break. This tie break is computational, not biological proof.
    Split the competing path at the shared interval; keep its exclusive arms
    as separate candidate paths, subject to the normal minimum-length filter.
    Junction endpoints may coincide; accepted shared runs get one owner.
    With an original image, nearby noncoincident paths can also match within
    0.75 times the smaller local radius (capped at 4 px). Such runs require
    >=max(12 px, three local widths), no resolved intensity valley and no
    side-switch crossing. Without image evidence, the original 1.5 px limit
    remains. Neither the mask nor the measured input intensity is modified.
    For sampled polylines, both arcs must reach 8 px and one must provide
    at least five consecutive matched samples. No samples are interpolated.
    """
    if signal is None:
        signal = _prepare_signal(image, mask)
    margin = 4. if signal is not None else 2.
    paths = sorted((_canonical(p).copy() for p in paths if len(p) >= 2),
                   key=lambda p: tuple(p.ravel()))
    # Monotone IDs retain list order when a losing path is replaced by its
    # exclusive arms. Unchanged pairs keep their original priority in the heap.
    initial = paths
    owners, counts = _owners(initial, components)
    paths = {}
    lengths = {}
    arcs = {}
    boxes = PathBoxes()
    queue = []

    def consider(i, j, tree):
        p, q = paths[i], paths[j]
        for a, b, c, d, shared, radius in _shared_runs(p, q, distance, mask, signal, tree, (arcs[i], arcs[j])):
            span = max(8, int(np.ceil(4*radius)))
            turns = []
            for path, lo, hi in ((p, a, b), (q, c, d)):
                values = [_turn(path, k, span) for k in (lo, hi)]
                values = [v for v in values if v is not None]
                turns.append(float(np.mean(values)) if values else 0.)
            if lengths[i] < minimum_length:
                winner = j
            elif lengths[j] < minimum_length:
                winner = i
            elif abs(turns[0]-turns[1]) >= 5.:
                winner = i if turns[0] < turns[1] else j
            else:
                winner = min((i, j), key=lambda k: (-lengths[k], tuple(paths[k].ravel())))
            loser, lo, hi = (j, c, d) if winner == i else (i, a, b)
            key = tuple(paths[winner].ravel()), tuple(paths[loser].ravel())
            heappush(queue, (-shared, key, loser, lo, hi, winner))

    def insert(index, path):
        paths[index] = path
        if counts[owners[index]] < 2:
            return
        # A five-point polyline with a two-pixel stride already spans 8 px.
        # Use measured length even for short, non-lattice input paths.
        arc = _arc(path)
        lengths[index] = arc[-1]
        # Even with complete reciprocal support the shared arc cannot
        # exceed the length of the shorter path.
        if lengths[index] < 8.:
            return
        arcs[index] = arc
        boxes.insert(index, path)
        tree = None
        for other in boxes.neighbors(index, margin):
            if owners[index] != owners[other] or max(lengths[index], lengths[other]) < minimum_length:
                continue
            # _candidate_runs tests five consecutive samples on its first
            # path and reciprocal support on the second. If only one path
            # has enough samples, its sort position must not veto the test.
            if len(paths[other]) < 5:
                if len(path) >= 5:
                    consider(index, other, None)
                continue
            if tree is None:
                tree = cKDTree(path)
            consider(other, index, tree)

    for i, path in enumerate(initial):
        insert(i, path)
    next_index = len(initial)
    resolved = 0
    while queue:
        _, _, loser, lo, hi, winner = heappop(queue)
        if loser not in paths or winner not in paths:
            continue
        p = paths.pop(loser)
        boxes.remove(loser)
        del lengths[loser], arcs[loser]
        for arm in (p[:lo+1], p[hi:]):
            if len(arm) >= 2:
                owners.append(owners[loser])
                insert(next_index, _canonical(arm).copy())
                next_index += 1
        resolved += 1
    return list(paths.values()), resolved
