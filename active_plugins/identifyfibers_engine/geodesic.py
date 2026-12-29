"""Minimum-cost paths on the native 2D or 3D sampling grid.

Only finite sites participate. An edge traverses half a cell at each
endpoint, in the physical units of the supplied spacing. Larger searches
can share a sparse graph. The ordered heap handles all costs and shapes.
"""
from functools import cached_property, lru_cache
from heapq import heappop, heappush
from itertools import chain, product
from math import inf, isfinite, prod, sqrt
from operator import index

import numpy as np

try:
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import dijkstra
except ImportError:  # Some frozen applications omit sparse submodules.
    dijkstra = None


@lru_cache(maxsize=128)
def _steps(strides, pitch):
    """Ordered moves depend on row/plane strides and physical pitch only."""
    result = []
    for delta in product((-1, 0, 1), repeat=len(pitch)):
        if any(delta):
            jump = sum(i * stride for i, stride in zip(delta, strides))
            length = sqrt(sum(s*s for i, s in zip(delta, pitch) if i))
            result.append((jump, length))
    return tuple(result)


class _Grid:
    def __init__(self, costs, spacing):
        a = np.asarray(costs, dtype=float)
        if a.ndim not in (2, 3):
            raise ValueError("Expected a 2D or 3D cost image")
        pitch = (1.,) * a.ndim
        if spacing is not None:
            supplied = np.asarray(spacing, dtype=float)
            if supplied.shape != (a.ndim,) or not all(isfinite(s) and s > 0 for s in supplied):
                raise ValueError("One finite positive spacing is required per axis")
            pitch = tuple(supplied.tolist())
        if (a < 0).any():
            raise ValueError("Dijkstra requires nonnegative costs")
        self.shape = a.shape
        # Encode coordinates as C-order integers with a virtual border.
        # A step off a face always hits an unused key, never the next row.
        self.padded = tuple(n + 2 for n in a.shape)
        live = np.nonzero(np.isfinite(a))
        sites = np.ravel_multi_index(tuple(x + 1 for x in live), self.padded)
        self.sites, self.values = sites, a[live]
        self.size = prod(self.padded)
        strides = (self.padded[-1], 1)
        if a.ndim == 3:
            strides = (self.padded[-2] * self.padded[-1],) + strides
        self.strides = strides
        self.steps = _steps(strides, pitch)

    def key(self, point):
        if len(point) != len(self.shape) or any(
                x < 0 or x >= n for x, n in zip(point, self.shape)):
            raise ValueError("Path endpoint outside cost image")
        # Bounds were checked above. Use integer indices to avoid a NumPy
        # dispatch for each single endpoint and to reject fractional indices.
        return sum((index(x) + 1) * s for x, s in zip(point, self.strides))

    @cached_property
    def price(self):
        return dict(zip(self.sites.tolist(), self.values.tolist()))

    def search(self, start, stop=None):
        """Settle by (cost, raster index). Equal arrivals retain the first parent."""
        # Bounded direct addressing avoids hashing on small component crops.
        # Two tables of pointers occupy at most 16 MiB on 64-bit Python.
        dense = self.size <= 48 * self.sites.size and self.size <= 2**20
        if dense:
            table = [None] * self.size
            distance = [-1.] * self.size
            for k, x in zip(self.sites.tolist(), self.values.tolist()):
                table[k] = x
                distance[k] = inf
            if not 0 <= start < self.size or table[start] is None:
                return {}, {}
            if stop is not None and (not 0 <= stop < self.size or table[stop] is None):
                return {}, {}
        else:
            table = self.price
            if start not in table or (stop is not None and stop not in table):
                return {}, {}
            distance = {}
            known = distance.get
        distance[start] = 0.
        previous = {}
        queue = [(0., start)]
        while queue:
            dist, u = heappop(queue)
            if dist != distance[u]:
                continue
            if u == stop:
                break
            here = table[u]
            for jump, length in self.steps:
                v = u + jump
                if dense:
                    bound = distance[v]
                else:
                    if v not in table:
                        continue
                    bound = known(v, inf)
                # The -1 sentinel also rejects obstacles and border cells.
                # A nonnegative step cannot improve any arrival <= dist.
                if dist >= bound:
                    continue
                candidate = dist + length * (0.5 * (here + table[v]))
                if candidate < bound:
                    distance[v] = candidate
                    previous[v] = u
                    heappush(queue, (candidate, v))
        if dense:
            distance = {k: distance[k] for k in chain((start,), previous)}
        return distance, previous

    def trace(self, previous, last):
        back = [last]
        while last in previous:
            last = previous[last]
            back.append(last)
        return np.column_stack(np.unravel_index(back[::-1], self.padded)) - 1


def _use_csr(grid, target_count=0):
    """Keep the heap for small crops, slender chains and large allocations."""
    n = grid.sites.size
    if dijkstra is None or n < (512 if len(grid.shape) == 2 else 192):
        return False
    if n < 3 * max(grid.shape):
        return False
    # Estimate the raster lookup, vertex work arrays and temporary edge
    # buffers including SciPy's transpose. This also bounds all CSR indices.
    estimated = 4 * grid.size + n * (160 + 24 * len(grid.steps)) + 5 * target_count
    return estimated <= 64 * 1024**2


