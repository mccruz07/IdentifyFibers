"""Counterexamples for longitudinal contact, rejected links and background noise."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from identifyfibers_engine.volume import _contrast_floor, analyze_volume
from audits.synthetic import stress


def test_reject_a_dim_bridge_before_it_consumes_both_measurable_arms():
    z,y,x = np.indices((15,39,109))
    profile = np.exp(-((z-7)**2+(y-18)**2)/(2*2.25**2))
    a = .3 + profile*((x>=6)&(x<=102))*np.where(abs(x-54)<=28,.1,1.)
    a += np.random.default_rng(0).normal(0,.07,x.shape)*(profile<.02)
    r = analyze_volume(np.maximum(0.,a), (1.,1.,1.), stress.VOLUME)
    assert len(r.fibers) == 2
    assert not np.any(r.labels[:,:,54])


def test_shorter_alternative_keeps_measurable_graph_path():
    z,y,x = np.indices((9,23,39))
    tube = ((z-4)**2+(y-11)**2 <= 1) & (x>=8) & (x<=24)
    a = ndi.gaussian_filter(tube.astype(float), .7)
    r = analyze_volume(a, (1.,1.,1.), stress.VOLUME)
    assert len(r.fibers) == 1
    assert r.fibers[0]['PathLength_um'] >= stress.VOLUME.min_length


def test_diagonal_contact_is_not_a_single_return_path(monkeypatch):
    design = (135., 1.5, 5., 24., 8.)
    monkeypatch.setattr(stress, 'DESIGNS', stress.DESIGNS+(design,)*10)
    a, pitch, refs, _ = stress.generate(3, 13, 'parallel')
    r = analyze_volume(a, pitch, stress.VOLUME)
    paths = [f['path'] * pitch for f in r.fibers]
    assert len(paths) == 2 and stress.evaluate(refs, paths)['paired'] == 2
    assert np.isclose(sum(f['IntensityIntegrated'] for f in r.fibers),
                      a[r.labels>0].sum(dtype=float))
    assert np.all(r.labels[r.centers] > 0)


@pytest.mark.parametrize("angle", (0,30,45,90,135))
def test_true_bright_hairpin_retains_both_arms(angle):
    radius = 4.
    u = np.linspace(0,np.pi,121)
    y = np.r_[np.full(90,-radius), -radius*np.cos(u), np.full(90,radius)]
    x = np.r_[np.linspace(-26,19,90), 19+radius*np.sin(u), np.linspace(19,-26,90)]
    step = 1.5
    z = step*np.sin(x/12)
    t = np.deg2rad(angle)
    pts = np.c_[z, y*np.cos(t)+x*np.sin(t), x*np.cos(t)-y*np.sin(t)]
    sp = np.array([step,1.,1.])
    coords = np.moveaxis(np.indices((13,85,85)),0,-1)
    dist = cKDTree(pts).query((coords-[6,42,42])*sp)[0]
    img = np.exp(-dist**2/(2*1.25**2))
    r = analyze_volume(img, sp, stress.VOLUME)
    assert len(r.fibers) == 1
    path = (r.fibers[0]['path'] - [6,42,42])*sp
    assert max(cKDTree(path).query(pts[[0,len(pts)//2,-1]])[0]) < radius
    assert r.fibers[0]['PathLength_um'] > 2*(26+19)


@pytest.mark.parametrize("sigma", (.75,1.,1.75,2.5))
def test_correlated_background_and_matched_emitter(sigma):
    image, pitch, refs, _ = stress.generate(3, 0, 'curve_full')
    field = np.random.default_rng(0).normal(size=image.shape)
    field = ndi.gaussian_filter(field,sigma)
    blank = .04*field/field.std()+.2
    assert not analyze_volume(blank, pitch, stress.VOLUME).fibers
    r = analyze_volume(blank + (image-.035), pitch, stress.VOLUME)
    assert stress.evaluate(refs, [f['path']*pitch for f in r.fibers])['paired'] == 1


def test_contrast_distribution_uses_inside_only_and_keeps_tied_estimate():
    inside = np.arange(100.) < 70
    values = np.arange(100.) - 35
    floor = _contrast_floor(values, inside, 1.)
    assert floor > 1.
    values[~inside] = np.nan
    assert _contrast_floor(values, inside, 1.) == floor
    assert _contrast_floor(2*values, inside, 2.) == pytest.approx(2*floor)
    values[inside] = 0.
    assert _contrast_floor(values, inside, 1.) == 1.


@pytest.mark.parametrize('design', range(4))
def test_diffuse_background_match_preserves_faint_signal_and_intensity(design):
    from audits.synthetic.texture import sample
    blank, pitch, _ = sample(4., 0., design)
    assert not analyze_volume(blank, pitch, stress.VOLUME).fibers
    signal, pitch, refs = sample(4., .12, design)
    result = analyze_volume(signal, pitch, stress.VOLUME)
    assert len(result.fibers) == 1
    assert stress.evaluate(refs, [result.fibers[0]['path']*pitch])['paired'] == 1
    assert result.fibers[0]['IntensityIntegrated'] == pytest.approx(
        signal[result.labels > 0].sum(dtype=float))
