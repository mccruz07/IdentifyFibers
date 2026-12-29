"""Independent guards for narrow ROI indices, cache eviction and shared storage."""
import gc
import weakref

import numpy as np
import pytest

from identifyfibers_engine import fire2d, geodesic


@pytest.mark.parametrize("kind,last", [(np.int8, 127), (np.uint8, 255), (np.uint64, 255)])
def test_last_column_in_a_narrow_type_cannot_wrap_into_the_padding(kind,last):
    data = np.broadcast_to(1., (1, last + 1))
    source = np.asarray([0, last - 1], dtype=kind)
    target = np.asarray([0, last], dtype=kind)
    path = geodesic.shortest_path(data, source, target)
    np.testing.assert_array_equal(path, [[0, last - 1], [0, last]])


def test_no_source_held_after_repeated_geometry_cache_eviction():
    # A cache may retain reusable small index vectors, never an image.
    mask = np.broadcast_to(np.arange(35) % 2 == 0, (4, 35))[::-1,::-1]
    prices = np.ones((3, 4, 5), dtype=float)
    references = weakref.ref(mask), weakref.ref(prices)
    one = geodesic.shortest_path(prices, (0, 0, 0), (2, 3, 4), (.5,.2,.2))
    for j in range(geodesic._steps.cache_info().maxsize+1):
        geodesic._Grid(prices, (1.+j,.2,.2))
    other = geodesic.shortest_path(prices, (0, 0, 0), (2, 3, 4), (.5,.2,.2))
    np.testing.assert_array_equal(one, other)
    fire2d.trace_network(mask)
    del mask, prices
    gc.collect()
    assert all(ref() is None for ref in references)


def test_ring_boundary_over_a_transposed_zero_stride_mask():
    vector = np.zeros(127, bool)
    vector[0] = vector[-1] = True
    vector[44:84] = True
    mask = np.broadcast_to(vector, (81, 127)).T[::-1, :]
    traces, distances, seeds = fire2d.trace_network(mask)
    expected, d, se = fire2d.trace_network(mask.copy())
    assert len(traces) == len(expected) > 0
    assert distances.tobytes() == d.tobytes()
    np.testing.assert_array_equal(seeds, se)
    for a,b in zip(traces, expected):
        np.testing.assert_array_equal(a,b)
        assert mask[tuple(a.T)].all()
