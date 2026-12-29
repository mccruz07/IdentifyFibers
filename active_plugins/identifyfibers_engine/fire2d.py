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
from math import ceil, sqrt
from .spatial import PathBoxes
from .scanlines import _line_filter
from .path_identity import has_valley, _tail, _arc, _owners


_DUPLICATE_WINDOW = 5
_DUPLICATE_COSINE = np.cos(np.deg2rad(35))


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


def _ring_peaks(scores, rounded=None):
    """Prominent maxima on a short circular perimeter (at most 128 samples).

    Open at a global minimum. Both sides of each peak now reach their
    prominence base before the boundary, so no tiling of the ring is needed.
    Keep the clockwise midpoint of even plateaus, including across the seam.
    """
    values = (scores.round(9) if rounded is None else rounded).tolist()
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
        if height <= ring[i] or height - ring[0] < prominence:
            continue
        index = (start + (left + i) // 2) % n
        if scores[index] < level:
            continue
        # Each side must descend sufficiently before encountering a higher peak.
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


def _ring_candidates(point, radius, distance, mask, all_foreground=False, peak_cache=None,
                     interior=None):
    """True local maxima on a closed square perimeter, including flat peak tops."""
    offsets = _ring_steps(radius)
    y, x = map(int, point)
    height, width = mask.shape
    # On the innermost ring each ray is only one pixel. The foreground
    # test already has to visit these neighbors, so avoid a second gather.
    if (all_foreground and radius == 1 and distance.dtype == np.float64
            and 0 < y < height-1 and 0 < x < width-1):
        return [(y+dy, x+dx) for dy, dx in offsets
                if mask[y+dy, x+dx] and distance[y+dy, x+dx] > .1]
    if (distance.flags.c_contiguous and radius <= y < height - radius
            and radius <= x < width - radius):
        index = (y * width + x) + _ring_indices(radius, width)
        if interior is not None and not all_foreground:
            return _supported(y, x, radius, offsets, interior(index), mask)
        scores = distance.ravel()[index].astype(float, copy=False)
    else:
        coords = _ring_offsets(radius) + point
        valid = ((coords >= 0) & (coords < mask.shape)).all(axis=1)
        scores = np.zeros(len(coords))
        scores[valid] = distance[coords[valid, 0], coords[valid, 1]]
    if all_foreground:
        indices = np.nonzero(scores > .1)[0]
    else:
        # Both sampling paths above yield native float64. Positions,
        # ray validity and mask ownership must still be checked locally.
        indices = _ring_peaks(scores) if peak_cache is None else peak_cache(scores.tobytes())
    return _supported(y, x, radius, offsets, indices, mask)


def _supported(y, x, radius, offsets, indices, mask):
    # Only positive scores can reach here, hence both coordinates are valid.
    result = []
    for i in indices:
        dy, dx = offsets[i]
        yy, xx = y + dy, x + dx
        if radius == 1:
            if mask[yy, xx]:
                result.append((yy, xx))
            continue
        # The raster ray includes its endpoint. Avoid checking the
        # same pixel twice and constructing a generator per candidate.
        for iy, ix in _ray_offsets(dy, dx):
            if not mask[y + iy, x + ix]:
                break
        else:
            result.append((yy, xx))
    return result


def _interior_peaks(distance):
    """Round once per image. Peak heights and the cache key stay unrounded."""
    raw = distance.ravel()
    rounded = raw.round(9)
    cache = {}

    def lookup(index):
        scores = raw[index]
        key = scores.tobytes()
        peaks = cache.get(key)
        if peaks is None:
            peaks = _ring_peaks(scores, rounded[index])
            if len(cache) >= 2048:
                cache.clear()
            cache[key] = peaks
        return peaks
    return lookup


def nucleate(mask, distance, spacing=4, origin=(0, 0), *, return_labels=False, components=None):
    """Distance maxima with deterministic suppression and per-component fallback."""
    if not mask.any():
        empty = np.empty((0, 2), int)
        return (empty, None) if return_labels else empty
    # Coordinate-only perturbation breaks flat ridges reproducibly, no global RNG.
    # Parent crops must use global pixel indices to preserve ties on ridges.
    # Windows builds can use 32-bit default integers. Promote the axes
    # before multiplying, even on small images and offset parent crops.
    y = (np.arange(mask.shape[0], dtype=np.int64) + origin[0])[:, None]
    x = np.arange(mask.shape[1], dtype=np.int64) + origin[1]
    perturbed=distance + 1e-7*((y*73856093 ^ x*19349663) % 997)/997
    maxima = mask & (perturbed == _line_filter(
        ndi.maximum_filter, perturbed, size=2*spacing+1, mode="constant"))
    rows, cols = np.nonzero(maxima)
    labels, count = (components if components is not None else
                     ndi.label(mask, structure=np.ones((3,3))))
    occupied = np.zeros(count+1, bool)
    occupied[labels[rows, cols]] = True
    occupied[0] = True
    missing = np.flatnonzero(~occupied)
    if len(missing):
        seeds = []
        slices = ndi.find_objects(labels)
        for index in missing:
            box = slices[index-1]
            region = np.argwhere(labels[box] == index)
            point = region[np.argmax(distance[box][tuple(region.T)])]
            seeds.append((point[0]+box[0].start, point[1]+box[1].start))
        more_y, more_x = np.asarray(seeds).T
        rows = np.concatenate((rows, more_y))
        cols = np.concatenate((cols, more_x))
    # Greatest distance first, then row and column in acquisition order.
    order = np.lexsort((cols, rows, -distance[rows, cols]))
    seeds = np.column_stack((rows[order], cols[order])).astype(int, copy=False)
    return (seeds, labels) if return_labels else seeds


@lru_cache(maxsize=128)
def _tangent_indices(size, window):
    indices = np.arange(size)
    return np.minimum(indices + window, size - 1), np.maximum(indices - window, 0)


def _tangents(path, window=_DUPLICATE_WINDOW):
    # Keep long or rare chains out of the cache.
    index = _tangent_indices if len(path) <= 128 else _tangent_indices.__wrapped__
    ahead, behind = index(len(path), window)
    delta = path[ahead] - path[behind]
    norm = np.linalg.norm(delta, axis=1)
    return delta / np.maximum(norm[:, None], 1e-12)


def _deduplicate(paths, distance_map=None, mask=None, margin=None, signal=None, *,
                 components=None, changed_groups=None):
    """Suppress re-traces within the local fiber width, checking orientation.

    A fixed pixel tolerance missed opposite sides of the same broad fiber.
    Width-based matching still requires a foreground-supported connector, so
    separated parallel fibers are not collapsed across a background gap.
    """
    retained = []
    trees = []
    directions = []
    max_radii = []
    retained_radii = []
    # Integer pixel offsets must fit within the nonnegative maximum
    # tolerance. Only tighten the broad-phase bound for float64 distances,
    # where the scalar expression below uses the same precision as the
    # pixelwise upper bound. Other dtypes retain the conservative padding.
    lattice_bound = distance_map is not None and distance_map.dtype == np.float64
    if len(paths) < 2:
        return list(paths)
    # Arm chains are known to be wholly within one 8-connected component.
    # Every match at distance >1 requires a supported connector. For a
    # shorter distance both pixels are already in the same component.
    # A singleton therefore survives without any indexing. A short list
    # needs only direct box checks, not a spatial index.
    ordered = sorted(paths, key=lambda p: -len(p))
    groups, sizes = _owners(ordered, components if mask is not None else None)
    by_group, bounds = {}, {}
    kept = []
    retained_groups = []
    boxes = None
    if margin is None:
        margin = 1.5 if distance_map is None else 2 * float(distance_map.max())
    min_cosine = _DUPLICATE_COSINE
    for path, group in zip(ordered, groups):
        if sizes[group] == 1 or (changed_groups is not None and group not in changed_groups):
            kept.append(path)
            continue
        number = len(retained)
        direct = sizes[group] <= 16
        # For short chains two small scalar lists give the outer box and
        # both trimmed ranks at once. Long chains use partial selection.
        ranked = False
        if direct:
            if len(path) <= 64 and path.dtype.kind == "i":
                ys = sorted(path[:, 0].tolist())
                xs = sorted(path[:, 1].tolist())
                ylo, yhi, xlo, xhi = ys[0], ys[-1], xs[0], xs[-1]
                k = len(path) // 5
                y0, x0, y1, x1 = ys[k], xs[k], ys[-1-k], xs[-1-k]
                ranked = True
            else:
                ylo, xlo = map(int, path.min(axis=0))
                yhi, xhi = map(int, path.max(axis=0))
            bounds[number] = ylo, xlo, yhi, xhi
            candidates = by_group.setdefault(group, [])
        else:
            if boxes is None:
                boxes = PathBoxes()
            boxes.insert(number, path)
            bounds[number] = boxes.bounds[number]
            candidates = boxes.neighbors(number, margin)
        tangent = None
        duplicate = False
        if distance_map is not None:
            radii = distance_map[path[:, 0], path[:, 1]]
            max_radius = float(radii.max())
        for other in candidates:
            top, left, bottom, right = bounds[other]
            if direct:
                if (top > yhi + margin or left > xhi + margin or
                    bottom < ylo - margin or right < xlo - margin):
                    continue
            elif retained_groups[other] != group:
                continue
            # At most floor(n/5) samples can miss. The central ranks on
            # each axis must fit in the largest permitted expanded box.
            if not ranked:
                k = len(path) // 5
                ranks = path.copy()
                ranks.partition((k, len(path)-1-k), axis=0)
                y0, x0 = map(int, ranks[k])
                y1, x1 = map(int, ranks[-1-k])
                ranked = True
            if lattice_bound:
                pad = max(1, int(.8 * (max_radius + max_radii[other])))
            else:
                pad = 2 if distance_map is None else max(2, ceil(.8*(max_radius + max_radii[other])))
            if y0 < top - pad or y1 > bottom + pad or x0 < left - pad or x1 > right + pad:
                continue
            if trees[other] is None:
                trees[other] = cKDTree(retained[other])
            tree = trees[other]
            distance, index = tree.query(path)
            tolerance = 1.5
            if distance_map is not None:
                # Keep radii in path order. Delay full coordinates until a
                # geometric and angular match requires connector checks.
                tolerance = np.maximum(1.5, .8 * (radii + retained_radii[other][index]))
            # An angular or contrast veto cannot rescue a geometrically
            # impossible match. Avoid indexing the larger tangent arrays.
            matching = distance <= tolerance
            if np.count_nonzero(matching) / len(path) < .8:
                continue
            if tangent is None:
                tangent = _tangents(path)
            if directions[other] is None:
                directions[other] = _tangents(retained[other])
            matching &= np.abs((tangent * directions[other][index]).sum(axis=1)) >= min_cosine
            # Connector and intensity checks can only remove matches.
            if np.count_nonzero(matching) / len(path) < .8:
                continue
            valleys = 0
            if mask is not None:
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
            if not direct:
                boxes.remove(number)
            continue
        if direct:
            candidates.append(number)
        kept.append(path)
        retained_groups.append(group)
        retained.append(path)
        trees.append(None)
        directions.append(tangent)
        if distance_map is not None:
            max_radii.append(max_radius)
            retained_radii.append(radii)
    return kept


def _terminals(paths, tangent_points, distance_map, components):
    """Collect eligible end pixels, preserving forward arc accumulation order."""
    points, tokens = [], []
    if components is not None:
        groups, sizes = _owners(paths, components)
    for i, path in enumerate(paths):
        if components is not None and sizes[groups[i]] == 1:
            continue
        if len(path) <= 64 and path.dtype.kind == 'i':
            # Most seed arms are short pixel chains. Scalar distances avoid
            # several arrays per arm. Keep the same subtraction at the far end
            # as _arc so a cut exactly at the reach boundary stays eligible.
            chain = path.tolist()
            arc = [0.]
            y, x = chain[0]
            for v, u in chain[1:]:
                dy, dx = y-v, x-u
                arc.append(arc[-1] + sqrt(dy*dy + dx*dx))
                y, x = v, u
        else:
            chain, arc = path, _arc(path)
        stop = .4 * arc[-1]
        for end in (0, 1):
            radius = 2. if distance_map is None else float(distance_map[tuple(chain[-end])])
            reach = max(3., min(12., 2 * radius + tangent_points))
            for step in range(len(chain)):
                k = len(chain)-1-step if end else step
                offset = arc[-1]-arc[k] if end else arc[k]
                if offset > reach or offset >= stop:
                    break
                points.append(chain[k])
                tokens.append((i, end, k, float(offset)))
    return points, tokens


def _terminal_pairs(points, tokens, paths):
    # Distances <= 1.5 on the integer grid select exactly the 3x3 neighborhood.
    # Small arm groups can check these offsets directly. A spatial index is
    # preferable for the whole network and handles noninteger inputs.
    if len(paths) <= 4 and len(points) <= 64 and all(p.dtype.kind == 'i' for p in paths):
        known = {}
        start = 0
        pid = tokens[0][0]
        for b, (y, x) in enumerate(points):
            if tokens[b][0] != pid:
                # Only earlier paths can be partners. Do not generate
                # neighbors within one arm, even when a tip bends back.
                for a in range(start, b):
                    known.setdefault(tuple(points[a]), []).append(a)
                start = b
                pid = tokens[b][0]
            if start:
                y, x = int(y), int(x)
                for v in (y-1, y, y+1):
                    for u in (x-1, x, x+1):
                        for a in known.get((v, u), ()):
                            yield a, b
    elif len(points) >= 256:
        # Most pairs on a long chain are adjacent samples on the same
        # arm. Filter them before allocating Python tuples or sorting.
        pairs = cKDTree(points).query_pairs(1.5, output_type="ndarray")
        owner = np.fromiter((t[0] for t in tokens), dtype=int, count=len(tokens))
        distinct = owner[pairs[:, 0]] != owner[pairs[:, 1]]
        yield from map(tuple, pairs[distinct].tolist())
    else:
        yield from cKDTree(points).query_pairs(1.5)


def _opposed_axis(a, b):
    """Axis along which both seed arms leave the origin and stay apart."""
    for axis in (0, 1):
        origin = int(a[0, axis])
        if a[1, axis] < origin < b[1, axis]:
            low, high = a, b
        elif b[1, axis] < origin < a[1, axis]:
            low, high = b, a
        else:
            continue
        if ((len(low) == 2 or low[2:, axis].max() < origin - 1) and
                (len(high) == 2 or high[2:, axis].min() > origin + 1)):
            return axis
    return None


def _seed_join(a, b, max_angle, tangent_points, distance_map):
    """Fast path when the common seed is the only possible terminal join.

    If the two arms grow on opposite sides of one coordinate, and remain
    at least two pixels away from the seed after the first step, only
    pairs (0,0), (1,0) and (0,1) fit in the 1.5 pixel search. Each
    produces exactly the same sequence of pixels. A reverse cut at
    index 1 would revisit the seed and thus fail the reversal check.
    Only call for two simple, foreground-supported seed arms.
    """
    if _opposed_axis(a, b) is None:
        return None
    return _join_opposed(a, b, max_angle, tangent_points, distance_map)


def _join_opposed(a, b, max_angle, tangent_points, distance_map):

    def tangent(arm, i):
        span = max(tangent_points, ceil(3 * distance_map[arm[i, 0], arm[i, 1]]))
        k = min(len(arm)-1, i + span)
        return _unit(arm[k, 0]-arm[i, 0], arm[k, 1]-arm[i, 1])

    def eligible(arm):
        # The first step is at most sqrt(2), inside any terminal reach.
        # Four steps already have .4 * arc >= 1.6, so only very short
        # arms need to accumulate the length.
        if len(arm) >= 5:
            return True
        if len(arm) <= 3:
            return False
        arc = _arc(arm)
        return arc[1] < .4 * arc[-1]

    u, v = tangent(a, 0), tangent(b, 0)
    if (_angle(u, v) <= max_angle or
            (eligible(a) and _angle(tangent(a, 1), v) <= max_angle) or
            (eligible(b) and _angle(u, tangent(b, 1)) <= max_angle)):
        return [np.concatenate((a[::-1], b[1:]))]
    return [a, b]


def _angle(u, v):
    return float(np.degrees(np.arccos(max(-1., min(1., -u.dot(v))))))


def _compact(merged):
    keep = np.empty(len(merged), dtype=bool)
    keep[0] = True
    keep[1:] = (merged[1:, 0] != merged[:-1, 0]) | (merged[1:, 1] != merged[:-1, 1])
    return merged[keep]


def _join(paths, mask, max_angle, tangent_points, distance_map=None, *,
          components=None, seed_pair=False, changed_groups=None):
    """Join compatible terminal portions, trimming their overlapping tails.

    Nucleation from opposite sides can overshoot the same crossing. Comparing
    only the final pixels left these trajectories split even when they already
    overlapped. Each end may be paired once; branch interiors stay untouched.
    """
    if len(paths) < 2:
        return paths
    if seed_pair and len(paths) == 2:
        quick = _seed_join(*paths, max_angle, tangent_points, distance_map)
        if quick is not None:
            return quick
    points, tokens = _terminals(paths, tangent_points, distance_map, components)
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
            dy = path[other, 0] - path[index, 0]
            dx = path[other, 1] - path[index, 1]
            tangents[k] = _unit(dy, dx) if dy or dx else None
        return tangents[k]

    options = []
    # The priority list below has a total ordering including both indices.
    # An intermediate ordering of the same set of pairs is redundant.
    for a, b in _terminal_pairs(points, tokens, paths):
        i, e, ia, ta = tokens[a]
        j, f, ib, tb = tokens[b]
        if i == j:
            continue
        u, v = tangent(a), tangent(b)
        if u is None or v is None:
            continue
        angle = _angle(u, v)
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
        # On the pixel lattice a gap <= 1.5 has no interior. The two
        # retained chunks already include both bridge pixels. Reject an
        # immediate A-B-A reversal before selecting the pair of cuts.
        before = paths[i][ia + (1 if e == 0 else -1)]
        after = paths[j][ib + (1 if f == 0 else -1)]
        left, right = paths[i][ia], paths[j][ib]
        if left.dtype == right.dtype == np.dtype(int):
            if not mask[left[0], left[1]] or not mask[right[0], right[1]]:
                continue
            if left[0] == right[0] and left[1] == right[1]:
                if before[0] == after[0] and before[1] == after[1]:
                    continue
            elif ((before[0] == right[0] and before[1] == right[1]) or
                  (after[0] == left[0] and after[1] == left[1])):
                continue
            bridge = None
        else:
            bridge = _segment(left, right, mask)
            if bridge is None:
                continue
            if len(bridge) == 1:
                if np.array_equal(before, after):
                    continue
            elif np.array_equal(before, bridge[1]) or np.array_equal(after, bridge[-2]):
                continue
        if changed_groups is not None:
            changed_groups.add(int(components[left[0], left[1]]))
        links[a], links[b] = b, a
        cuts[a], cuts[b] = ia, ib
        if bridge is not None:
            bridges[a], bridges[b] = bridge, bridge[::-1]
    # Seed walks and paths assembled by this routine already have no
    # consecutive repeats. Reuse untouched arrays in those two cases.
    compact = seed_pair or changed_groups is not None
    if compact and not links:
        return paths
    visited, result = set(), []
    order = sorted(range(len(paths)), key=lambda i: ((i, 0) in links and (i, 1) in links, i))
    for first in order:
        if first in visited:
            continue
        if compact and (first, 0) not in links and (first, 1) not in links:
            result.append(paths[first])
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
            if out in bridges:
                chunks.append(bridges[out])
            current, entry = dest
        merged = chunks[0] if len(chunks) == 1 else np.concatenate(chunks)
        result.append(_compact(merged))
    return result


@lru_cache(maxsize=4096)
def _unit(dy, dx):
    """Unit vector for a repeated integer displacement. Treat as read-only."""
    vector = np.array([dy, dx], dtype=float)
    return vector / np.linalg.norm(vector)


def _radius(width):
    radius = ceil(2 * width)
    if radius < 2:
        return 2
    return 16 if radius > 16 else radius


def _tapered(distance, center, prefix):
    """Reject a taper if the radius grows more than 0.15 pixels in one step."""
    if distance.dtype == np.float64:
        previous = distance[center]
        for point in prefix:
            value = distance[point]
            if not (value - previous <= .15):
                return False
            previous = value
        return True
    # Array promotion at the cutoff can differ for scalar float32 tests.
    widths = [distance[center]] + [distance[p] for p in prefix]
    return (np.diff(widths) <= .15).all()


def _next_step(current, direction, distance, mask, limits, peaks_at, seen=None, bend=False):
    """Choose the best supported step. When revisiting, try the next choice."""
    tail = ()
    local_radius = float(distance[current])
    taper_limit = .65 * local_radius
    forward_y, forward_x = direction.tolist()
    if local_radius >= 2:
        reach = ceil(1.6 * local_radius) + 1
        y, x = map(int, current)
        # Round absolute coordinates to retain even-pixel tie breaking.
        dy = round(y + reach * forward_y) - y
        dx = round(x + reach * forward_x) - x
        # Avoid retaining uncommon long rays in the small lattice cache.
        ray = _ray_offsets(dy, dx) if reach <= 32 else tuple(zip(*line(0, 0, dy, dx)))
        height, width = mask.shape
        for stop, (iy, ix) in enumerate(ray):
            yy, xx = y + iy, x + ix
            if 0 <= yy < height and 0 <= xx < width and mask[yy, xx]:
                continue
            if stop > 1:
                prefix = tuple((y + r, x + c) for r, c in ray[1:stop])
                if (distance[prefix[-1]] < taper_limit
                        and (seen is None or seen.isdisjoint(prefix))
                        and _tapered(distance, current, prefix)):
                    tail = prefix
                    if not bend:
                        return None, None, tail
            break

    y, x = current
    for radius in range(_radius(local_radius), 0, -1):
        peaks = peaks_at(current, radius, radius == 1 and local_radius < 1.5)
        # Most rings have one admissible direction. Track the best free
        # ray directly, skipping lower-ranked rays before rasterization.
        best = None
        for nxt in peaks:
            point = tuple(nxt)
            if seen is not None and point in seen:
                continue
            dy, dx = point[0] - y, point[1] - x
            # An axial unit vector only selects a signed component. For
            # oblique vectors keep the original BLAS dot, including ties.
            limit = limits[radius]
            if not dy:
                cosine = forward_x if dx > 0 else -forward_x
            elif not dx:
                cosine = forward_y if dy > 0 else -forward_y
            elif limit > 0 and dy * forward_y <= 0 and dx * forward_x <= 0:
                continue
            else:
                cosine = float(direction.dot(_unit(dy, dx)))
            if cosine < limit or (tail and distance[point] < taper_limit):
                continue
            if best is not None:
                # Preserve the original tie order by radius at the peak
                # and then coordinates. Only ties need a distance lookup.
                if cosine < best[0]:
                    continue
                if (cosine == best[0] and
                        (-distance[point], point) >= (-distance[best[1]], best[1])):
                    continue
            if radius == 1:
                pixels = (point,)
            else:
                pixels = tuple((y + r, x + c) for r, c in _ray_offsets(dy, dx)[1:])
                if seen is not None and not seen.isdisjoint(pixels):
                    continue
            best = cosine, point, dy, dx, pixels
        if best is not None:
            _, point, dy, dx, pixels = best
            heading = direction + _unit(dy, dx)
            heading /= sqrt(heading.dot(heading))
            return point, heading, pixels
    return None, None, tail


def _separate_arms(arms, pad):
    """Prove that the shorter walk cannot match the longer one.

    Both arms start at one seed and step at most one pixel per axis. If the
    tip is more than pad + floor(n/5) beyond the other arm's bounding
    box, the last floor(n/5)+1 samples cannot match, ruling out 80%
    overlap. Keep the stable longest-first ordering. The ordinary test
    remains authoritative for all other cases.
    """
    a, b = arms
    if len(a) < len(b):
        a, b = b, a
    k = len(b) // 5
    reach = pad + k
    if len(b) <= reach + 1:
        return None
    for axis in (0, 1):
        tip, origin = int(b[-1, axis]), int(b[0, axis])
        if tip - reach > origin and tip - reach > a[:, axis].max():
            return [a, b]
        if tip + reach < origin and tip + reach < a[:, axis].min():
            return [a, b]
    return None


def _opposed_duplicates(a, b, axis, distance):
    """Decide simple seed pairs exactly, or defer to the general search.

    Both arms are supported simple pixel walks, longest first. Every pixel
    of a except the seed is at least one step beyond it on the opposite
    side of axis. A one-step arm b therefore maps both its samples uniquely
    to the seed. Both are within 1.5, neither connector has an interior and
    two samples cannot reach the eight-valley veto. Only the two identical
    tangent comparisons remain. Use the same window as _tangents.
    """
    if len(b) == 2:
        k = min(len(a)-1, _DUPLICATE_WINDOW)
        u = _unit(a[k, 0]-a[0, 0], a[k, 1]-a[0, 1])
        v = _unit(b[1, 0]-b[0, 0], b[1, 1]-b[0, 1])
        return bool(abs((u * v).sum()) >= _DUPLICATE_COSINE)

    # For a longer arm, prove enough misses to rule out 80% overlap.
    # Use the local tolerance only when the seed is strictly closer than
    # the entire opposite half-plane. A tie must use the original tree.
    radius = float(distance[b[0, 0], b[0, 1]])
    for j in range(-1, -2 - len(b) // 5, -1):
        along = int(b[j, axis]-b[0, axis])
        across = int(b[j, 1-axis]-b[0, 1-axis])
        if across*across >= 2*abs(along) + 1:
            return None
        threshold = max(1.5, .8 * (radius + float(distance[b[j, 0], b[j, 1]])))
        if sqrt(along*along + across*across) <= threshold:
            return None
    return False


def _seed_pair(arms, mask, max_angle, tangent_points, distance, margin, signal, pad):
    """Share the axis test across duplicate suppression and seed stitching."""
    a, b = arms
    if len(a) < len(b):
        a, b = b, a
    axis = _opposed_axis(a, b)
    distinct = _separate_arms((a, b), pad) if pad is not None else None
    if axis is not None and distinct is None and pad is not None:
        duplicate = _opposed_duplicates(a, b, axis, distance)
        if duplicate:
            return [a]
        if duplicate is not None:
            distinct = [a, b]
    if distinct is None:
        distinct = _deduplicate(arms, distance, mask, margin, signal)
    if axis is not None and len(distinct) == 2:
        return _join_opposed(a, b, max_angle, tangent_points, distance)
    return _join(distinct, mask, max_angle, tangent_points, distance, seed_pair=True)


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


@lru_cache(maxsize=1024)
def _principal_axis(yy, yx, xx):
    """Keep eigh's sign and tie conventions for repeated moment matrices."""
    _, vectors = np.linalg.eigh(np.array([[yy, yx], [yx, xx]], dtype=np.int64))
    return tuple(vectors[:, -1].tolist())


def _local_axis(point, foreground):
    """Accumulate the 9x9 patch's seed-connected second moments directly.

    Only thin seeds require this estimate. The patch is often a short line,
    so visit its foreground component without labeling unrelated strands.
    These integer sums equal local.T @ local, irrespective of visit order.
    """
    y, x = point
    top, left = max(0, y - 4), max(0, x - 4)
    bottom = min(foreground.shape[0], y + 5)
    right = min(foreground.shape[1], x + 5)
    pending = [point]
    seen = {point}
    yy = yx = xx = 0
    offsets = _ring_steps(1)
    while pending:
        row, col = pending.pop()
        dy, dx = row - y, col - x
        yy += dy * dy
        yx += dy * dx
        xx += dx * dx
        for dr, dc in offsets:
            r, c = row + dr, col + dc
            if top <= r < bottom and left <= c < right and foreground[r, c]:
                neighbor = (r, c)
                if neighbor not in seen:
                    seen.add(neighbor)
                    pending.append(neighbor)
    return _principal_axis(yy, yx, xx)


def trace_network(mask, max_angle=35, tangent_points=5, seed_spacing=4,
                  raw_distance=None, signal=None, origin=(0, 0), components=None):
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
    # Keep the output contiguous for the many flat ring-index lookups.
    distance = ndi.gaussian_filter(d, .5, mode='constant')
    seeds, labels = nucleate(mask, distance, seed_spacing, origin, return_labels=True, components=components)
    margin = 2 * float(distance.max())
    # The broad-phase bound must dominate both local radii. Other dtypes
    # retain the ordinary duplicate check and its array promotion rules.
    pad = None
    if distance.dtype == np.float64 and np.isfinite(margin):
        pad = max(1, int(.8 * margin))
    # Scalar indexing on a bool memoryview preserves strides, including
    # mirrored inputs. The view shares the original mask without a copy.
    foreground = memoryview(mask)
    # Amortize a single rounding pass on densely seeded fields. Limit the
    # rounded copy to 8 MiB and skip it entirely for sparsely seeded crops.
    interior = None
    if (distance.dtype == np.float64 and distance.flags.c_contiguous
            and distance.size <= min(1024**2, 4096 * len(seeds))):
        interior = _interior_peaks(distance)

    @lru_cache(maxsize=2048)
    def peak_indices(raw):
        # Only identical, unrounded perimeter samples can share maxima.
        return tuple(_ring_peaks(np.frombuffer(raw, dtype=float)))

    @lru_cache(maxsize=8192)
    def peaks_at(point, radius, all_foreground=False):
        return _ring_candidates(point, radius, distance, foreground, all_foreground,
                                peak_indices, interior)

    limits = {}
    for radius in range(1, 17):
        limit = max(max_angle, 70 if radius == 1 else np.degrees(np.arctan2(1.0, radius)))
        limits[radius] = float(np.cos(np.deg2rad(min(limit, 85))))

    @lru_cache(maxsize=8192)
    def best_step(current, dy, dx):
        return _next_step(current, np.array([dy, dx]), distance, foreground, limits, peaks_at)

    def advance(current, direction, seen):
        # Repeated seeds on one ridge often follow the same transitions.
        # Cache only the history-independent optimum with the exact heading.
        # A loop or branch may require a different decision for this arm.
        # Straight lattice walks often revisit an identical heading from
        # many seeds. At a bend the floating-point heading is almost always
        # new. Evaluate it directly, including the visited-pixel veto.
        dy, dx = direction.tolist()
        if dy and dx and abs(dy) != abs(dx):
            return _next_step(current, direction, distance, foreground, limits, peaks_at, seen)
        best = best_step(current, dy, dx)
        if seen.isdisjoint(best[2]):
            return best
        return _next_step(current, direction, distance, foreground, limits, peaks_at, seen)

    paths = []
    tips = []
    junctions = []
    # Group independent seed walks by component for locality in the
    # existing bounded caches. Restore seed order before resolving ties.
    walks = [None] * len(seeds)
    order = np.argsort(labels[tuple(seeds.T)], kind="stable") if len(seeds) else ()
    diagonal = sqrt(2.)
    for index in order:
        seed = seeds[index]
        point = (int(seed[0]), int(seed[1]))
        local_radius = distance[point]
        if local_radius < 1.5:
            # A one-pixel digital staircase has distance maxima orthogonal to
            # its actual axis. Estimate the initial axis from nearby foreground.
            axis = _local_axis(point, foreground)
            # A one-step displacement has norm 1 or sqrt(2). The two
            # projections have opposite signs. Preserve clockwise tie order.
            first_points = []
            projections = []
            for q in peaks_at(point, 1, True):
                dy, dx = q[0]-point[0], q[1]-point[1]
                projection = dy*axis[0] + dx*axis[1]
                if abs(projection) > .2:
                    projections.append((q, projection, abs(projection) / (diagonal if dy and dx else 1.)))
            for sign in (-1, 1):
                best = max((c for c in projections if sign*c[1] > 0),
                           key=lambda c: c[2], default=None)
                if best is not None:
                    first_points.append(best[0])
        else:
            first_points = peaks_at(point, _radius(local_radius), False)
        arms = [_extend(seed, first, advance) for first in first_points]
        # Opposite arms from one seed form a single full fiber before
        # global deduplication. Only a single arm may be extended later.
        if len(arms) < 2:
            joined = arms
        elif len(arms) == 2:
            joined = _seed_pair(arms, mask, max_angle, tangent_points, distance,
                                margin, signal, pad)
        else:
            distinct = _deduplicate(arms, distance, mask, margin, signal)
            joined = _join(distinct, mask, max_angle, tangent_points, distance, seed_pair=True)
        tip = (first_points[0], arms[0]) if len(arms) == 1 else None
        walks[index] = joined, tip, len(arms) > 2
    for seed, (joined, tip, junction) in zip(seeds, walks):
        if tip is not None:
            tips.append((seed, *tip, len(paths)))
        elif junction:
            junctions.append(tuple(seed))
        paths.extend(joined)
    del walks

    # A straight extrapolation can hit the side of a bend and mimic a tip.
    # Revisit only components with two terminal seeds and no branching seed.
    # Keep the original angular and taper limits on the alternative route.
    # A rescue is accepted only if it actually visits the opposite seed.
    def bend_step(current, direction, seen):
        return _next_step(current, direction, distance, foreground, limits, peaks_at, seen, bend=True)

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
    paths = _deduplicate(paths, distance, mask, margin, signal, components=labels)
    # Each link consumes two ends on the same foreground component.
    # Elsewhere the retained paths are already compact and keep their
    # relative order, so a repeated duplicate check has the same outcome.
    changed = set()
    paths = _join(paths, mask, max_angle, tangent_points, distance,
                  components=labels, changed_groups=changed)
    if changed:
        paths = _deduplicate(paths, distance, mask, margin, signal,
                             components=labels, changed_groups=changed)
    return paths, distance, seeds
