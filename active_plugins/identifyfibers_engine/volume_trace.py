"""Distance-guided 3D centerlines. Each non-junction branch is consumed once."""

from itertools import product
from heapq import heappop, heappush
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from skimage.morphology import skeletonize

from . import shallow
from .geodesic import double_sweep
from .volume_geometry import OFFSETS, component_distance


# Each undirected edge is tested only in its lexicographically positive
# direction. Precompute intermediate corners for the same shortcut test
# on every voxel of a large centerline network.
_FORWARD = tuple(
    (*d, tuple(p for p in product(*[(0, v) if v else (0,) for v in d])
               if any(p) and p != d))
    for d in OFFSETS if d > (0, 0, 0)
)


def _graph(points):
    if isinstance(points, np.ndarray):
        points = points.tolist()
    graph = {tuple(p): set() for p in points}
    for p, neighbors in graph.items():
        z, y, x = p
        for dz, dy, dx, between in _FORWARD:
            q = (z + dz, y + dy, x + dx)
            if q not in graph:
                continue
            if between and any((z + i, y + j, x + k) in graph for i, j, k in between):
                continue
            neighbors.add(q)
            graph[q].add(p)
    return graph


def _components(nodes, graph):
    todo = set(nodes)
    groups = []
    # Repeatedly taking min(todo) becomes quadratic for many branches.
    # Sorted traversal visits the same component roots in the same order.
    for start in sorted(todo):
        if start not in todo:
            continue
        todo.remove(start)
        group, queue = {start}, [start]
        while queue:
            for q in graph[queue.pop()]:
                if q in todo:
                    todo.remove(q)
                    queue.append(q)
                    group.add(q)
        groups.append(group)
    return groups


def _connector(a, b, zone, graph, spacing):
    if a == b:
        return [a]
    queue, costs, previous = [(0.0, a)], {a: 0.0}, {}
    while queue:
        cost, p = heappop(queue)
        if p == b:
            route = [b]
            while route[-1] != a:
                route.append(previous[route[-1]])
            return route[::-1]
        if cost != costs[p]:
            continue
        for q in graph[p] & zone:
            value = cost + np.linalg.norm((np.subtract(q, p)) * spacing)
            if value < costs.get(q, np.inf):
                costs[q] = value
                previous[q] = p
                heappush(queue, (value, q))
    raise RuntimeError("Disconnected junction")


