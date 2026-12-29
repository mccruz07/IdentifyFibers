"""Conservation and directional partitioning without deletion or merging."""
from types import SimpleNamespace
import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine.geometry import centerline_direction_tensor, partition_regions
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from test_geometry import a_fixture


def fibers_from_markers(markers):
    # In this synthetic A each marker is monotonic along rows, except the
    # horizontal bar, which is monotonic along columns. Lexicographic order
    # therefore follows each path here (not a general path reconstruction).
    return [SimpleNamespace(coordinates=np.argwhere(markers==n)) for n in (1,2,3)]


def test_direction_tensor_is_axial_and_bounded():
    y=np.arange(5,35);p=np.column_stack((y,np.full_like(y,20)))
    first=centerline_direction_tensor([SimpleNamespace(coordinates=p)],(40,40))
    reverse=centerline_direction_tensor([SimpleNamespace(coordinates=p[::-1])],(40,40))
    for a,b in zip(first,reverse): assert np.allclose(a,b)
    assert np.allclose(first[0],1) and np.allclose(first[1],0) and np.allclose(first[2],0)
    assert all(np.isfinite(a).all() for a in first)


def test_equal_orthogonal_crossing_does_not_prefer_last_fiber():
    p=np.column_stack((np.arange(5,36),np.full(31,20)))
    fibers=[SimpleNamespace(coordinates=p),SimpleNamespace(coordinates=p[:,::-1])]
    a=centerline_direction_tensor(fibers,(41,41))
    b=centerline_direction_tensor(fibers[::-1],(41,41))
    assert all(np.allclose(x,y) for x,y in zip(a,b))
    assert abs(a[0][20,20])+abs(a[1][20,20])+abs(a[2][20,20]) < 1e-10


def test_a_reassignment_conserves_every_pixel_and_does_not_merge():
    mask,markers,image=a_fixture()
    tensor=centerline_direction_tensor(fibers_from_markers(markers),mask.shape)
    old=partition_regions(mask,markers,image)
    new=partition_regions(mask,markers,image,tensor,1.)
    assert np.array_equal(old>0,new>0) and np.array_equal(new>0,mask)
    assert np.array_equal(new[markers>0],markers[markers>0])
    assert set(np.unique(new))=={0,1,2,3}
    assert np.any(old!=new)
    assert np.isclose(sum(image[new==n].sum() for n in (1,2,3)),image[mask].sum())
    for n in (1,2,3):
        components,count=ndi.label(new==n,np.ones((3,3)))
        for c in range(1,count+1): assert np.any((components==c)&(markers==n))
    assert np.array_equal(partition_regions(mask,markers,image,tensor,0),old)


def test_guidance_preserves_tracing_and_total_signal_integration():
    y,x=np.indices((90,90))
    mask=(((abs(x-45)<5)&(y>5)&(y<85))|((abs(y-45)<5)&(x>5)&(x<85)))
    image=mask*(.3+.7*x/90)
    settings=dict(tracing_method='fire2d',closing_radius=0,minimum_length=8,minimum_area=1)
    old=analyze_fibers(image,segmentation_mask=mask,settings=FiberSettings(**settings,boundary_direction_weight=0))
    new=analyze_fibers(image,segmentation_mask=mask,settings=FiberSettings(**settings,boundary_direction_weight=1))
    assert len(old.fibers)==len(new.fibers)==2
    assert np.array_equal(old.label_image>0,new.label_image>0)
    assert old.coverage_percent==new.coverage_percent
    for a,b in zip(old.fibers,new.fibers):
        assert np.array_equal(a.coordinates,b.coordinates)
        assert a.centerline_length==b.centerline_length
        pixels=image[new.label_image==b.number]
        assert np.isclose(b.intensity_integrated,pixels.sum())
        assert np.isclose(b.intensity_mean,pixels.mean())
    assert np.isclose(sum(f.intensity_integrated for f in old.fibers),sum(f.intensity_integrated for f in new.fibers))


@pytest.mark.parametrize('weight',[-1,float('nan'),float('inf')])
def test_invalid_guidance(weight):
    with pytest.raises(ValueError): FiberSettings(boundary_direction_weight=weight).validate()
    with pytest.raises(ValueError): partition_regions(np.ones((2,2),bool),np.ones((2,2),int),np.ones((2,2)),direction_weight=weight)


def test_tensor_with_no_paths_has_no_directional_preference():
    assert all(not x.any() for x in centerline_direction_tensor([], (10,10)))
