"""Independent Sato/FIRE-inspired 2D network extraction.

Nucleation and extension principles follow Stein's FIRE (see LICENSE_FIRE.txt).
This is an independent implementation, not a numerically equivalent FIRE port.
Only NumPy, SciPy and scikit-image are required. No skeleton is used to seed or
extend the network. Widths are measured later on the segmentation mask.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.draw import line
from functools import lru_cache
from math import ceil
from .spatial import PathBoxes
from .path_identity import has_valley, _tail, _arc


def _segment(a, b, mask):
    rr, cc = line(*map(int, a), *map(int, b))
    if mask[rr, cc].all():
        return np.column_stack((rr, cc))
    return None


@lru_cache(maxsize=64)
def _ring_offsets(radius):
    r = int(radius)
    return np.array([(-r, dx) for dx in range(-r, r)] +
                    [(dy, r) for dy in range(-r, r)] +
                    [(r, dx) for dx in range(r, -r, -1)] +
                    [(dy, -r) for dy in range(r, -r, -1)], dtype=int)


def _ring_peaks(scores):
    """Prominent maxima on a short circular perimeter (at most 128 samples).

    Open at a global minimum. Both sides of each peak now reach their
    prominence base before the boundary, so no tiling of the ring is needed.
    Keep the clockwise midpoint of even plateaus, including across the seam.
    """
    values = scores.round(9).tolist()
    start = values.index(min(values))
    ring = values[start:] + values[:start + 1]
    scores = scores.tolist()
    peak = max(scores)
    level = .5 * peak if peak > 4 else .1
    prominence = max(.02, .1 * peak)
    indices = []
    n = len(values)
    i = 1
    while i < n:
        height = ring[i]
        left = i
        i += 1
        if height <= ring[left - 1]:
            continue
        while i < n and ring[i] == height:
            i += 1
        index = (start + (left + i) // 2) % n
        if height <= ring[i] or scores[index] < level:
            continue
        # Each side must descend sufficiently before encountering a higher peak.
        if height - ring[0] < prominence:
            continue
        for j, step in ((left - 1, -1), (i, 1)):
            # Both boundary minima satisfy the drop, so j stays on the ring.
            while ring[j] <= height and height - ring[j] < prominence:
                j += step
            if ring[j] > height:
                break
        else:
            indices.append(index)
    return sorted(indices, key=lambda k: (-scores[k], k))


@lru_cache(maxsize=1024)
def _ray_offsets(dy, dx):
    """Re-use the integer line between a center and an offset on its ring."""
    ys, xs = line(0, 0, dy, dx)
    return tuple(zip(ys.tolist(), xs.tolist()))


@lru_cache(maxsize=256)
def _ring_indices(radius, width):
    """Linear index increments for a complete ring on a contiguous image."""
    offsets = _ring_offsets(radius)
    return offsets[:, 0] * width + offsets[:, 1]


@lru_cache(maxsize=64)
def _ring_steps(radius):
    """Index a short ring with Python ints during scalar foreground checks."""
    return tuple(map(tuple, _ring_offsets(radius).tolist()))


def _ring_candidates(point, radius, distance, mask, all_foreground=False):
    """True local maxima on a closed square perimeter, including flat peak tops."""
    offsets = _ring_steps(radius)
    y, x = map(int, point)
    height, width = mask.shape
    if (distance.flags.c_contiguous and radius <= y < height - radius
            and radius <= x < width - radius):
        index = (y * width + x) + _ring_indices(radius, width)
        scores = distance.ravel()[index].astype(float, copy=False)
    else:
        coords = _ring_offsets(radius) + point
        valid = ((coords >= 0) & (coords < mask.shape)).all(axis=1)
        scores = np.zeros(len(coords))
        scores[valid] = distance[coords[valid, 0], coords[valid, 1]]
    if all_foreground:
        indices = np.nonzero(scores > .1)[0]
    else:
        indices = _ring_peaks(scores)
    # Only positive scores can reach here, hence both coordinates are valid.
    result = []
    for i in indices:
        dy, dx = offsets[i]
        yy, xx = y + dy, x + dx
        if not mask[yy, xx]:
            continue
        if radius == 1 or all(mask[y + iy, x + ix] for iy, ix in _ray_offsets(dy, dx)):
            result.append((yy, xx))
    return result


def nucleate(mask, distance, spacing=4, origin=(0, 0), *, return_labels=False):
    """Distance maxima with deterministic suppression and per-component fallback."""
    if not mask.any():
        empty = np.empty((0, 2), int)
        return (empty, None) if return_labels else empty
    # Coordinate-only perturbation breaks flat ridges reproducibly, no global RNG.
    # Parent crops must use global pixel indices to preserve ties on ridges.
    y, x = np.ogrid[origin[0]:origin[0] + mask.shape[0],
                    origin[1]:origin[1] + mask.shape[1]]
    perturbed=distance + 1e-7*((y*73856093 ^ x*19349663) % 997)/997
    maxima=mask & (perturbed == ndi.maximum_filter(perturbed, size=2*spacing+1, mode='constant'))
    seeds=list(map(tuple,np.argwhere(maxima)))
    labels,count=ndi.label(mask, structure=np.ones((3,3)))
    present = set(labels[maxima])
    missing = [index for index in range(1, count+1) if index not in present]
    if missing:
        slices = ndi.find_objects(labels)
        for index in missing:
            box = slices[index-1]
            region = np.argwhere(labels[box] == index)
            point = region[np.argmax(distance[box][tuple(region.T)])]
            seeds.append((point[0]+box[0].start, point[1]+box[1].start))
    seeds = np.array(sorted(seeds, key=lambda p: (-distance[p], p)), int)
    return (seeds, labels) if return_labels else seeds


def _tangents(path, window=5):
    indices = np.arange(len(path))
    delta = path[np.minimum(indices + window, len(path) - 1)] - path[np.maximum(indices - window, 0)]
    norm = np.linalg.norm(delta, axis=1)
    return delta / np.maximum(norm[:, None], 1e-12)


def _deduplicate(paths, distance_map=None, mask=None, margin=None, signal=None):
    """Suppress re-traces within the local fiber width, checking orientation.

    A fixed pixel tolerance missed opposite sides of the same broad fiber.
    Width-based matching still requires a foreground-supported connector, so
    separated parallel fibers are not collapsed across a background gap.
    """
    retained = []
    trees = []
    directions = []
    max_radii = []
    if len(paths) < 2:
        return list(paths)
    boxes = PathBoxes()
    if margin is None:
        margin = 1.5 if distance_map is None else 2 * float(distance_map.max())
    for path in sorted(paths, key=lambda p: -len(p)):
        tangent = None
        number = len(retained)
        boxes.insert(number, path)
        duplicate = False
        if distance_map is not None:
            radii = distance_map[tuple(path.T)]
            max_radius = float(radii.max())
        # At the 80% match threshold below, at most floor(n/5) samples
        # can miss. The central ranks on each axis must therefore fit
        # inside the other path's box expanded by the largest tolerance.
        if number:
            k = len(path) // 5
            ranks = np.partition(path, (k, len(path)-1-k), axis=0)
            y0, x0 = map(int, ranks[k])
            y1, x1 = map(int, ranks[-1-k])
        for other in boxes.neighbors(number, margin):
            pad = 2 if distance_map is None else max(2, ceil(.8*(max_radius + max_radii[other])))
            top, left, bottom, right = boxes.bounds[other]
            if y0 < top - pad or y1 > bottom + pad or x0 < left - pad or x1 > right + pad:
                continue
            if trees[other] is None:
                trees[other] = cKDTree(retained[other])
            tree = trees[other]
            distance, index = tree.query(path)
            tolerance = 1.5
            if distance_map is not None:
                nearest = retained[other][index]
                tolerance = np.maximum(1.5, .8 * (radii +
                                                   distance_map[nearest[:, 0], nearest[:, 1]]))
            # An angular or contrast veto cannot rescue a geometrically
            # impossible match. Avoid indexing the larger tangent arrays.
            matching = distance <= tolerance
            if np.count_nonzero(matching) / len(path) < .8:
                continue
            if tangent is None:
                tangent = _tangents(path)
            if directions[other] is None:
                directions[other] = _tangents(retained[other])
            matching &= np.abs(np.sum(tangent * directions[other][index], axis=1)) >= np.cos(np.deg2rad(35))
            # Connector and intensity checks can only remove matches.
            if np.count_nonzero(matching) / len(path) < .8:
                continue
            valleys = 0
            if mask is not None:
                if distance_map is None:
                    nearest = retained[other][index]
                # A long common trunk can dominate the overlap fraction at a
                # fork. Leave an arm separated by background for downstream
                # shared-tail resolution, which trims only the shared part.
                # Only defer when the existing geometric continuity test
                # confirms the other trace can take over the common tail.
                if distance_map is not None and any(
                    distance[j] > 1 and _segment(path[j], nearest[j], mask) is None
                    and _tail(arm, retained[other], distance_map, mask) is not None
                    for j, arm in ((0, path), (-1, path[::-1]))
                ):
                    continue
                for j in np.flatnonzero(matching & (distance > 1)):
                    rr, cc = line(*path[j], *nearest[j])
                    if not np.all(mask[rr, cc]):
                        matching[j] = False
                    elif has_valley(signal, rr, cc):
                        valleys += 1
            # A local dip at a crossing is insufficient evidence of a
            # second fiber. Require separation along the matched trajectory.
            matches = np.count_nonzero(matching)
            if valleys >= max(8, .8 * matches):
                continue
            if matches / len(path) >= .8:
                duplicate = True
                break
        if duplicate:
            boxes.remove(number)
            continue
        retained.append(path)
        trees.append(None)
        directions.append(tangent)
        if distance_map is not None:
            max_radii.append(max_radius)
    return retained


def _join(paths, mask, max_angle, tangent_points, distance_map=None):
    """Join compatible terminal portions, trimming their overlapping tails.

    Nucleation from opposite sides can overshoot the same crossing. Comparing
    only the final pixels left these trajectories split even when they already
    overlapped. Each end may be paired once; branch interiors stay untouched.
    """
    if len(paths) < 2:
        return paths
    points, tokens = [], []
    for i, path in enumerate(paths):
        arc = _arc(path)
        for end in (0, 1):
            radius = 2.0 if distance_map is None else float(distance_map[tuple(path[0 if end == 0 else -1])])
            reach = max(3., min(12., 2 * radius + tangent_points))
            terminal = arc if end == 0 else arc[-1] - arc
            indices = np.nonzero((terminal <= reach) & (terminal < .4 * arc[-1]))[0]
            points.extend(path[indices])
            tokens.extend((i, end, int(index), float(terminal[index])) for index in indices)
    if len(points) < 2:
        return paths
    # Only endpoints that actually approach another path need a tangent.
    tangents = {}

    def tangent(k):
        if k not in tangents:
            i, end, index, _ = tokens[k]
            path = paths[i]
            span = tangent_points
            if distance_map is not None:
                span = max(span, ceil(3 * distance_map[path[index, 0], path[index, 1]]))
            other = min(len(path)-1, index + span) if end == 0 else max(0, index-span)
            dy, dx = path[other] - path[index]
            tangents[k] = _unit(dy, dx) if dy or dx else None
        return tangents[k]

    options = []
    # The priority list below has a total ordering including both indices.
    # An intermediate ordering of the same set of pairs is redundant.
    for a, b in cKDTree(points).query_pairs(1.5):
        i, e, ia, ta = tokens[a]
        j, f, ib, tb = tokens[b]
        if i == j:
            continue
        u, v = tangent(a), tangent(b)
        if u is None or v is None:
            continue
        angle = float(np.degrees(np.arccos(max(-1., min(1., -u.dot(v))))))
        if angle > max_angle:
            continue
        options.append((angle + ta + tb, angle, ta + tb, i, e, j, f, ia, ib))
    links, cuts, bridges = {}, {}, {}
    for _, _, _, i, e, j, f, ia, ib in sorted(options):
        a, b = (i, e), (j, f)
        if a in links or b in links:
            continue
        # Two joins must leave a nonempty ordered body between the cuts.
        if (e == 0 and ia >= cuts.get((i, 1), len(paths[i])-1) or
            e == 1 and ia <= cuts.get((i, 0), 0) or
            f == 0 and ib >= cuts.get((j, 1), len(paths[j])-1) or
            f == 1 and ib <= cuts.get((j, 0), 0)):
            continue
        bridge = _segment(paths[i][ia], paths[j][ib], mask)
        if bridge is None:
            continue
        # Aligned long-range tangents do not prevent an immediate reversal
        # at the join. Reject A-B-A locally and try the next pair of cuts,
        # so overlapping tips cannot count the same edge three times.
        before = paths[i][ia + (1 if e == 0 else -1)]
        after = paths[j][ib + (1 if f == 0 else -1)]
        if len(bridge) == 1:
            if np.array_equal(before, after):
                continue
        elif np.array_equal(before, bridge[1]) or np.array_equal(after, bridge[-2]):
            continue
        links[a], links[b] = b, a
        cuts[a], cuts[b] = ia, ib
        bridges[a], bridges[b] = bridge, bridge[::-1]
    visited, result = set(), []
    order = sorted(range(len(paths)), key=lambda i: ((i, 0) in links and (i, 1) in links, i))
    for first in order:
        if first in visited:
            continue
        entry = 0 if (first, 0) not in links else 1
        current, chunks = first, []
        while current not in visited:
            visited.add(current)
            path = paths[current][cuts.get((current, 0), 0):cuts.get((current, 1), len(paths[current])-1)+1]
            chunks.append(path if entry == 0 else path[::-1])
            out = (current, 1-entry)
            if out not in links:
                break
            dest = links[out]
            if dest[0] in visited:
                break
            chunks.append(bridges[out])
            current, entry = dest
        merged = np.vstack(chunks)
        keep = np.empty(len(merged), dtype=bool)
        keep[0] = True
        keep[1:] = (merged[1:, 0] != merged[:-1, 0]) | (merged[1:, 1] != merged[:-1, 1])
        result.append(merged[keep])
    return result


@lru_cache(maxsize=4096)
def _unit(dy, dx):
    """Unit vector for a repeated integer displacement. Treat as read-only."""
    vector = np.array([dy, dx], dtype=float)
    return vector / np.linalg.norm(vector)


def _radius(width):
    return min(16, max(2, ceil(2 * width)))


def _next_step(current, direction, distance, mask, limits, peaks_at, seen=None, bend=False):
    """Choose the best supported step. When revisiting, try the next choice."""
    tail = ()
    local_radius = float(distance[current])
    taper_limit = .65 * local_radius
    if local_radius >= 2:
        reach = ceil(1.6 * local_radius) + 1
        y, x = map(int, current)
        # Round absolute coordinates to retain even-pixel tie breaking.
        dy = round(y + reach * float(direction[0])) - y
        dx = round(x + reach * float(direction[1])) - x
        # Avoid retaining uncommon long rays in the small lattice cache.
        ray = _ray_offsets(dy, dx) if reach <= 32 else tuple(zip(*line(0, 0, dy, dx)))
        height, width = mask.shape
        for stop, (iy, ix) in enumerate(ray):
            yy, xx = y + iy, x + ix
            if 0 <= yy < height and 0 <= xx < width and mask[yy, xx]:
                continue
            if stop > 1:
                prefix = tuple((y + r, x + c) for r, c in ray[1:stop])
                if distance[prefix[-1]] < taper_limit and (seen is None or seen.isdisjoint(prefix)):
                    widths = [distance[current]] + [distance[p] for p in prefix]
                    if (np.diff(widths) <= .15).all():
                        tail = prefix
                        if not bend:
                            return None, None, tail
            break

    for radius in range(_radius(local_radius), 0, -1):
        peaks = peaks_at(current, radius, radius == 1 and local_radius < 1.5)
        candidates = []
        for nxt in peaks:
            unit = _unit(nxt[0] - current[0], nxt[1] - current[1])
            cosine = float(direction.dot(unit))
            if cosine < limits[radius]:
                continue
            point = (nxt[0], nxt[1])
            if tail and distance[point] < taper_limit:
                continue
            candidates.append((-cosine, -distance[point], point, unit))
        # All candidates have passed the mask check in _ring_candidates.
        for _, _, point, unit in sorted(candidates, key=lambda q: q[:3]):
            y, x = current
            offsets = _ray_offsets(point[0] - y, point[1] - x)
            pixels = tuple((y + dy, x + dx) for dy, dx in offsets[1:])
            if seen is None or seen.isdisjoint(pixels):
                heading = direction + unit
                heading /= np.sqrt(heading.dot(heading))
                return point, heading, pixels
    return None, None, tail


def _extend(seed, first, advance):
    """Extend a seed arm without ever revisiting a pixel or crossing background."""
    y, x = map(int, seed)
    current = tuple(map(int, first))
    delta = current[0] - y, current[1] - x
    direction = _unit(*delta)
    pixels = [(y + dy, x + dx) for dy, dx in _ray_offsets(*delta)]
    seen = set(pixels)
    while current is not None:
        current, direction, step = advance(current, direction, seen)
        pixels.extend(step)
        seen.update(step)
    return np.asarray(pixels, dtype=int)


def trace_network(mask, max_angle=35, tangent_points=5, seed_spacing=4, raw_distance=None, signal=None, origin=(0, 0)):
    """Euclidean distance seeds -> adaptive ridge tracing -> terminal stitching.

    Width-aware duplicate removal precedes and follows terminal stitching.
    A trace can pass through a junction;
    centerline pixels at true crossings may belong to more than one fiber.
    All raster connectors are required to remain inside the foreground mask.
    """
    mask = np.asarray(mask, bool)
    if mask.ndim != 2:
        raise ValueError('Expected a 2D mask')
    d = raw_distance if raw_distance is not None else ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
    distance = ndi.gaussian_filter(d, .5, mode='constant')
    seeds, labels = nucleate(mask, distance, seed_spacing, origin, return_labels=True)
    margin = 2 * float(distance.max())

    @lru_cache(maxsize=8192)
    def peaks_at(point, radius, all_foreground=False):
        return _ring_candidates(point, radius, distance, mask, all_foreground)

    limits = {}
    for radius in range(1, 17):
        limit = max(max_angle, 70 if radius == 1 else np.degrees(np.arctan2(1.0, radius)))
        limits[radius] = np.cos(np.deg2rad(min(limit, 85)))

    @lru_cache(maxsize=8192)
    def best_step(current, dy, dx):
        return _next_step(current, np.array([dy, dx]), distance, mask, limits, peaks_at)

    def advance(current, direction, seen):
        # Repeated seeds on one ridge often follow the same transitions.
        # Cache only the history-independent optimum with the exact heading.
        # A loop or branch may require a different decision for this arm.
        best = best_step(current, *direction)
        if seen.isdisjoint(best[2]):
            return best
        return _next_step(current, direction, distance, mask, limits, peaks_at, seen)

    paths = []
    tips = []
    junctions = []
    for seed in seeds:
        radius = _radius(distance[tuple(seed)])
        if distance[tuple(seed)] < 1.5:
            # A one-pixel digital staircase has distance maxima orthogonal to
            # its actual axis. Estimate the initial axis from nearby foreground.
            lo = np.maximum(seed - 4, 0); hi = np.minimum(seed + 5, mask.shape)
            # Use the same connectivity as tracing. Disconnected strands in
            # the window can otherwise rotate the estimated axis by 90°.
            patch = mask[lo[0]:hi[0], lo[1]:hi[1]]
            components, _ = ndi.label(patch, structure=np.ones((3, 3), bool))
            local = np.argwhere(components == components[tuple(seed - lo)]) + lo - seed
            _, vectors = np.linalg.eigh(local.T @ local)
            axis = vectors[:, -1]
            candidates = [np.asarray(q) for q in peaks_at(tuple(seed), 1, True)]
            first_points = []
            for sign in (-1, 1):
                forward = [q for q in candidates if np.dot(q-seed, sign*axis) > .2]
                if forward:
                    first_points.append(max(forward, key=lambda q: np.dot(q-seed, sign*axis)/np.linalg.norm(q-seed)))
        else:
            first_points = peaks_at(tuple(seed), radius, False)
        arms = [_extend(seed, first, advance) for first in first_points]
        if len(arms) == 1:
            tips.append((seed, first_points[0], arms[0], len(paths)))
        elif len(arms) > 2:
            junctions.append(tuple(seed))
        # Opposite arms from the same seed form a single full fiber. Joining
        # only after global deduplication used to discard half of a trace.
        paths.extend(_join(_deduplicate(arms, distance, mask, margin, signal), mask, max_angle, tangent_points, distance))

    # A straight extrapolation can hit the side of a bend and mimic a tip.
    # Revisit only components with two terminal seeds and no branching seed.
    # Keep the original angular and taper limits on the alternative route.
    # A rescue is accepted only if it actually visits the opposite seed.
    def bend_step(current, direction, seen):
        return _next_step(current, direction, distance, mask, limits, peaks_at, seen, bend=True)

    if len(tips) >= 2:
        branches = {labels[p] for p in junctions}
        by_region = {}
        for tip in tips:
            key = labels[tuple(tip[0])]
            if key not in branches:
                by_region.setdefault(key, []).append(tip)
        for pair in by_region.values():
            if len(pair) != 2:
                continue
            # Touching terminal arms already have a candidate seam. Preserve
            # the regular joiner's ordering and angular decision in this case.
            if not set(map(tuple, pair[0][2])).isdisjoint(map(tuple, pair[1][2])):
                continue
            for (seed, first, arm, index), opposite in (pair, pair[::-1]):
                target = opposite[0]
                extra = _extend(seed, first, bend_step)
                if np.any(np.all(extra == target, axis=1)):
                    paths[index] = extra
    paths = _deduplicate(paths, distance, mask, margin, signal)
    paths = _join(paths, mask, max_angle, tangent_points, distance)
    return _deduplicate(paths, distance, mask, margin, signal), distance, seeds