class _Junction:
    """Reuse a sparse physical graph for a large connected junction.

    Compute distances in compiled code but recover paths using the original
    heap ordering. Among equally short incoming edges, the first settled
    predecessor has the smallest (distance, lexicographic voxel) pair.
    """
    def __init__(self, zone, graph, spacing, queries, evidence=None):
        self.original = (zone, graph, spacing)
        self.nodes = sorted(zone)
        self.index = {p: i for i, p in enumerate(self.nodes)}
        steps = {d: np.linalg.norm(np.asarray(d) * spacing) for d in OFFSETS}
        indices, data, indptr = [], [], [0]
        for p in self.nodes:
            z, y, x = p
            for q in graph[p] & zone:
                indices.append(self.index[q])
                data.append(steps[q[0] - z, q[1] - y, q[2] - x])
            indptr.append(len(data))
        n = len(self.nodes)
        self.adj = csr_matrix((data, indices, indptr), shape=(n, n))
        self.landmarks = self.adjusted = None
        # Precompute only when many paths will reuse the same large zone.
        # Limit all indices to 16 MiB and each to sqrt(queries) searches.
        cost_per_point = 16 if evidence is not None else 8
        k = min(int(np.sqrt(queries)), (16 * 1024**2) // (len(graph) * cost_per_point))
        if n >= 1024 and k >= 4 and self.adj.data.min() > np.finfo(float).tiny:
            self.landmarks = np.empty((k, n))
            nearest = np.full(n, np.inf)
            if evidence is not None:
                contrast, floor = evidence
                samples = contrast[tuple(np.asarray(self.nodes).T)].astype(float)
                self.risk = np.where(samples < floor, 1, -1)
                # Largest possible h keeping every adjusted edge positive.
                self.penalty = np.nextafter(self.adj.data.min(), 0.)
                self.adjusted = np.empty_like(self.landmarks)
                adj = self.adj.copy()
                adj.data += (self.penalty * .5) * (
                    self.risk[adj.indices] + np.repeat(self.risk, np.diff(adj.indptr)))
            for i, row in enumerate(self.landmarks):
                anchor = int(nearest.argmax())
                row[:] = dijkstra(self.adj, indices=anchor)
                if self.adjusted is not None:
                    self.adjusted[i] = dijkstra(adj, indices=anchor)
                np.minimum(nearest, row, out=nearest)
            # At most n additions per simple path. Enlarge the corridor
            # for rounding in two upper and four lower distance terms.
            self.slack = 16 * n * np.finfo(float).eps * self.landmarks.max()

    def deficit(self, a, b):
        """Lower bound on weak minus strong samples inside the connector.

        Modified step cost = original length + h times the mean node
        penalty (+1 weak, -1 strong). Summed along the original shortest
        route, the adjusted cost is at least its landmark lower bound.
        The original cost is at most its landmark upper bound. Subtract
        and account for both endpoints at half weight. Round down to
        leave the exact median test in control of ambiguous chains.
        """
        i, j = self.index[a], self.index[b]
        low = np.max(np.abs(self.adjusted[:, i] - self.adjusted[:, j]))
        high = np.min(self.landmarks[:, i] + self.landmarks[:, j])
        delta = (low - high - 4 * self.slack) / self.penalty
        return np.floor(delta - 0.5 * (self.risk[i] + self.risk[j]))

    def _distances(self, a, b):
        """Use triangle inequalities to skip only provably longer routes.

        Any detour via a landmark bounds the path length from above. For
        every voxel p on an optimal path, |d(L,a)-d(L,p)| <= d(a,p),
        and likewise for b. Their sum cannot exceed that upper bound.
        All shortest paths, including all ties, remain in the corridor.
        """
        adj, landmarks = self.adj, self.landmarks
        if landmarks is None:
            return dijkstra(adj, indices=a)
        upper = (landmarks[:, a] + landmarks[:, b]).min() + self.slack
        # First, widely separated landmarks suffice to get lower bounds.
        marks = landmarks[:8]
        lower = np.max(np.abs(marks - marks[:, a, None]), axis=0)
        lower += np.max(np.abs(marks - marks[:, b, None]), axis=0)
        weights = adj.data.copy()
        weights[(lower > upper)[adj.indices]] = np.inf
        sub = csr_matrix((weights, adj.indices, adj.indptr), shape=adj.shape)
        return dijkstra(sub, indices=a, limit=upper)

    def connect(self, a, b):
        if a == b:
            return [a]
        source, node = self.index[a], self.index[b]
        adj = self.adj
        distance = self._distances(source, node)
        path = [b]
        while node != source:
            target = distance[node]
            if not np.isfinite(target):
                return _connector(a, b, *self.original)
            start, stop = adj.indptr[node:node+2]
            best = (np.inf, None)
            for j in range(start, stop):
                p = adj.indices[j]
                if distance[p] + adj.data[j] == target:
                    best = min(best, (distance[p], p))
            # Extreme spacings can round a positive step down to zero.
            if best[0] >= target:
                return _connector(a, b, *self.original)
            node = best[1]
            path.append(self.nodes[node])
        return path[::-1]


def _match_arms(vectors, angle_limit):
    """Use a mutual-nearest-neighbor chain for greedy angle matching.

    Each arm ranks viable links by (angle, lower arm ID, higher arm ID).
    A mutually preferred edge must survive the globally sorted greedy
    scan since no earlier edge can take either endpoint. From any free arm,
    successive preferences therefore descend until they are mutual.
    Remove that pair, then recompute the preference of the previous arm.
    Each arm enters the chain at most once, using only linear storage.
    """
    arms = sorted(vectors)
    n = len(arms)
    if n < 2:
        return
    limit = angle_limit + 1e-8
    # Use the batch dot product only to shortlist candidates. Include
    # rounding error in three-term sums and cosine-angle round trips.
    # Recalculate close competitors using the original scalar expression.
    directions = np.asarray([vectors[a] for a in arms])
    guard = 64 * np.finfo(np.result_type(directions.dtype, np.float32)).eps
    floor = np.cos(np.deg2rad(limit)) - guard
    edges = np.asarray([a[0] for a in arms])
    active = np.isfinite(directions).all(axis=1)
    for start in range(n):
        if not active[start]:
            continue
        chain = [start]
        while chain:
            i = chain[-1]
            scores = np.einsum("ij,j->i", directions, -directions[i])
            scores[(edges == edges[i]) | ~active] = -np.inf
            cutoff = max(floor, min(1., scores.max()) - guard)
            best, target = np.inf, None
            for j in np.flatnonzero(scores >= cutoff):
                a, b = (arms[i], arms[j]) if i < j else (arms[j], arms[i])
                dot = -vectors[a] @ vectors[b]
                angle = np.degrees(np.arccos(np.clip(dot, -1, 1)))
                if angle <= limit and angle < best:
                    best, target = angle, j
                    if not angle:
                        break
            if target is None:
                active[chain.pop()] = False
            elif len(chain) > 1 and target == chain[-2]:
                active[i] = active[target] = False
                del chain[-2:]
                yield tuple(sorted((arms[i], arms[target])))
            else:
                chain.append(target)


def _supported_chord(a, b, mask, spacing):
    """Rasterize the straight line in its containing cells, inside foreground.

    A line digitized from its original endpoints may round differently
    when redrawn between two interior samples. For each step on the major
    axis, consider only the corners of the cell containing the chord.
    """
    delta = np.subtract(b, a)
    steps = int(np.max(np.abs(delta)))
    if not steps:
        return None
    pts = a + np.arange(steps + 1)[:, None] * delta / steps
    return _in_cells(pts, mask, spacing)


def _in_cells(pts, mask, spacing):
    nearest = np.rint(pts).astype(int)
    if np.any(nearest < 0) or np.any(nearest >= mask.shape):
        return None
    for row in np.flatnonzero(~mask[tuple(nearest.T)]):
        cell = product(*[sorted({int(np.floor(v)), int(np.ceil(v))}) for v in pts[row]])
        valid = [p for p in cell if all(0 <= v < lim for v,lim in zip(p,mask.shape)) and mask[p]]
        if not valid:
            return None
        nearest[row] = min(valid, key=lambda p: np.linalg.norm((p - pts[row]) * spacing))
    if np.max(np.abs(np.diff(nearest, axis=0))) > 1:
        return None
    return list(map(tuple, nearest.tolist()))


def _curved_route(a, b, chain, mask, spacing):
    """Follow common bending of the two tubes from foreground centroids.

    Correct a chord for transverse deviations of slab centroids from
    their own endpoint secant. The arm endpoints stay fixed. Reject
    unsupported samples and any gaps in lattice connectivity.
    """
    major = np.argmax(np.abs(np.subtract(chain[-1], chain[0])))
    slabs = np.moveaxis(mask, major, 0)
    span = b[major] - a[major]
    if not span:
        return None
    rows = np.arange(a[major], b[major]+np.sign(span), np.sign(span))
    centers = [np.argwhere(slabs[i]) for i in rows]
    if not all(len(c) for c in centers):
        return None
    centers = np.asarray([c.mean(axis=0) for c in centers])
    t = np.linspace(0,1,len(rows))[:,None]
    pts = (1-t)*a + t*b
    pts[:,[k for k in range(3) if k != major]] += centers - ((1-t)*centers[0] + t*centers[-1])
    return _in_cells(pts, mask, spacing)


def _free_tangents(branches, sides, chain, axis, spacing, mask):
    """Fit the slopes of the separated tubes outside a long fused stem.

    Short thinned arms are pulled inwards at the junction. Estimate their
    direction independently from the centroids of their foreground slices.
    Use the best sampled axis of the stem for the slices and nearest radial
    side to attribute each voxel to one arm. No change to object labels.
    """
    major = np.argmax(np.abs(np.subtract(chain[-1], chain[0])))
    slabs = np.moveaxis(mask, major, 0)
    transverse = [i for i in range(3) if i != major]
    unit = {}
    for side, z in zip(sides, [chain[0], chain[-1]]):
        lines = []
        for e, q in side:
            arm = np.asarray(branches[e][::-1] if q else branches[e])
            lines.append(arm)
        start = z[major]
        sign = int(np.sign(lines[0][-1, major] - start))
        end = min(sign * (a[-1, major] - start) for a in lines)
        if end < 2:
            return {}
        centers = [[], []]
        for i in range(1, end+1):
            j = start + sign * i
            local = [a[a[:, major] == j] for a in lines]
            if not all(len(p) for p in local):
                continue
            x, y = [p.mean(axis=0)[transverse]*spacing[transverse] for p in local]
            points = np.argwhere(slabs[j]) * spacing[transverse]
            owner = (points - (x+y) / 2) @ (x-y)
            for index, pts in enumerate([points[owner>0], points[owner<0]]):
                if not pts.size:
                    continue
                loc = np.empty(3)
                loc[transverse] = pts.mean(axis=0)
                loc[major] = j * spacing[major]
                centers[index].append(loc)
        for a, samples in zip(side, centers):
            if len(samples) < 2:
                return {}
            xyz = np.asarray(samples)
            t = xyz[:, major] * sign
            slope = (t - t.mean()) @ (xyz - xyz[0])
            unit[a] = slope / np.linalg.norm(slope)
    return unit


def _pinched_stem(chain, tips, sides, axis, spacing, mask, reach):
    """Check a shallow crossing for transverse constriction on both sides.

    Measure the change in foreground variance along the separation axis
    on each side of the stem. A constant-width shared trunk is ambiguous.
    Only called for an isolated double Y with four terminal branches.
    """
    normal = axis / np.linalg.norm(axis)
    u, v = (np.subtract(tips[a], tips[b]) * spacing for a, b in sides)
    u -= normal * (u @ normal)
    v -= normal * (v @ normal)
    if u @ v < 0:
        v = -v
    lateral = u + v
    if not np.linalg.norm(lateral):
        return False
    lateral /= np.linalg.norm(lateral)
    # Use the best-sampled longitudinal axis to group foreground samples.
    # Variance within a slab removes lateral centerline drift.
    major = np.argmax(np.abs(np.subtract(chain[-1], chain[0])))
    low, high = sorted((chain[0][major], chain[-1][major]))
    points = np.argwhere(mask)
    # Thin oblique voxel slices can alternate their apparent thickness
    # even on a straight constant-width trunk. Verify the taper in
    # calibrated slabs and across all voxels of the inner flanks.
    xyz = points*spacing
    xyz -= xyz.mean(axis=0)
    _, basis = np.linalg.eigh(xyz.T @ xyz)
    along, side = basis[:, 2], basis[:, 1]
    axial = xyz @ along
    if np.ptp(axial) >= 3 * reach:
        axial -= (axial.min() + axial.max())/2
        if not shallow._pinched(axial, xyz @ side, spacing, along, side, reach):
            return False
    major_index = points[:, major] - low
    within = (major_index > 0) & (major_index < high - low)
    ids = major_index[within]
    counts = np.bincount(ids, minlength=high-low)
    if not counts[1:].all():
        return False
    proj = (points[within] - chain[0]) @ (lateral * spacing)
    mean = np.bincount(ids, weights=proj)[1:] / counts[1:]
    var = np.bincount(ids, weights=(proj-mean[ids-1])**2)[1:] / counts[1:]
    # Linear fit over each half in order from the center outwards.
    # Require growth above the variance of a uniformly quantized voxel.
    quantization = np.sum((spacing * lateral)**2) / 12
    offset = np.arange(1, high-low) - (high-low)/2
    for sign in (-1, 1):
        side = sign * offset >= 0
        if np.count_nonzero(side) < 2:
            return False
        x = sign * offset[side]
        x -= x.mean()
        # Outward flaring only at the two junctions also occurs on a
        # constant-width trunk. Check typical widths along both halves,
        # requiring a narrower center than the middle of each flank.
        half = var[side]
        if np.median(half[x > 0]) <= np.median(half[x < 0]) + quantization:
            return False
        if x @ half * np.ptp(x) <= quantization * (x @ x):
            return False
    return True


def _split_crossings(branches, arms, zone_of, spacing, angle_limit, reach, mask):
    """Resolve a digital X thinned to two Y nodes with a common stem.

    Require four independent arms, two opposite continuations, and two
    straight chords supported throughout by the original foreground.
    A shallow crossing with short arms needs additional mask evidence.
    """
    used, bypass, occupied = set(), {}, set()
    for stem, chain in enumerate(branches):
        left, right = (zone_of.get(p) for p in (chain[0], chain[-1]))
        if left is None or right is None or left == right:
            continue
        if len(arms[left]) != 3 or len(arms[right]) != 3:
            continue
        sides = [[a for a in arms[z] if a[0] != stem] for z in (left, right)]
        ends = sides[0] + sides[1]
        ids = {a[0] for a in ends}
        if len(ids) != 4 or (ids | {stem}) & occupied:
            continue
        axis = np.subtract(chain[-1], chain[0]) * spacing
        span = np.linalg.norm(axis)
        if not span:
            continue
        # Sample on either side of one expected width, away from the
        # junction where thinning has pulled both arms together.
        tips, support, unit = {}, {}, {}
        shallow = False
        # For two equal tubes crossing at a shallow angle, the unresolved
        # run grows as the inverse sine of the angle. It may be much longer
        # than either visible arm. Require two Y junctions in isolation.
        isolated = len(branches) == 5 and len(arms) == 2
        for a in ends:
            edge, side = a
            arm = branches[edge][::-1] if side else branches[edge]
            xyz = np.asarray(arm) * spacing
            length = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xyz, axis=0), axis=1))]
            if length[-1] < max(span, 2 * reach):
                if not isolated or len(arm) < 4 or span <= reach:
                    break
                shallow = True
            i = np.searchsorted(length, min(reach, length[-1] / 2))
            j = min(len(length) - 1, np.searchsorted(length, length[i] + max(reach, span)))
            if j <= i:
                break
            # Least-squares slope against physical arc length avoids single-step rounding.
            arc = length[1:j + 1]
            tangent = (arc - arc.mean()) @ (xyz[1:j + 1] - xyz[1])
            norm = np.linalg.norm(tangent)
            if not norm or tangent @ axis * (-1 if a in sides[0] else 1) <= 0:
                break
            unit[a], tips[a], support[a] = tangent / norm, arm[i], arm[i:]
        if len(tips) != 4:
            continue
        if shallow:
            unit = _free_tangents(branches, sides, chain, axis, spacing, mask)
            if len(unit) != 4:
                continue
        # Do not invent a crossing between parallel or converging arms.
        def opens(a, b):
            diff = np.subtract(tips[a], tips[b]) * spacing
            transverse = diff - axis * ((diff @ axis) / span**2)
            return (unit[a] - unit[b]) @ transverse > 0

        if not all(opens(*side) for side in sides):
            continue
        if shallow and not _pinched_stem(chain, tips, sides, axis, spacing, mask, reach):
            continue

        def turn(u, v):
            return np.degrees(np.arccos(np.clip(u @ v, -1., 1.)))

        # A transverse bridge can be a connector between two parallel
        # tracks. Compare the total turn at both junctions with the turn
        # needed to enter and leave the proposed crossing chords.
        local = [turn(-unit[a], unit[b]) for a, b in sides]
        local_turn = sum(local) if max(local) <= angle_limit else np.inf
        possible = []
        for mates in (sides[1], sides[1][::-1]):
            # An X reverses the transverse order of the two incoming arms.
            a0, a1 = sides[0]
            b0, b1 = mates
            p = np.subtract(tips[a0], tips[a1]) * spacing
            q = np.subtract(tips[b0], tips[b1]) * spacing
            if p @ q * span**2 >= (p @ axis) * (q @ axis):
                continue
            routes, cost, bending = {}, 0., 0.
            for a, b in zip(sides[0], mates):
                v = np.subtract(tips[b], tips[a]) * spacing
                if v @ axis <= 0:
                    break
                v /= np.linalg.norm(v)
                angles = (turn(-unit[a], unit[b]), turn(-unit[a], v), turn(v, unit[b]))
                if max(angles) > angle_limit:
                    break
                pts = _supported_chord(tips[a], tips[b], mask, spacing)
                if pts is None and shallow:
                    pts = _curved_route(tips[a], tips[b], chain, mask, spacing)
                if pts is None:
                    break
                routes[a], routes[b] = (b, pts), (a, pts[::-1])
                cost += sum(angles)
                bending += sum(angles[1:])
            if len(routes) == 4 and bending < local_turn:
                possible.append((cost, routes))
        if not possible:
            continue
        _, routes = min(possible, key=lambda r: r[0])
        for edge, side in ends:
            seq = support[edge, side]
            branches[edge] = seq[::-1] if side else seq
        used.add(stem)
        occupied.update(ids | {stem})
        bypass.update(routes)
    return used, bypass


