"""Physical evidence, masks and terminal ownership in severe 3D attenuation."""
import numpy as np
import pytest
from identifyfibers_engine.volume_profile import _cylinder, cylindrical_support, _preserved
from audits.synthetic import stress


@pytest.mark.parametrize("design", [0, 3, 7])
def test_weak_rotated_segment_uses_actual_supported_voxels(monkeypatch, design):
    orientations = tuple(
        (15*i, (1., 1.5, 2., 2.5)[i % 4], (5., 6., 7.)[i % 3],
         (16., 20., 24.)[(i//4) % 3], (8., 12.)[(i//2) % 2])
        for i in range(12)
    )
    idx = len(stress.DESIGNS)+design
    monkeypatch.setattr(stress, 'DESIGNS', stress.DESIGNS+orientations)
    a, pitch, refs, _ = stress.generate(3, idx, 'curve_05')
    out = stress.analyze_volume(a, pitch, stress.VOLUME)
    assert len(out.fibers) == 1
    f = out.fibers[0]
    assert stress.evaluate(refs, [f['path']*pitch])['paired'] == 1
    assert np.all(out.enhanced[tuple(f['path'].T)] > 0)
    assert np.all(out.labels[tuple(f['path'].T)] > 0)
    assert np.isclose(f['IntensityIntegrated'], a[out.labels > 0].sum(dtype=float))
    # A true masked break through the middle must not be crossed.
    axis = np.argmax(np.abs(f['path'][-1]-f['path'][0])*pitch)
    roi = np.ones_like(a, bool)
    np.moveaxis(roi, axis, 0)[a.shape[axis]//2] = False
    cropped = stress.analyze_volume(a, pitch, stress.VOLUME, mask=roi)
    assert not cropped.labels[~roi].any()
    assert not stress.evaluate(refs, [q['path']*pitch for q in cropped.fibers])['paired']


def test_oriented_bounds_retain_exact_discrete_weights_and_scale():
    spacing = np.array([2.5, 1., 1.])
    direction = np.array([2., -1., 2.])/3
    center = np.array([11.3, 7.2, 8.4])
    shape = (12, 15, 16)
    offsets = np.indices(shape).reshape(3, -1).T*spacing - center
    axial = offsets @ direction
    normal2 = np.sum(offsets**2, axis=1)-axial**2
    exact = np.exp(-normal2/4)
    exact[(normal2 > 16.) | (np.abs(axial) > 3.)] = 0.
    for scale in (1., 3.):
        block, w = _cylinder(center*scale, direction, 3.*scale, 4.*scale,
                             2.*scale**2, spacing*scale, shape)
        actual = np.zeros(shape)
        actual[block] = w
        assert np.allclose(actual.ravel(), exact)


def test_centerline_clipping_and_physical_scale():
    spacing = np.array([2.5, 1., 1.])
    z, y, x = np.indices((11, 19, 35))
    path = np.column_stack([np.full(25, 5), np.full(25, 9), np.arange(5, 30)])
    test = np.abs(path[:, 2]-17) <= 3
    contrast = np.exp(-((z-5)**2*spacing[0]**2 + (y-9)**2)/4)
    valid = np.ones_like(contrast, bool)

    def passes():
        return cylindrical_support(path, test, spacing, contrast, valid, 1.,
                                   z.size, stress.VOLUME, 8.)

    assert passes()
    valid[:, :, 13:22] = False
    assert not passes()
    valid[:] = True
    contrast.fill(0.)
    contrast[5, 9, 17] = 1e8
    assert not passes()


def test_keep_prior_order_and_identity():
    current = np.column_stack([np.ones(12), np.zeros(12), np.arange(12)])
    spacing = np.array([2.5, 1., 1.])
    assert _preserved(current, current[:6], spacing)
    assert _preserved(current, current[10:0:-1] + [0, 0, 1], spacing)
    assert not _preserved(current, current[2:8], spacing)
    assert not _preserved(current, current[[0, 3, 2, 4, 5]], spacing)
    assert not _preserved(current, current[:6] + [1, 0, 0], spacing)
