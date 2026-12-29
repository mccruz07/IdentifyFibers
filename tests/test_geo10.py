"""Check cached geometry and exact pruning against an unpruned raster heap."""

from heapq import heappop, heappush
from itertools import product
from math import inf, sqrt

import numpy as np
import pytest

from identifyfibers_engine.geodesic import _Grid, _steps, shortest_path


def reference(cost, start, pitch):
    # Coordinate tuples, inclusive of zero-cost edges. This implementation
    # deliberately has no encoded offsets, geometry cache or pruning.
    moves = [(delta, sqrt(sum(k*k for i, k in zip(delta, pitch) if i)))
             for delta in product((-1, 0, 1), repeat=cost.ndim) if any(delta)]
    queue = [(0., start)]
    distance, previous = {start: 0.}, {}
    while queue:
        arrival, u = heappop(queue)
        if distance[u] != arrival:
            continue
        for delta, step in moves:
            v = tuple(i + j for i, j in zip(u, delta))
            if any(x < 0 or x >= n for x, n in zip(v, cost.shape)) or not np.isfinite(cost[v]):
                continue
            price = arrival + step * (0.5 * (float(cost[u]) + float(cost[v])))
            if price < distance.get(v, inf):
                distance[v] = price
                previous[v] = u
                heappush(queue, (price, v))
    return distance, previous


@pytest.mark.parametrize("shape, pitch", [
    ((8, 9), (.17, .17)),
    ((4, 5, 9), (.75, .17, .17)),
    ((4, 5, 9), (.27, .31, .11)),
    ((1, 3, 8), (3., .29, .29)),
])
@pytest.mark.parametrize("kind", ["zero", "uniform", "stairs", "contrast"])
def test_search_retains_every_arrival_bit_and_first_predecessor(shape, pitch, kind):
    r = np.random.default_rng(104)
    cost = r.uniform(.1, 2., shape)
    if kind == "zero":
        cost.fill(0)
    elif kind == "uniform":
        cost.fill(1)
    elif kind == "stairs":
        cost = np.floor(cost * 3).astype(np.float32)
    else:
        cost = 10. ** (cost * 20 - 25)
    cost[r.random(shape) < .25] = np.inf
    cost = cost[::-1]
    start = tuple(np.argwhere(np.isfinite(cost))[0].tolist())
    grid = _Grid(cost, pitch)
    expected, parents = reference(cost, start, pitch)
    distances, received = grid.search(grid.key(start))
    assert {grid.key(k): v.hex() for k, v in expected.items()} == {
        k: v.hex() for k, v in distances.items()}
    assert {grid.key(k): grid.key(v) for k, v in parents.items()} == received


def test_cache_keys_include_physical_spacing_and_all_neighbor_strides():
    a = _Grid(np.ones((6, 4, 3)), (.75, .25, .25))
    b = _Grid(np.ones((8, 4, 3)), (.75, .25, .25))
    assert a.steps is b.steps and isinstance(a.steps, tuple)
    assert a.steps != _Grid(np.ones(a.shape), (.25, .25, .25)).steps
    assert a.steps != _Grid(np.ones((6, 5, 3)), (.75, .25, .25)).steps
    assert a.steps != _Grid(np.ones((6, 4, 5)), (.75, .25, .25)).steps
    info = _steps.cache_info()
    assert info.maxsize and info.currsize <= info.maxsize
    assert len(a.price) != len(b.price)
    for point in np.ndindex(a.shape):
        assert a.key(point) == np.ravel_multi_index(tuple(i+1 for i in point), a.padded)


def test_invalid_endpoints_are_never_truncated_or_wrapped():
    data = np.ones((8, 8))
    with pytest.raises(TypeError):
        shortest_path(data, (1., 2.5), (3, 4))
    for bad in [(-1, 0), (8, 0), (0, 8), (1, 2, 3)]:
        with pytest.raises(ValueError):
            shortest_path(data, bad, (3, 4))