def _ordered_paths(graph, spacing, angle_limit, tangent_range, mask=None, evidence=None):
    # Collapse a cluster of adjacent junction voxels to one decision.
    zones = _components((p for p, v in graph.items() if len(v) > 2), graph)
    zone_of = {p: i for i, z in enumerate(zones) for p in z}
    branches, arms = [], [[] for z in zones]
    junction_voxels = set(zone_of)
    for chain in _components(set(graph) - junction_voxels, graph):
        tips = sorted(p for p in chain if len(graph[p] & chain) < 2)
        start = tips[0] if tips else min(chain)
        path, used = [start], {start}
        while True:
            options = (graph[path[-1]] & chain) - used
            if not options:
                break
            q = min(options)
            path.append(q)
            used.add(q)
        if not tips and len(path) > 2:
            path.append(start)
        contacts = [sorted(graph[p] & junction_voxels) for p in (path[0], path[-1])]
        if len(path) == 1:
            # A singleton may connect two decision zones.
            contacts = [contacts[0][:1], contacts[0][1:2]]
        for side, choices in enumerate(contacts):
            if choices:
                anchor = choices[0]
                arms[zone_of[anchor]].append((len(branches), side))
                if side:
                    path.append(anchor)
                else:
                    path.insert(0, anchor)
        branches.append(path)
    visited, crosses = (set(), {}) if mask is None else _split_crossings(
        branches, arms, zone_of, spacing, angle_limit, tangent_range, mask)
    links = {}
    for zone, ends in zip(zones, arms):
        if any(edge in visited for edge, _ in ends):
            continue
        vectors = {}
        for edge, side in ends:
            path = branches[edge][::-1] if side else branches[edge]
            # Difference integer coordinates before calibration. Subtracting
            # scaled absolute positions breaks tied deflections at a symmetric
            # junction when the voxel size changes by a single ULP.
            voxels = np.asarray(path)
            steps = np.diff(voxels, axis=0) * spacing
            arc = np.cumsum(np.linalg.norm(steps, axis=1))
            j = min(np.searchsorted(arc, tangent_range) + 1, len(path) - 1)
            # The first voxel after a broad junction can be a diagonal shortcut.
            # Estimate the continuation along the arm beyond that voxel.
            base = 1 if j >= 3 else 0
            v = (voxels[j] - voxels[base]) * spacing
            if np.linalg.norm(v) > 0:
                vectors[edge, side] = v / np.linalg.norm(v)
        for a, b in _match_arms(vectors, angle_limit):
            links[a], links[b] = (b, zone), (a, zone)
    routes = {}
    starts = [(i, s) for i in range(len(branches)) for s in (0, 1)]
    for start in sorted(starts, key=lambda k: (k in links or k in crosses, k)):
        edge, side = start
        if edge in visited:
            continue
        result, deferred = [], []
        while edge not in visited:
            visited.add(edge)
            segment = branches[edge][::-1] if side else branches[edge]
            result.extend(segment if not result else segment[1:])
            bridge = crosses.get((edge, 1 - side))
            if bridge is not None:
                (edge, side), route = bridge
                result.extend(route[1:])
                continue
            link = links.get((edge, 1 - side))
            if link is None:
                break
            (edge, side), zone = link
            next_anchor = branches[edge][-1 if side else 0]
            if len(zone) >= 128:
                # A large zone may require thousands of shortest paths.
                key = zone_of[next_anchor]
                if key not in routes:
                    routes[key] = _Junction(zone, graph, spacing, len(arms[key]) // 2, evidence)
                route = routes[key]
                if route.adjusted is not None and result[-1] != next_anchor:
                    deferred.append((len(result), route))
                    result.append(next_anchor)
                    continue
                connector = route.connect(result[-1], next_anchor)
            else:
                connector = _connector(result[-1], next_anchor, zone, graph, spacing)
            result.extend(connector[1:])
        if deferred:
            contrast, floor = evidence
            scores = contrast[tuple(np.asarray(result).T)].astype(float)
            deficit = 2 * np.count_nonzero(scores < floor) - len(scores)
            deficit += sum(route.deficit(result[i-1], result[i]) for i, route in deferred)
            if deficit > 0:
                # A majority of weak samples rules out a passing median.
                yield None
                continue
            filled, last = [], 0
            for i, route in deferred:
                filled.extend(result[last:i])
                filled.extend(route.connect(result[i-1], result[i])[1:-1])
                last = i
            result = filled + result[last:]
        if len(result) > 1:
            yield np.asarray(result, dtype=int)


def _fallback(mask, distance, spacing):
    """A center-favoring geodesic diameter when thinning erases an entire tube."""
    cost = np.full(mask.shape, np.inf)
    cost[mask] = 1 / np.maximum(distance[mask], 0.5 * min(spacing))
    seed = np.unravel_index(np.argmax(distance), mask.shape)
    ridge = mask & (distance == ndi.maximum_filter(distance, size=3))
    targets = ridge if ridge.sum() > 1 else mask
    return double_sweep(cost, seed, targets, spacing)


def _skeletonize_volume(mask):
    """Lee thinning for 3D masks, including one-plane component crops.

    scikit-image 0.18 returns a byte array (foreground 255 for boolean
    input). Newer releases return a boolean mask. Always expose booleans.
    """
    binary = np.ascontiguousarray(mask, dtype=bool)
    return skeletonize(binary, method="lee").astype(bool, copy=False)


def traces(mask, distance, spacing, angle_limit, tangent_range, evidence=None):
    """Trace a component, optionally ruling out provably weak median paths.

    Only supply evidence if the caller filters paths by that contrast and
    threshold before any operation dependent on how many traces exist.
    """
    # Preserve digital lines that already have no filled voxel faces.
    # In particular, Lee thinning can displace the meeting point of a thin T.
    has_face = False
    for a, b in ((0, 1), (0, 2), (1, 2)):
        if mask.shape[a] < 2 or mask.shape[b] < 2:
            continue
        grid = mask.transpose(a, b, 3-a-b)
        if (grid[:-1, :-1] & grid[1:, :-1] & grid[:-1, 1:] & grid[1:, 1:]).any():
            has_face = True
            break
    if has_face and max(mask.shape) > 3:
        pair = shallow.recover(mask, spacing, angle_limit, tangent_range)
        if pair is not None:
            return pair, False
    sk = _skeletonize_volume(mask) if has_face else mask
    graph = _graph(np.argwhere(sk))
    paths = list(_ordered_paths(graph, spacing, angle_limit, tangent_range, mask, evidence))
    if not paths and mask.sum() > 1:
        # Thinning can erase an even-width tube. A sheet or compact blob
        # also has a geodesic diameter, but it gives no unique longitudinal axis.
        xyz = np.argwhere(mask) * spacing
        xyz -= xyz.mean(axis=0)
        eigen = np.linalg.eigvalsh(xyz.T @ xyz)
        if eigen[-1] >= 4 * eigen[-2] and eigen[-1] > 0:
            if distance is None:
                distance = component_distance(mask, spacing)
            path = _fallback(mask, distance, spacing)
            if len(path) > 1:
                return [path], True
    # A rejected path still proves that thinning produced a trajectory.
    # Discard its placeholder only after the erosion fallback decision.
    return [p for p in paths if p is not None], False


def _open_chain(graph):
    return (sum(len(v) == 1 for v in graph.values()) == 2 and
            all(len(v) in (1, 2) for v in graph.values()))


def covered_return(mask, path, spacing, cfg):
    """Recover truncated returning arms only when the new chain covers the mask.

    Return a replacement or None. Called only for one non-fallback skeleton
    trace. The physical geometry, measured voxels and foreground stay fixed.
    """
    if len(path) < 3 or np.array_equal(path[0], path[-1]):
        return
    xyz = path * spacing
    centered = xyz - xyz.mean(0)
    axis = np.linalg.eigh(centered.T @ centered)[1][:, -1]
    t = centered @ axis
    # Both ends of a return occupy the same half of its principal direction.
    if t[0] * t[-1] <= 0 or np.ptp(t) < cfg.min_length:
        return

    points = np.argwhere(mask) * spacing
    radius = cfg.width_max / 2

    def uncovered(curve):
        nearest = cKDTree(curve).query(points)[1]
        offset = np.maximum(np.abs(points - curve[nearest]) - spacing / 2, 0.)
        return nearest[(offset * offset).sum(axis=1) > radius**2]

    # Try the other in-plane scan order only if a tip leaves measured
    # foreground beyond the physical radius, ignoring mere side roughness.
    outside = uncovered(xyz)
    if not np.any((outside == 0) | (outside == len(path)-1)):
        return
    original = _graph(np.argwhere(_skeletonize_volume(mask)))
    if len(original) != len(path) or not _open_chain(original):
        return

    def orientations():
        # The diagonal of a square is unchanged by transposition.
        yield _skeletonize_volume(mask.swapaxes(1, 2)).swapaxes(1, 2)
        mirror = mask[:, :, ::-1]
        yield _skeletonize_volume(mirror)[:, :, ::-1]
        yield _skeletonize_volume(mirror.swapaxes(1, 2)).swapaxes(1, 2)[:, :, ::-1]

    for alternative in orientations():
        graph = _graph(np.argwhere(alternative))
        if not _open_chain(graph):
            continue
        chain = next(_ordered_paths(graph, spacing, cfg.max_angle, cfg.width_max), None)
        if chain is None or len(chain) != len(graph):
            continue
        # The old chain must occur in the same order within its 26-neighborhood.
        curve = chain * spacing
        nearest = cKDTree(curve).query(xyz)[1]
        if np.any(np.abs(chain[nearest] - path) > 1):
            continue
        steps = np.diff(nearest)
        if not (np.all(steps >= 0) or np.all(steps <= 0)):
            continue
        if not len(uncovered(curve)):
            return chain
