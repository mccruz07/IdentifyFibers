"""Rough borders, changing width, close curvature and repeated crossings."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine.fire2d import trace_network


@pytest.mark.parametrize('kind', ['width_variation','rough_edges','thin_curve','tight_curve','grid'])
def test_irregular_network_continuity(kind):
    y, x = np.indices((221, 221))
    center = 110 + 25*np.sin((x-110)/40)
    radius = 3 + 5*(1+np.sin(x/23))/2
    domain = (x > 10) & (x < 211)
    if kind == 'width_variation':
        mask = (abs(y-center) < radius) & domain
    elif kind == 'rough_edges':
        noise = ndi.gaussian_filter1d(np.random.default_rng(42).normal(size=221), 1)
        mask = (abs(y-center) < 6+noise[x]) & domain
    elif kind == 'thin_curve':
        mask = (abs(y-center) < 1) & domain
    elif kind == 'tight_curve':
        mask = (abs(np.hypot(y-110,x-110)-16) < 2) & (x > 100)
    else:
        mask = ((np.any(abs(y[...,None]-[60,110,160]) < 3,axis=2) & domain) |
                (np.any(abs(x[...,None]-[60,110,160]) < 3,axis=2) & (y > 10) & (y < 211)))
    paths, _, _ = trace_network(mask)
    paths = [p for p in paths if np.linalg.norm(np.diff(p,axis=0),axis=1).sum() >= 8]
    assert len(paths) == (6 if kind == 'grid' else 1)
    for p in paths:
        assert mask[p[:,0],p[:,1]].all()
        assert np.all(np.max(np.abs(np.diff(p,axis=0)),axis=1) == 1)
    if kind == 'grid':
        assert sum(np.ptp(p[:,0]) > 190 and np.ptp(p[:,1]) < 6 for p in paths) == 3
        assert sum(np.ptp(p[:,1]) > 190 and np.ptp(p[:,0]) < 6 for p in paths) == 3
    elif kind == 'tight_curve':
        assert np.ptp(paths[0][:,0]) >= 30
    else:
        assert np.ptp(paths[0][:,1]) >= 190
