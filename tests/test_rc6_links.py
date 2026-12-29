"""Native-voxel checks for reciprocal reconnection and exclusive assignment."""
from dataclasses import replace

import numpy as np
import pytest

from identifyfibers_engine.volume import Settings3D, _assign
from identifyfibers_engine.volume_tips import reconnect, _segment

CFG = Settings3D(ridge_hysteresis=True, continuity=True)
PITCH = np.array([1., .5, .5])


def line(a, b, z=2, y=4):
    return _segment(np.array([z, y, a]), np.array([z, y, b]))


def scene():
    m = np.zeros((5, 9, 24), bool)
    m[2, 4, 2:22] = True
    a, b = line(2, 10), line(13, 21)
    return [a, b], m, m.astype(float)


def link(p, m, c, pitch=PITCH, cfg=CFG):
    return reconnect(p, m, c, .1, pitch, cfg)


@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_rejoin_native_chain_and_preserve_signal(swap, reverse):
    paths, mask, contrast = scene()
    if reverse:
        paths = [p[::-1] for p in paths[::-1]]
    order = [0,2,1] if swap else [0,1,2]
    paths = [p[:,order] for p in paths]
    mask = mask.transpose(order)
    x = contrast.transpose(order)
    joined = link(paths, mask, x, PITCH[order])
    assert len(joined) == 1
    assert set(map(tuple,joined[0])) == set(map(tuple,np.argwhere(mask)))
    owners = _assign(mask, joined, x, PITCH[order])
    assert np.array_equal(owners>0, mask)
    assert x[owners==1].sum() == x.sum()


@pytest.mark.parametrize("case", ["gap", "notch", "rival", "turn", "loop", "long", "parallel", "through"])
def test_no_shortcut_or_unilateral_link(case):
    paths, mask, c = scene()
    if case == "gap":
        mask[2,4,12] = False
    elif case == "notch":
        c[2,4,12] = .2
    elif case == "rival":
        arm = _segment(np.array([2,4,13]), np.array([2,7,21]))
        paths.append(arm)
    elif case == "turn":
        paths[1] = _segment(np.array([2,4,13]),np.array([2,8,13]))
    elif case == "loop":
        paths[1] = np.vstack([paths[1], paths[1][-2::-1]])
    elif case == "long":
        paths[0] = line(2,6)
    elif case == "parallel":
        paths[1] = line(2,10,y=5)
    else:
        paths.append(_segment(np.array([2,1,12]), np.array([2,7,12])))
    for p in paths:
        mask[tuple(p.T)] = True
        c[tuple(p.T)] = 1.
    assert len(link(paths, mask, c)) == len(paths)


def test_short_arms_evaluated_before_length_and_in_calibrated_space():
    p, m, x = scene()
    p = [p[0][-4:], p[1][:4]]
    assert len(link(p, m, x)) == 1
    assert len(link(p, m, x, cfg=replace(CFG, min_length=6.))) == 2
    assert len(link(p, m, x, pitch=np.array([1., .5, 1.]))) == 2


def test_chords_are_reciprocal_at_half_voxel_ties():
    a = np.array([1,1,1])
    b = np.array([2,5,9])
    np.testing.assert_array_equal(_segment(a,b),_segment(b,a)[::-1])
