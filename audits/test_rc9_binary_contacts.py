"""External 3D label ownership at face, edge and corner contacts."""
from itertools import permutations

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume
from identifyfibers_engine.binary_contacts import resolve_diagonals


CFG = volume.Settings3D(.24, .6, 0.)
PITCH = np.array([.13, .1, .1])


def _pair(case):
    a = np.zeros((13, 46, 62), bool)
    b = np.zeros_like(a)
    if case == 'cross':
        a[2:5, 20:23, 4:58] = True
        b[6:9, 3:42, 29:32] = True
        # At closest approach the raised shaft touches the other only
        # along voxel edges. The tubes still cross in the XY projection.
        b[5, 23:26, 29:32] = True
    else:
        a[2:5, 4:7, 3:59] = True
        b[5:8, 7:10, 3:59] = True
    return a, b


def _partition(mask, spacing=PITCH, cfg=CFG):
    labels, n = ndi.label(mask, structure=np.ones((3, 3, 3)))
    resolve_diagonals(labels, n, spacing, cfg)
    np.testing.assert_array_equal(labels > 0, mask)
    return labels


@pytest.mark.parametrize('case', ['parallel', 'cross'])
@pytest.mark.parametrize('order', list(permutations(range(3))))
def test_diagonal_shafts_separate_losslessly_under_axis_permutation(case, order):
    a, b = [v.transpose(order) for v in _pair(case)]
    mask = a | b
    pitch = PITCH[list(order)]
    assert ndi.label(mask, structure=np.ones((3, 3, 3)))[1] == 1
    assert ndi.label(mask)[1] == 2
    image = (a + 2. * b).astype(np.float32)
    observation = volume.analyze_volume(image, pitch, CFG, binary=mask)
    np.testing.assert_array_equal(observation.labels > 0, mask)
    assert len(observation.fibers) == 2
    for domain in (a, b):
        labels = np.unique(observation.labels[domain])
        assert len(labels) == 1
        fiber = observation.fibers[labels[0] - 1]
        assert domain[tuple(fiber['path'].T)].all()
        assert fiber['IntensityIntegrated'] == image[domain].sum(dtype=float)


@pytest.mark.parametrize('contact', ['end', 'corner', 'face', 'speck', 'strip', 'line'])
def test_possible_continuations_keep_original_components(contact):
    mask = np.zeros((13, 19, 70), bool)
    mask[2:5, 4:7, 3:35] = True
    if contact == 'end':
        mask[2:5, 7:10, 35:66] = True
    elif contact == 'corner':
        mask[5:8, 7:10, 35:66] = True
    elif contact == 'face':
        mask[5:8, 4:7, 3:35] = True
    elif contact == 'speck':
        mask[5:8, 7:10, 15:18] = True
    elif contact == 'strip':
        mask[5, 7:10, 3:35] = True
    else:
        mask[:] = False
        mask[np.arange(13), np.arange(13), np.arange(13)] = True
    assert _partition(mask).max() == 1


def test_terminal_junction_has_no_interior_support_on_second_shaft():
    mask = np.zeros((13, 42, 51), bool)
    mask[2:5, 10:13, 3:48] = True
    mask[5:8, 13:38, 24:27] = True
    assert _partition(mask).max() == 1


def test_many_components_and_parent_crop_offsets():
    a, b = _pair('parallel')
    m = np.concatenate([a | b, a | b], axis=1)
    padded = np.pad(m, ((2, 3), (3, 4), (4, 5)))
    p = np.pad(np.full(m.shape, 7, np.int32), ((2, 3), (3, 4), (4, 5)))
    result = volume.analyze_volume(padded.astype(float), PITCH, CFG, binary=padded, parents=p)
    assert len(result.fibers) == 4
    np.testing.assert_array_equal(result.labels > 0, padded)
    for fiber in result.fibers:
        assert fiber['parent'] == 7
        assert padded[tuple(fiber['path'].T)].all()


@pytest.mark.parametrize('cfg', [volume.Settings3D(.24, .6, 9.), volume.Settings3D(3., 3., 0.)])
def test_unresolved_dimensions_preserve_existing_connection(cfg):
    a, b = _pair('parallel')
    assert _partition(a | b, cfg=cfg).max() == 1


def test_grayscale_branch_does_not_call_external_partition(monkeypatch):
    from identifyfibers_engine import binary_contacts

    def forbidden(*args):
        pytest.fail("Changing the grayscale path or the ridge hysteresis")

    monkeypatch.setattr(binary_contacts, 'resolve_diagonals', forbidden)
    a, b = _pair('parallel')
    image = (a | b).astype(np.float32)
    for cfg in (CFG, volume.Settings3D(.24, .6, 0., ridge_hysteresis=True)):
        volume.analyze_volume(image, PITCH, cfg)
