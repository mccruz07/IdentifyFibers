"""Equivalence of FIRE location, identity and pixel ownership shortcuts."""

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import fire2d as fire
from identifyfibers_engine import path_identity as identity
from identifyfibers_engine import geometry


def test_seed_fallback_order_on_nearby_components():
    mask = np.zeros((40, 128), bool)
    mask[11, 6:120] = True
    mask[13, 6:120] = True
    mask[15:21, 7:119] = True
    mask[26:32, 5:115] = True
    seed_dist = ndi.distance_transform_edt(mask)
    origin = (20, 23000)
    tags = ndi.label(mask, np.ones((3, 3), bool))
    actual = fire.nucleate(mask, seed_dist, 8, origin, components=tags)
    # Scalar definition of the RC6 priority.
    r,c = np.indices(mask.shape, dtype=np.int64)
    rank = ((r+origin[0])*73856093 ^ (c+origin[1])*19349663) % 997
    values = seed_dist + 1e-7*rank/997
    maxima = mask & (values == ndi.maximum_filter(values, 17, mode='constant'))
    wanted = list(map(tuple,np.argwhere(maxima)))
    for idx in range(1, tags[1]+1):
        region = tags[0]==idx
        if not np.any(maxima & region):
            wanted.append(tuple(np.argwhere(region)[np.argmax(seed_dist[region])]))
    expected = sorted(wanted, key=lambda p: (-seed_dist[p], p))
    np.testing.assert_array_equal(actual, expected)


def test_ring_step_at_exact_minimum_and_adjacent_values():
    distance = np.full((7,9),.1)
    distance[2:5,3] = np.nextafter(.1, 1.)
    distance[3,5] = np.nextafter(.1, 0.)
    binary = np.ones(distance.shape, bool)
    binary[3,3] = False
    assert fire._ring_candidates((3,4),1,distance,binary,True)==[(2,3),(4,3)]


@pytest.mark.parametrize("n", [1,3,17])
def test_component_identity_matches_unrestricted_pairs(n):
    mask = np.zeros((32*n,90), bool)
    lines = []
    for i in range(n):
        y = 13+32*i
        x = np.arange(4,81)
        main = np.column_stack((np.full_like(x,y),x))
        branch = np.column_stack((y-np.clip(25-x,0,10)-np.clip(x-56,0,11),x))
        lines.extend([main,branch[::-1],main[30:33]+[8,0]])
    for p in lines:
        mask[tuple(p.T)] = True
    labels,count = ndi.label(mask, np.ones((3,3), bool))
    assert count == 2*n
    d = ndi.distance_transform_edt(mask)
    for fn in (identity.resolve_shared_tails, identity.resolve_shared_segments):
        ref = fn(lines,d,mask,5)
        grouped = fn(lines,d,mask,5,components=labels)
        assert grouped[1] == ref[1] and len(grouped[0])==len(ref[0])
        for p,q in zip(grouped[0],ref[0]):
            np.testing.assert_array_equal(p,q)
        lines = grouped[0]


@pytest.mark.parametrize("weight", [0., 1., 2.5])
def test_frontier_matches_priority_queue_with_edges_and_ties(weight):
    # Each independent strip has fewer than 256 seeded pixels. The joined
    # field exercises the bulk frontier and the final priority queue.
    rng = np.random.default_rng(4)
    mask = np.ones((95,132), bool)
    mask[5::6] = False
    marker = np.zeros(mask.shape,np.int32)
    marker[::6,::3] = np.arange(1,45)
    marker[4::6,2::3] = np.arange(88,44,-1)
    img = rng.integers(0,3,mask.shape).astype(float)
    tensor = tuple(rng.normal(size=mask.shape) for _ in range(3))
    actual = geometry.partition_regions(mask,marker,img,tensor,weight)
    for i in range(0,len(mask),6):
        block = np.s_[i:i+5]
        expected = geometry.partition_regions(mask[block],marker[block],img[block],
                                              tuple(t[block] for t in tensor),weight)
        np.testing.assert_array_equal(actual[block],expected)
    assert not np.any(actual[~mask])
