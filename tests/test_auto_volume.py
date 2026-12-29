"""Checks on acquired XY half-height profiles in physical Z,Y,X coordinates."""
from pathlib import Path

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import auto_volume as av


SHAPE = (21, 49, 69)
PITCH = (.8, .25, .25)


def _analytic(axis, pitch=PITCH, width=1.13, kind="tube"):
    """Analytic Gaussian about an infinite line, a point, or a plane."""
    direction = axis / np.linalg.norm(axis)
    coords = [(a - (n-1)/2) * d
              for a, n, d in zip(np.ogrid[:21, :49, :69], SHAPE, pitch)]
    projection = sum(c*t for c, t in zip(coords, direction))
    radius2 = sum(c*c for c in coords)
    if kind == "tube":
        radius2 = np.maximum(radius2 - projection**2, 0.)
    if kind == "sheet":
        radius2 = projection**2
    return np.exp((-4*np.log(2) / width**2) * radius2)


def _read(data, spacing=PITCH, valid=None):
    if valid is None:
        valid = np.ones(data.shape, bool)
    return av.measure_volume(data, valid, spacing)


def _no_support(result):
    assert result["widths"].shape == (0,)
    assert result["points"].shape == (0, 3)
    assert result["reason"]


@pytest.mark.parametrize("pitch", [PITCH, (.25, .25, .25), (.8, .25, .15)])
@pytest.mark.parametrize("axis", [(0, 0, 1), (0, 1, 0), (1, 0, 0),
                                  (1, 1, 1), (.45, .75, .33)])
def test_known_gaussian_in_different_physical_directions(pitch, axis):
    data = _analytic(axis, pitch)
    data += np.random.default_rng(331).normal(scale=.01, size=SHAPE)
    result = _read(data, pitch)
    widths = result["widths"]
    assert not result["reason"] and len(widths) >= 3
    assert result["points"].shape == (len(widths), 3)
    assert np.all(data[tuple(result["points"].T)] > 0)
    assert abs(np.median(widths) - 1.13) < min(pitch[1:]) / 2


def test_scale_covariance_and_independence_from_memory_layout():
    data = _analytic((1, 1, 1))
    valid = np.ones(SHAPE, bool)
    data.flags.writeable = valid.flags.writeable = False
    a = _read(data, PITCH, valid)
    b = _read(np.asfortranarray(data), np.multiply(2, PITCH), valid)
    assert len(a["widths"]) >= 3
    np.testing.assert_array_equal(a["points"], b["points"])
    np.testing.assert_allclose(2*a["widths"], b["widths"], rtol=1e-12)


@pytest.mark.parametrize("width", [2, 3, 5, 8])
def test_exact_rectangular_width_under_changes_in_intensity_and_z_pitch(width):
    data = np.zeros(SHAPE, dtype=np.uint16)
    data[10, 22:22+width, :] = 1
    for scale, offset, dz in [(1, 0, .8), (2048, 1024, 3.)]:
        result = _read(scale*data + offset, (dz, .25, .25))
        assert len(result["widths"]) >= 3
        np.testing.assert_allclose(result["widths"], width * .25)


def test_unobserved_flanks_are_never_treated_as_a_dark_edge():
    data = np.zeros(SHAPE)
    data[10, 22:27, :] = 1.
    valid = np.ones(SHAPE, bool)
    valid[:, 27:, :] = False
    _no_support(_read(data, valid=valid))
    data[:, 27:, :] = np.nan
    _no_support(_read(data))


def test_poisoning_outside_a_mask_has_no_influence():
    data = _analytic((1, 0, 0))
    valid = np.ones(SHAPE, bool)
    valid[:, :, :17] = False
    a = _read(data, valid=valid)
    assert len(a["widths"]) >= 3
    for poison in (1e6, np.nan, np.inf):
        data[~valid] = poison
        b = _read(data, valid=valid)
        for key in ("points", "widths"):
            np.testing.assert_array_equal(a[key], b[key])
        assert valid[tuple(b["points"].T)].all()


@pytest.mark.parametrize("kind", ["spot", "sheet"])
def test_no_width_for_a_blob_or_a_sheet(kind):
    _no_support(_read(_analytic((.45, .75, .33), kind=kind)))


@pytest.mark.parametrize("signal", ["flat", "noise", "smooth noise", "shot noise",
                                    "one pixel", "hot pixels", "empty mask", "one slice"])
def test_no_manufactured_measurements(signal):
    data = np.zeros(SHAPE)
    rng = np.random.default_rng(304)
    valid = np.ones(SHAPE, bool)
    if signal == "flat":
        data.fill(.7)
    if signal == "noise":
        data = rng.normal(size=SHAPE)
    if signal == "smooth noise":
        data = ndi.gaussian_filter(rng.normal(size=SHAPE), .9)
    if signal == "shot noise":
        data = rng.poisson(.1, size=SHAPE)
    if signal == "one pixel":
        data[10, 23, :] = 1.
    if signal == "hot pixels":
        data[::5, ::7, ::9] = 1.
    if signal == "empty mask":
        valid.fill(False)
        data = _analytic((1, 0, 0))
    if signal == "one slice":
        data = _analytic((0, 0, 1))[10:11]
        valid = valid[:1]
    _no_support(_read(data, valid=valid))


