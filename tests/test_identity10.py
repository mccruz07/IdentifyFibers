"""Whole-junction identity. These phantoms specify the terminal assignment."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line

from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.identity10 import refine


def _fixture(configuration):
    y, x = np.indices((101, 101)) - 50
    a = np.exp(-.5 * (y / 1.7)**2)
    b = .65 * np.exp(-.5 * (x / 1.7)**2)
    image = (a + b).astype(np.float32)
    mask = (a > .15) | (b > .15)
    h = np.column_stack(line(50, 6, 50, 94))
    v = np.column_stack(line(6, 50, 94, 50))
    traces = {
        'four': [h[:42], h[47:], v[:42], v[47:]],
        'three': [h, v[:42], v[47:]],
        'switched': [np.concatenate((h[:45], v[45:])), np.concatenate((v[:45], h[45:]))],
        'tee': [h, v[:42]],
        'correct': [h, v],
    }
    return image, mask, traces[configuration]


def _settings(**kwargs):
    return FiberSettings(tracing_method='fire2d', refine_junctions=True, **kwargs)


def _pairs(paths):
    return {frozenset((tuple(p[0]), tuple(p[-1]))) for p in paths}


@pytest.mark.parametrize('configuration', ['switched', 'three', 'four'])
@pytest.mark.parametrize('dark', [True, False])
@pytest.mark.parametrize('reverse', [False, True])
def test_four_exits_reassigned_together(configuration, dark, reverse):
    image, mask, paths = _fixture(configuration)
    original = paths[0]
    if reverse:
        paths = [p[::-1] for p in paths[::-1]]
        original = paths[-1]
    if dark:
        image = (65535 * (1 - image / 2)).astype(np.uint16)
    region = np.ones_like(mask)
    cfg = _settings(polarity='dark' if dark else 'bright')
    untouched = [p.copy() for p in paths]
    saved_mask = mask.copy()
    result = refine(paths, mask, region, image, cfg)
    assert len(result) == 2
    assert _pairs(result) == _pairs(_fixture('correct')[2])
    if configuration == 'three':
        assert any(p is original for p in result)
    for p in result:
        assert np.all(mask[tuple(p.T)])
        assert np.all(np.max(np.abs(np.diff(p, axis=0)), axis=1) == 1)
    np.testing.assert_array_equal(mask, saved_mask)
    for p, old in zip(paths, untouched):
        np.testing.assert_array_equal(p, old)
    assert refine(result, mask, region, image, cfg) is result


@pytest.mark.parametrize('reason', [
    'correct', 'tee', 'parallel', 'masked', 'nonfinite', 'hole', 'dark_cut',
    'interrupted', 'uniform', 'extra', 'disabled', 'reportable', 'insufficient',
])
def test_abstention_preserves_original_arrays(reason):
    image, mask, paths = _fixture(reason if reason in ('correct', 'tee') else 'four')
    region = np.ones_like(mask)
    cfg = _settings()
    if reason == 'parallel':
        # One merged envelope, two distinct, parallel tracks.
        y = np.indices(mask.shape)[0]
        mask = abs(y - 50) <= 5
        image = np.exp(-.5 * ((y - 48)/1.5)**2) + np.exp(-.5 * ((y - 52)/1.5)**2)
        paths = [np.column_stack(line(k, 6, k, 94)) for k in (48, 52)]
    elif reason == 'masked':
        region[50, 50] = False
    elif reason == 'nonfinite':
        image[50, 50] = np.nan
    elif reason == 'hole':
        mask[50, 50] = False  # Still 8-connected, but the connector is forbidden.
    elif reason == 'dark_cut':
        image[50, 50] = 0
    elif reason == 'interrupted':
        # A bright through-going track hides two separated tips in the mask.
        y, x = np.indices(mask.shape) - 50
        distance = np.hypot(x, np.maximum(7 - abs(y), 0))
        image = np.exp(-.5 * (y / 1.7)**2) + .65 * np.exp(-.5 * (distance / 1.7)**2)
    elif reason == 'uniform':
        image.fill(1.)
    elif reason == 'extra':
        paths.append(np.column_stack(line(49, 42, 49, 58)))
    elif reason == 'disabled':
        cfg = replace(cfg, reconstruct_crossings=False)
    elif reason == 'reportable':
        cfg = replace(cfg, minimum_length=1.)
        paths.append(np.column_stack(line(50, 49, 50, 51)))
    elif reason == 'insufficient':
        cfg = replace(cfg, tangent_points=50)
    assert refine(paths, mask, region, image, cfg) is paths


def test_disjoint_component_preserved_with_reused_labels():
    image, mask, paths = _fixture('switched')
    other = np.column_stack(line(10, 6, 10, 30))
    mask[tuple(other.T)] = True
    paths.append(other)
    region = np.ones_like(mask)
    labels = ndi.label(mask, np.ones((3, 3)))[0]
    out = refine(paths, mask, region, image, _settings(), components=labels)
    assert len(out) == 3 and out[2] is other
    assert _pairs(out[:2]) == _pairs(_fixture('correct')[2])


def test_additive_crossing_through_grayscale_engine():
    y, x = np.indices((129, 129)) - 64
    image = np.zeros_like(y, dtype=float)
    for th, amplitude in zip(np.deg2rad([-15., 15.]), (1., .7)):
        cross = y * np.cos(th) - x * np.sin(th)
        along = y * np.sin(th) + x * np.cos(th)
        image += (amplitude * np.exp(-.5 * (cross / 1.75)**2)
                  * np.exp(-.5 * (np.maximum(0., abs(along) - .36*129) / 1.75)**2))
    image = image.astype(np.float32)
    cfg = _settings(threshold_method='coherence hysteresis')
    before = analyze_fibers(image, settings=replace(cfg, refine_junctions=False))
    result = analyze_fibers(image, settings=cfg)
    np.testing.assert_array_equal(before.binary_mask, result.binary_mask)
    assert len(result.fibers) == 2
    signs = set()
    for fiber in result.fibers:
        v = fiber.coordinates[[0, -1]] - 64
        assert np.all(np.prod(v, axis=0) < 0)
        signs.add(np.sign(np.prod(v[0])))
    assert signs == {-1, 1}
    if len(before.fibers) != 2:
        assert any(f.junction_refined for f in result.fibers)
