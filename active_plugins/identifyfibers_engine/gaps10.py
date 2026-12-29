"""Pair free 2D tips only across short gaps with independent image evidence.

The mask is never extended. Each tentative link belongs to the centerline
alone. The added length is reported separately from the observed length.
"""
from collections import Counter
from math import hypot, radians

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.draw import line
from .geometry import forward_aligned as _aligned


_NEIGHBORS = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)
                       if i or j])
_AXES = np.array([[-1, 0], [1, 0], [0, -1], [0, 1]])


def _candidates(paths, labels, settings):
    """Use one requested diameter of reach on each side, in image pixels."""
    components = [int(labels[tuple(p[0])]) if len(p) else 0 for p in paths]
    counts = Counter(components)
    n = settings.tangent_points
    arms, tips = [], []
    for i, (p, label) in enumerate(zip(paths, components)):
        # Do not join at unresolved contacts or close a loop.
        if (not label or counts[label] != 1 or len(p) < n or
                labels[tuple(p[-1])] != label or np.max(abs(p[0].astype(float)-p[-1])) <= 1):
            continue
        arms.extend((p[:n][::-1], p[-n:]))
        tips.extend((2*i, 2*i+1))
    if len(arms) < 4:
        return
    arms = np.asarray(arms, dtype=np.intp)
    pts = arms[:, -1]
    # Least-squares tangents point outwards at both ends of the path.
    direction = (np.arange(n) - (n-1)/2) @ arms
    angle = radians(settings.crossing_max_angle)
    tree = cKDTree(pts)
    # Streaming queries avoid allocating a full near-pair table in dense fields.
    for i, point in enumerate(pts):
        for j in tree.query_ball_point(point, 2 * settings.max_width):
            if i >= j or tips[i]//2 == tips[j]//2:
                continue
            a, b = pts[i], pts[j]
            u, v = direction[i], -direction[j]
            d = b - a
            if not (_aligned(u, v, angle) and _aligned(u, d, angle) and _aligned(v, d, angle)):
                continue
            # Canonical rasterization keeps diagonal ties independent of path order.
            if tuple(a) > tuple(b):
                ia, ib = j, i
            else:
                ia, ib = i, j
            ray = np.column_stack(line(*pts[ia], *pts[ib]))
            along = labels[tuple(ray.T)]
            absent = np.flatnonzero(along == 0)
            if not len(absent):
                continue
            first, last = absent[0], absent[-1]
            if (last-first+1 != len(absent) or
                    np.any(along[:first] != along[0]) or np.any(along[last+1:] != along[-1])):
                continue
            yield tips[ia], tips[ib], ray, ray[first:last+1], arms[ia], arms[ib]


