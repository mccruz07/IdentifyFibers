"""Continuity and dark-valley controls for a fading volume in physical units."""
import numpy as np
import pytest

from identifyfibers_engine.volume import analyze_volume
from identifyfibers_engine.volume_fade import (
    _extended, allowed_turns, pooled_support, unresolved_notch,
)
from audits.synthetic import stress


@pytest.mark.parametrize("design", range(4))
def test_dim_segment_is_traced_in_original_supported_voxels(design):
    a, pitch, refs, _ = stress.generate(3, design, 'curve_05')
    out = analyze_volume(a, pitch, stress.VOLUME)
    paths = [f["path"] for f in out.fibers]
    assert stress.evaluate(refs, [p*pitch for p in paths])["paired"] == 1
    assert len(paths) == 1
    assert (out.enhanced[tuple(paths[0].T)] > 0).all()
    assert (out.labels[tuple(paths[0].T)] > 0).all()
    assert out.fibers[0]["IntensityIntegrated"] == a[out.labels > 0].sum(dtype=float)
    assert out.fibers[0]["Volume_um3"] == np.count_nonzero(out.labels) * np.prod(pitch)


@pytest.mark.parametrize("gap", [4., 5., 6., 7.])
def test_blurred_dark_gap_is_not_a_dim_continuation(gap, monkeypatch):
    design = stress.DESIGNS[0]
    monkeypatch.setattr(stress, "DESIGNS", (design[:-1] + (gap,),))
    a, pitch, refs, _ = stress.generate(3, 0, 'gap')
    out = analyze_volume(a, pitch, stress.VOLUME)
    metrics = stress.evaluate(refs, [f['path']*pitch for f in out.fibers], gap=True)
    assert not metrics["gap_link"]
    assert metrics["paired"] == 2


def test_invalid_plane_cannot_be_reconstructed():
    a, pitch, refs, _ = stress.generate(3, 0, "curve_05")
    mask = np.ones_like(a, bool)
    mask[:, :, a.shape[2]//2] = False
    a[~mask] = np.nan
    out = analyze_volume(a, pitch, stress.VOLUME, mask=mask)
    assert not np.any(out.labels[~mask])
    assert not stress.evaluate(refs, [f["path"]*pitch for f in out.fibers])["paired"]


def test_clipped_pool_cannot_invent_support_from_two_bright_points():
    domain = np.ones((19, 25, 33), bool)
    contrast = np.zeros(domain.shape, float)
    contrast[9, 12, [13, 19]] = 1e6
    assert not pooled_support(contrast, domain, 1., np.array([2., 1., 1.]),
                              stress.VOLUME, domain.size).any()


def test_deflection_is_calibrated_and_sharp_corner_still_rejected():
    path = np.zeros((61,3), int)
    path[:31,1] = np.arange(31)
    path[31:,1] = 30
    path[31:,2] = np.arange(1,31)
    t = np.arange(len(path))
    mask = np.abs(t - 30) <= 3
    step = np.array([2.,1.,1.])
    assert not allowed_turns(path, path*step, step, mask, 8., 35.)
    assert not _extended(path, mask, step, 8.)
    assert _extended(path, ~mask, step, 8.)


def test_width_rule_scales_with_voxel_pitch():
    profile = np.ones(41)
    profile[18:23] = .15
    coords = np.column_stack([np.zeros(41),np.zeros(41),np.arange(41)])
    assert unresolved_notch(profile, coords, profile<1, 8.)
    assert unresolved_notch(profile, 3*coords, profile<1, 24.)
    profile[12:29] = .15
    assert not unresolved_notch(profile, coords, profile<1, 8.)