def _graph(grid, lookup):
    """Store only forward edges, one per undirected physical step."""
    n = grid.sites.size
    if grid.values.min() <= 0:
        return None
    shift, length = zip(*grid.steps[len(grid.steps) // 2:])
    dest = lookup[grid.sites[:, None] + shift]
    keep = dest >= 0
    pointers = np.empty(n + 1, dtype=np.int32)
    pointers[0] = 0
    np.cumsum(keep.sum(axis=1, dtype=np.int32), out=pointers[1:])
    # Masked -1 entries temporarily address the last value. Only valid
    # edges enter the graph. Match the heap's order of binary64 operations.
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        weights = grid.values[:, None] + grid.values[dest]
        weights *= .5
        weights *= length
    data = weights[keep]
    if not data.size:
        return None
    # Retracing requires strictly increasing rounded arrivals. Use the
    # heap for zero steps and for scales where addition may absorb a step.
    upper = float(data.max()) * (2 * n)
    if not isfinite(upper) or float(data.min()) <= upper * float(np.finfo(float).eps):
        return None
    return csr_matrix((data, dest[keep], pointers), shape=(n, n))


def _sparse_path(grid, start, end=None, targets=None):
    """Return an exact route, or defer to the ordered heap."""
    lookup = np.full(grid.size, -1, dtype=np.int32)
    lookup[grid.sites] = np.arange(grid.sites.size, dtype=np.int32)
    if lookup[start] < 0 or (end is not None and lookup[end] < 0):
        return None
    graph = _graph(grid, lookup)
    if graph is None:
        return None
    if targets is not None:
        # Both sweeps visit the same connected component. np.argmax takes
        # the first maximum among reachable targets in raster order.
        ids = lookup[targets]
        ids = ids[ids >= 0]
        first = dijkstra(graph, directed=False, indices=lookup[start])
        ids = ids[np.isfinite(first[ids])]
        if not ids.size:
            return None
        start = int(grid.sites[ids[np.argmax(first[ids])]])
    arrival = dijkstra(graph, directed=False, indices=lookup[start])
    if targets is not None:
        end = int(grid.sites[ids[np.argmax(arrival[ids])]])
    if not isfinite(arrival[lookup[end]]):
        return None

    # SciPy predecessors can differ on ties. Every possible parent has
    # already settled. Select the smallest exact arrival, keeping the first
    # equal parent because offsets are in increasing raster order. Buffer
    # views read native Python scalars without building per-site dictionaries.
    price, distance = memoryview(grid.values), memoryview(arrival)
    lookup = memoryview(lookup)
    previous = {}
    v = end
    while v != start:
        j = lookup[v]
        here = price[j]
        best = target = distance[j]
        parent = None
        for jump, length in grid.steps:
            u = v + jump
            i = lookup[u]
            earlier = distance[i] if i >= 0 else inf
            if earlier < best and earlier + length * (0.5 * (here + price[i])) == target:
                best, parent = earlier, u
        if parent is None:
            return None
        previous[v] = parent
        v = parent
    return grid.trace(previous, end)


def shortest_path(costs, first, last, spacing=None):
    """Return an ordered integer centerline, or None if no legal path exists."""
    grid = _Grid(costs, spacing)
    end = grid.key(last)
    start = grid.key(first)
    if start == end:
        return grid.trace({}, end) if (grid.sites == start).any() else None
    # The heap can stop early on local queries. SciPy visits the entire
    # reachable component, even for two adjacent sites.
    if _use_csr(grid) and 2 * max(
            abs(index(a) - index(b)) for a, b in zip(first, last)) >= max(grid.shape):
        path = _sparse_path(grid, start, end)
        if path is not None:
            return path
    dist, prev = grid.search(start, end)
    return grid.trace(prev, end) if end in dist else None


def double_sweep(costs, seed, targets, spacing):
    """Trace the second of two geodesic sweeps between reachable ridge sites."""
    grid = _Grid(costs, spacing)
    if np.shape(targets) != grid.shape:
        raise ValueError("Ridge targets must match the image")
    start = grid.key(seed)
    sites = np.ravel_multi_index(tuple(x + 1 for x in np.nonzero(targets)), grid.padded)
    # np.nonzero supplies row-major order, as in argmax on the original map.
    if _use_csr(grid, sites.size):
        path = _sparse_path(grid, start, targets=sites)
        if path is not None:
            return path
    sites = sites.tolist()
    for sweep in range(2):
        dist, prev = grid.search(start)
        end = max(sites, key=lambda s: dist.get(s, -1.), default=None)
        if end not in dist:
            return np.empty((0, len(grid.shape)), dtype=int)
        if sweep:
            return grid.trace(prev, end)
        start = end
        del dist, prev
