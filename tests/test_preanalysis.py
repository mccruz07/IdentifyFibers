"""Shared survey contract on grayscale images, masks, units and fallback."""
from dataclasses import asdict

import numpy as np
import pytest

from identifyfibers_engine import auto_planar, auto_volume
from identifyfibers_engine.core import FiberSettings
from identifyfibers_engine.preanalysis import (
    WidthSurvey, proposed_settings, survey_widths, unsuitable_fallback,
)
from identifyfibers_engine.volume import Settings3D


@pytest.mark.parametrize("n,paired,expected", [(0,0,False), (2,0,False), (3,0,True), (5,4,True), (5,5,False), (5,6,False)])
def test_complete_profiles_must_outnumber_double_peaks(n, paired, expected, monkeypatch):
    def collect(image, mask):
        return dict(widths=np.arange(n)+.5, paired=paired)
    monkeypatch.setattr(auto_planar, "measure_planar", collect)
    s = survey_widths(np.ones((5, 6)))
    assert s.count == n and s.paired == paired and s.supported == expected
    if n:
        assert s.median == pytest.approx(.5*n)
    if n and paired >= n:
        assert "Double" in s.reason


@pytest.mark.parametrize("dim", [2, 3])
@pytest.mark.parametrize("axis", [0, 1, -1])
def test_parent_interface_at_chunk_boundary_and_input_mask(dim, axis, monkeypatch):
    shape = (35,)*dim
    im = np.ones(shape, float)
    im.flat[0] = np.inf
    im.flat[-1] = np.nan
    mask = np.ones(shape, bool)
    mask.flat[99] = False
    idx = np.indices(shape)[axis]
    parents = np.where(idx < 16, 4, 8000000)
    parents.flat[1] = 0
    want = np.isfinite(im) & mask & (parents > 0) & (idx != 15) & (idx != 16)
    def check(image, valid, *args):
        np.testing.assert_array_equal(valid, want)
        return {"widths":np.empty(0)}
    monkeypatch.setattr(auto_planar, "measure_planar", check)
    monkeypatch.setattr(auto_volume, "measure_volume", check)
    s = survey_widths(im, mask, parents, (1,1,1) if dim == 3 else None)
    assert not s.supported
    assert np.count_nonzero(~mask) == 1 and np.count_nonzero(parents == 0) == 1


@pytest.mark.parametrize("pitch", [None, 1., [1,1], [1,0,1], [1,np.nan,1], [1,np.inf,1], [1,-1,1]])
def test_no_guessed_um_from_bad_pitch(pitch):
    with pytest.raises(ValueError, match="intervals"):
        survey_widths(np.zeros((3,4,4)), spacing=pitch)
    with pytest.raises(ValueError, match="intervals"):
        proposed_settings(WidthSurvey(5,.5,1.,2.), Settings3D(), pitch)


@pytest.mark.parametrize("bad_shape", [(4,), (1,2,3,4)])
def test_require_plane_or_volume(bad_shape):
    with pytest.raises(ValueError, match="grayscale"):
        survey_widths(np.ones(bad_shape))


def test_sources_are_not_interchangeable():
    plane = np.ones((5, 5))
    with pytest.raises(ValueError, match="pixels"):
        survey_widths(plane, spacing=(1,1,1))
    with pytest.raises(ValueError, match="planes"):
        survey_widths(plane[None], spacing=(1,1,1))
    with pytest.raises(ValueError, match="mask"):
        survey_widths(plane, mask=np.zeros((1,5),bool))
    for bad in (np.ones((5,5), float), -np.ones((5,5), int), np.ones((5,1),int)):
        with pytest.raises(ValueError, match="parent"):
            survey_widths(plane, parents=bad)
    with pytest.raises(TypeError):
        proposed_settings(WidthSurvey(3,1.,2.,3.), object())


@pytest.mark.parametrize("mode", ["oriented tracks", "coherence hysteresis",
    "ridge hysteresis","ridge + transverse support","ridge + contact check",
    "directional hysteresis","otsu","li","manual","percentile"])
def test_non_width_controls_do_not_change(mode):
    cfg = FiberSettings(tracing_method="fire2d", min_width=8, max_width=12, num_scales=7,
                        threshold_method=mode, threshold_correction=.912, minimum_length=42.5,
                        threshold_value=.76, threshold_percentile=82., crossing_max_angle=21.)
    before = asdict(cfg)
    for s in (WidthSurvey(9,2.,3.,6.), WidthSurvey(2,2.,3.,6.,"low")):
        changed = proposed_settings(s, cfg)
        assert cfg is not changed and asdict(cfg) == before
        assert {k for k,v in asdict(changed).items() if v != before[k]} <= {
            "min_width", "max_width", "num_scales"}
        if not s.supported:
            assert (changed.min_width, changed.max_width, changed.num_scales) == (1, 8, 4)
        elif mode in ("coherence hysteresis", "oriented tracks"):
            assert changed.min_width * changed.max_width == pytest.approx(s.median**2)
        changed.validate()


@pytest.mark.parametrize("stats,limits", [((.6,1.,1.9),(.5,2.)), ((.3,.4,.5),(.3,2.)),
        ((1.8,2.1,2.4),(.5,2.4)), ((2.1,3.,4.),(1.5,6.)),
        ((.08,.2,.4),(.15,.4))])
def test_volume_range_brackets_supported_profiles(stats, limits):
    cfg = Settings3D(width_min=1., width_max=7., min_length=12.345)
    updated = proposed_settings(WidthSurvey(5,*stats), cfg, (3.,.1,.15))
    assert (updated.width_min, updated.width_max) == pytest.approx(limits)
    assert updated.min_length == 12.345
    assert cfg.width_min == 1. and cfg.width_max == 7.


def test_empty_region_resets_display_and_checks_physical_applicability():
    m = {"widths":np.array([8.])}
    empty = np.full((3,18,19),np.nan)
    s = survey_widths(empty,spacing=(.1,.1,.1),samples=m)
    assert not s.supported and s.reason == "Empty analysis region"
    assert not len(m["widths"]) and m["points"].shape == (0,3)
    assert not unsuitable_fallback(s, (.4,.3,.1), empty.shape)
    assert unsuitable_fallback(s, (.1,.004,.002), empty.shape)
    assert unsuitable_fallback(s, (2.,3.,4.), empty.shape)