def _evidence(candidate, labels, region, image, settings):
    """A positive ridge in the input, independent of filtering and tracing."""
    _, _, ray, gap, left, right = candidate
    delta = ray[-1] - ray[0]
    normal = np.array([-delta[1], delta[0]]) / hypot(*delta)
    shift = np.rint(normal * max(1., settings.max_width/2)).astype(int)
    samples = np.vstack((left, right, ray))
    flanks = np.stack((samples+shift, samples-shift))
    around = gap[:, None] + _NEIGHBORS
    for q in (flanks, around, samples):
        if (np.any(q < 0) or np.any(q >= region.shape) or
                not region[q[..., 0], q[..., 1]].all()):
            return False
    nearby = labels[around[..., 0], around[..., 1]]
    a, b = labels[tuple(ray[[0,-1]].T)]
    if np.any((nearby != 0) & (nearby != a) & (nearby != b)):
        return False

    def signal(q):
        values = image[q[..., 0], q[..., 1]].astype(float)
        return values if settings.polarity == 'bright' else -values

    outer, center = signal(flanks), signal(samples)
    if not np.isfinite(outer).all() or not np.isfinite(center).all():
        return False
    # Every position on the connector must be brighter than its local
    # sides. The typical brightness of the absent part must additionally
    # exceed the full observed envelope of both flanks on the approaches.
    n = len(left)
    profile = signal(gap)
    contrast = center - outer.max(axis=0)
    if not (np.median(contrast[:n]) > 0 and np.median(contrast[n:2*n]) > 0
            and (contrast[2*n:] > 0).all() and np.median(profile) > outer.max()):
        return False
    # The overlapping tails of two axially blurred tips can form a
    # strictly convex valley even when the transverse contrast is strong.
    # Without a change of curvature there is no separate ridge evidence.
    if (len(profile) >= 3 and profile[1] < profile[0] and profile[-2] < profile[-1]
            and (np.diff(profile, n=2) > 0).all()):
        return False
    # Diffuse caps can both contribute light at an otherwise empty site.
    # A saddle dominated by the axial rise is not evidence for continuation.
    # Test the native Laplacian at the central site(s) of the missing run.
    middle = gap[(len(gap)-1)//2:len(gap)//2+1]
    lap = signal(middle)[:, None] - signal(middle[:, None] + _AXES)
    if not lap.sum() >= 0.:
        return False
    # A rounded tip contributes roughly its transverse profile at the
    # same distance from the tip. Require support beyond the two measured
    # profiles superimposed at the middle of the dark interval.
    baseline = np.median(outer)
    predicted = np.full(len(middle), baseline)
    index = np.arange(n) - (n - 1) / 2
    for arm in (left, right):
        v = index @ arm
        axis = np.array((-v[1], v[0])) / hypot(*v)
        # The terminal pixel represents a square. Take the shortest
        # possible distance to the observed square, not to its center.
        distances = np.linalg.norm(np.maximum(abs(middle - arm[-1]) - .5, 0.), axis=1)
        # Truncate towards the peak to favor the competing cap model.
        # Sub-pixel offsets have no distinct native measurement.
        offset = (distances[:, None] * axis).astype(int)
        caps = np.stack((arm[-1] + offset, arm[-1] - offset))
        if (np.any(caps < 0) or np.any(caps >= region.shape) or
                not region[caps[..., 0], caps[..., 1]].all()):
            return False
        predicted += np.maximum(signal(caps).max(axis=0) - baseline, 0.)
    return bool((signal(middle) > predicted).all())


def _links(candidates, labels, region, image, settings):
    # Count geometric alternatives before looking at brightness. A brighter
    # alternative is not necessarily the continuation in a crowded bundle.
    unique = {}
    for candidate in candidates:
        for tip in candidate[:2]:
            unique[tip] = candidate if tip not in unique else None
    accepted = []
    pixels = {}
    conflicts = set()
    for tip, candidate in unique.items():
        if candidate is None or tip != candidate[0]:
            continue
        u, v, ray = candidate[:3]
        if unique[v] is not candidate:
            continue
        if not _evidence(candidate, labels, region, image, settings):
            continue
        k = len(accepted)
        accepted.append((u, v, ray))
        # Reject both proposed bridges at a contact, including crossed
        # diagonal edges that have no lattice sample in common.
        for y, x in ray[1:-1]:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    other = pixels.get((y+dy, x+dx))
                    if other is not None:
                        conflicts.update((other, k))
        for p in ray[1:-1]:
            pixels[tuple(p)] = k
    edges = {}
    for k, (u, v, ray) in enumerate(accepted):
        if k not in conflicts:
            length = float(np.linalg.norm(np.diff(ray, axis=0), axis=1).sum())
            edges[u] = v, ray[1:-1], length
            edges[v] = u, ray[-2:0:-1], length
    return edges


def _chains(paths, edges):
    """Walk open chains only. Leave cycles and unrelated paths unchanged."""
    groups = {}
    seen = set()
    for first in sorted(edges):
        if first // 2 in seen or (first ^ 1) in edges:
            continue
        members, parts, inferred = [], [], 0.
        tip = first
        while True:
            i = tip // 2
            seen.add(i)
            members.append(i)
            parts.append(paths[i] if tip%2 else paths[i][::-1])
            if tip not in edges:
                break
            incoming, segment, length = edges[tip]
            parts.append(segment)
            inferred += length
            tip = incoming ^ 1
        groups[first//2] = np.concatenate(parts), tuple(members), inferred
    return [groups[i] if i in groups else (p, (i,), 0.)
            for i, p in enumerate(paths) if i not in seen or i in groups]


def join(paths, binary, region, image, settings, components=None):
    """Return (path, contributing indices, inferred length in pixels) tuples."""
    if len(paths) < 2 or settings.max_width > 2 * hypot(*binary.shape):
        return [(p, (i,), 0.) for i, p in enumerate(paths)]
    if components is None:
        components = ndi.label(binary & region, np.ones((3, 3), bool))[0]
    candidates = _candidates(paths, components, settings)
    edges = _links(candidates, components, region, image, settings)
    return _chains(paths, edges)
