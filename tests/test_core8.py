"""Check planar distance, shape and intensity against the reference operations."""
from types import SimpleNamespace
import numpy as np
from scipy import ndimage as ndi
from skimage import measure
import pytest
from identifyfibers_engine import core


@pytest.mark.parametrize("fraction", [0., .02, .21, .5, 1.])
@pytest.mark.parametrize("shape", [(1, 5000), (53, 71), (128, 227), (256, 256)])
def test_distance_is_exact_at_edges_and_in_sparse_and_dense_objects(shape, fraction):
    mask = np.random.default_rng(97).random(shape) < fraction
    mask[:14, :26] = True
    mask[-15:, -34:] = True
    for view in (mask, mask.T, mask[:, ::-1]):
        old = view.copy()
        expected = ndi.distance_transform_edt(np.pad(view, 1))[1:-1, 1:-1]
        assert core._inside_distance(view).tobytes() == expected.tobytes()
        assert np.array_equal(view, old)


@pytest.mark.parametrize("width", [1, 3, 7, 15, 23, 27, 50])
def test_round_fiber_with_off_axis_nearest_background_and_large_radius(width):
    y, x = np.ogrid[:257, :201]
    mask = (y - 116)**2 + (x - 98)**2 <= width**2
    mask[0, :] = True
    assert core._inside_distance(mask).tobytes() == (
        ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1].tobytes())


@pytest.mark.parametrize("origin", [(0, 0), (1, 779)])
@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.uint16, np.int16, bool])
def test_fast_measures_match_regionprops_including_crops_and_islands(dtype, origin):
    rng = np.random.default_rng(723)
    labels = np.zeros((160, 180),np.int32)
    labels[7:35, 10:137] = 1
    labels[11:44, 80:109] = 2
    labels[20:158, 104:113] = 3
    labels[13, 15] = 4
    labels[155:160, 0:160] = 5
    labels[rng.uniform(size=labels.shape) > .95] = 6
    labels[2, 10] = 7
    data = (rng.uniform(size=labels.shape)*4000).astype(dtype)[:, ::-1]
    sums = np.bincount(labels.ravel(),weights=data.ravel())
    touch = np.arange(len(sums))%2
    objects = [SimpleNamespace(coordinates=np.array([[10,14]])) for i in range(len(sums))]
    core._region_statistics(labels, data, origin, objects, 1, touch, sums, .33)
    for prop in measure.regionprops(labels,intensity_image=data):
        obj=objects[prop.label]
        assert obj.length == float(prop.major_axis_length*.33)
        assert obj.intensity_mean == float(prop.mean_intensity)
        assert obj.intensity_maximum == float(prop.max_intensity)
        assert obj.intensity_integrated == float(sums[prop.label])
        np.testing.assert_array_equal((obj.center_y,obj.center_x),(prop.coords + origin).mean(axis=0))
        np.testing.assert_array_equal(obj.coordinates,np.array([[10,14]]) + origin)
        assert obj.touches_analysis_edge == touch[prop.label]


@pytest.mark.parametrize("side", [3, 5, 7, 9, 17])
def test_full_contrast_interior_and_clipped_edges(side):
    from identifyfibers_engine.directional import _full_contrast, _box_sum
    image = np.random.default_rng(521).normal(size=(3*side, 512))
    inner, outer = _box_sum(image, side), _box_sum(image, side*3)
    def counts(length):
        half = length//2
        rows, cols = np.indices(image.shape)
        return ((np.minimum(rows+half+1,image.shape[0])-np.maximum(0,rows-half)) *
                (np.minimum(cols+half+1,image.shape[1])-np.maximum(0,cols-half))).astype(float)
    n=counts(side)
    m=counts(3*side)-n
    outer -= inner
    expected=(inner/n-outer/m)/np.sqrt(1./n+1./m)
    got=_full_contrast(inner,outer,side)
    assert expected.tobytes()==got.tobytes()


@pytest.mark.parametrize("size", [.1, 1., 2.54])
def test_curve_steps_and_corners_are_unchanged(size):
    rng=np.random.default_rng(928)
    for n in (5, 19, 54, 512):
        p=rng.integers(-1,2,size=(n,2)).cumsum(axis=0)
        p[0]=p[1]
        v=np.diff(p.astype(float)*size,axis=0)
        n1,n2=np.linalg.norm(v[:-1],axis=1),np.linalg.norm(v[1:],axis=1)
        valid=(n1>0)&(n2>0)
        norm=n1[valid]*n2[valid]
        co=(v[:-1][valid]*v[1:][valid]).sum(axis=1)/norm
        values=np.arccos(np.clip(co,-1,1))/((n1[valid]+n2[valid])/2)
        expected=(float(values.mean()),float(values.max())) if values.size else (0.,0.)
        assert core._curvature(p, size)==expected
        assert core._path_length(p, size)==np.linalg.norm(np.diff(p.astype(float),axis=0),axis=1).sum()*size


def test_integer_foreground_masks_have_the_same_distance_as_boolean_masks():
    data = np.zeros((202, 143), dtype=np.uint8)
    data[::16, :] = 255
    data[8:14, 40:142] = 1
    assert np.array_equal(core._inside_distance(data),
                          ndi.distance_transform_edt(np.pad(data, 1))[1:-1, 1:-1])