def test_profile_work_is_bounded_before_extracting_any_3d_cores(monkeypatch):
    data = _analytic((0, 0, 1))
    monkeypatch.setattr(av, "_PROFILE_BUDGET", 9)
    result = _read(data)
    assert result["candidates"] == 9
    assert len(result["widths"]) <= 9


def test_demo_has_the_expected_gaussian_spread():
    import tifffile
    source = Path(__file__).resolve().parents[1] / "demo" / "fiber_phantom.ome.tif"
    result = _read(tifffile.imread(source))
    expected = .48 * np.sqrt(8 * np.log(2))  # demo/build_demo.py Gaussian sigma
    assert len(result["widths"]) >= 3
    assert abs(np.median(result["widths"]) - expected) < PITCH[1]/2


@pytest.mark.parametrize("spacing", [(1., 1.), (1., 0., 1.), (-1., 1., 1.),
                                     (np.nan, 1., 1.), (1., np.inf, 1.)])
def test_invalid_calibration(spacing):
    with pytest.raises(ValueError, match="voxel"):
        _read(np.zeros(SHAPE), spacing)


def test_mask_and_volume_must_share_a_grid():
    with pytest.raises(ValueError, match="mask"):
        _read(np.zeros(SHAPE), valid=np.ones(SHAPE[1:], bool))
    with pytest.raises(ValueError, match="Z,Y,X"):
        _read(np.zeros(SHAPE[1:]))


@pytest.mark.parametrize("side", [4, 7, 28, 65])
def test_seed_windows_never_truncate_an_acquired_edge(side):
    for n in range(1, 400):
        spans = av._intervals(n, side)
        assert spans[0][0] == 0 and spans[-1][-1] == n
        assert all(0 < high-low <= side for low, high in spans)
        assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
        assert [(n-hi, n-lo) for lo, hi in reversed(spans)] == list(spans)


@pytest.mark.parametrize("axis", [(0.35, 1, .2), (1, 0, 1), (.7, .8, .55)])
def test_resolved_noisy_profiles_follow_reflections(axis):
    data = _analytic(axis, PITCH)
    data += np.random.default_rng(3818).normal(scale=.005, size=SHAPE)
    reference = np.sort(_read(data)["widths"])
    assert len(reference) >= 3
    for view in (data[::-1], data[:, ::-1], data[:, :, ::-1], data.swapaxes(1, 2)):
        actual = np.sort(_read(view)["widths"])
        np.testing.assert_allclose(actual, reference, atol=1e-10, rtol=1e-10)


def test_axial_profile_square_grid_requires_both_chords():
    # An elliptical, vertical tube has no unique in-plane normal.
    y, x = np.ogrid[-25:26,-25:26]
    image = np.exp(-4*np.log(2)*((x/10.)**2+(y/6.)**2))[None]
    valid = np.ones(image.shape, bool)
    site = np.array([0,25,25])
    tangent = np.array([1.,0.,0.])
    spacing = np.array([.8,.25,.25])
    for view, allowed in [(image,valid),(image.swapaxes(1,2),valid.swapaxes(1,2))]:
        assert av._measure(view,allowed,site,spacing,tangent,.5,6.) == pytest.approx(.25*np.sqrt(60))
    valid[0,25,27]=False
    assert av._measure(image,valid,site,spacing,tangent,.5,6.) is None
    assert av._measure(image.swapaxes(1,2),valid.swapaxes(1,2),site,spacing,tangent,.5,6.) is None


def test_large_plane_baseline_uses_opposite_pairs_and_ignores_masked_values():
    rng=np.random.default_rng(47)
    a=rng.normal(size=(377,409))
    valid=rng.random(a.shape)>.25
    a[~valid]=np.inf
    standard=av._floor(a,valid,3.)
    for view,mask in ((a[::-1],valid[::-1]), (a[:,::-1],valid[:,::-1]), (a.T,valid.T)):
        assert standard==av._floor(view,mask,3.)


@pytest.mark.parametrize("mirror", [0,1,2])
def test_more_seeds_than_budget_are_not_selected_by_memory_order(mirror, monkeypatch):
    rng=np.random.default_rng(711)
    data=rng.uniform(size=(6,57,65))
    for i,(z,y,x) in enumerate(np.ndindex(6,7,8)):
        v=10.+i
        data[z,3+y*8,3+x*8:5+x*8]=[v, v-1]
    valid=np.ones(data.shape,bool)
    assert len(av._seeds(data,valid))>100
    monkeypatch.setattr(av, "_PROFILE_BUDGET", 37)
    first=av._seeds(data,valid)
    other=av._seeds(np.flip(data,mirror),valid)
    assert len(first)==len(other)==37
    def reflect(point):
        q=list(point)
        q[mirror]=data.shape[mirror]-1-q[mirror]
        return tuple(q)
    assert first==[(reflect(p),v,b) for p,v,b in other]
