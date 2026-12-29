"""Image-supported partial duplicate resolution, with negative controls."""
import itertools
import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from identifyfibers_engine.path_identity import resolve_shared_segments
from identifyfibers_engine.core import analyze_fibers, FiberSettings
from identifyfibers_engine import fire2d
from test_path_identity import polyline
from test_shared_segments import signature


def corridor_fixture(offset=3, two_peaks=False):
    a=polyline([(50,12),(50,150)])
    b=polyline([(15,12),(50+offset,42),(50+offset,120),(85,150)])
    mask=np.zeros((101,165),bool)
    for p in (a,b): mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=7)
    y,x=np.indices(mask.shape)
    if two_peaks:
        image=np.exp(-.5*((y-50)/.65)**2)+np.exp(-.5*((y-50-offset)/.65)**2)
    else:
        image=np.exp(-.5*((y-50)/4.)**2)
    # Exclusive branches are visibly supported, but do not supply a second
    # longitudinal peak in the corridor itself.
    arms=np.zeros(mask.shape,bool)
    p=b[(b[:,1]<40)|(b[:,1]>122)];arms[p[:,0],p[:,1]]=True
    image=np.maximum(image,ndi.gaussian_filter(arms.astype(float),1.)*2.5)
    return a,b,mask,image*mask


@pytest.mark.parametrize('offset',[2,3,4])
def test_offset_duplicate_on_one_bright_ridge_is_repaired(offset):
    a,b,mask,image=corridor_fixture(offset)
    d=ndi.distance_transform_edt(mask)
    old,n=resolve_shared_segments([a,b],d,mask,15)
    assert n==0  # this failure escaped the fixed 1.5-pixel matching rule
    fixed,n=resolve_shared_segments([a,b],d,mask,15,image=image)
    assert n==1 and len(fixed)==3
    assert any(np.array_equal(p,a) for p in fixed)
    assert sum(((p[:,1]>65)&(p[:,1]<95)).any() for p in fixed)==1
    assert any(np.array_equal(p[0],b[0]) for p in fixed)
    assert any(np.array_equal(p[-1],b[-1]) for p in fixed)
    assert all(mask[p[:,0],p[:,1]].all() for p in fixed)
    assert all(np.max(np.abs(np.diff(p,axis=0)))<=1 for p in fixed)
    again,n2=resolve_shared_segments(fixed,d,mask,15,image=image)
    assert n2==0 and signature(again)==signature(fixed)


@pytest.mark.parametrize('ra,rb,swap',list(itertools.product([False,True],repeat=3)))
def test_offset_repair_is_order_and_direction_independent(ra,rb,swap):
    a,b,mask,image=corridor_fixture()
    d=ndi.distance_transform_edt(mask)
    expected,_=resolve_shared_segments([a,b],d,mask,15,image=image)
    paths=[a[::-1] if ra else a,b[::-1] if rb else b]
    if swap: paths.reverse()
    fixed,n=resolve_shared_segments(paths,d,mask,15,image=image)
    assert n==1 and signature(fixed)==signature(expected)


@pytest.mark.parametrize('offset',[3,4])
def test_two_intensity_peaks_are_preserved_even_inside_one_connected_mask(offset):
    a,b,mask,image=corridor_fixture(offset,two_peaks=True)
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15,image=image)
    assert n==0 and signature(fixed)==signature([a,b])


def test_no_image_or_flat_image_cannot_enable_wider_identity_matching():
    a,b,mask,_=corridor_fixture()
    for image in (None,np.ones(mask.shape)):
        fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15,image=image)
        assert n==0 and signature(fixed)==signature([a,b])


def test_background_gap_prevents_wide_merge():
    a=polyline([(30,10),(30,110)]);b=polyline([(34,10),(34,110)])
    mask=np.zeros((65,125),bool);mask[28:32,10:111]=True;mask[33:37,10:111]=True
    y,x=np.indices(mask.shape);image=(np.exp(-.5*((y-30)/2)**2)+np.exp(-.5*((y-34)/2)**2))*mask
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15,image=image)
    assert n==0 and signature(fixed)==signature([a,b])


def test_shallow_crossing_is_not_a_duplicate():
    a=polyline([(50,10),(50,150)]);b=polyline([(44,10),(56,150)])
    mask=np.zeros((100,165),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=6)
    y,x=np.indices(mask.shape)
    image=np.exp(-.5*((y-50)/3.)**2)+np.exp(-.5*((y-(44+(x-10)*12/140))/3.)**2)
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15,image=image)
    assert n==0 and signature(fixed)==signature([a,b])


def test_partition_after_repair_preserves_mask_and_intensity(monkeypatch):
    a,b,mask,image=corridor_fixture()
    monkeypatch.setattr(fire2d,'trace_network',lambda *args:([a,b],None,None))
    result=analyze_fibers(image,segmentation_mask=mask,settings=FiberSettings(
        tracing_method='fire2d',minimum_length=15,closing_radius=0,minimum_area=1))
    assert result.resolved_shared_segments==1 and len(result.fibers)==3
    assert np.array_equal(result.label_image>0,mask)
    assert np.isclose(sum(f.intensity_integrated for f in result.fibers),image[mask].sum())
    yy,xx=np.indices(mask.shape)
    assert len(np.unique(result.label_image[mask&(xx>65)&(xx<95)]))==1


def test_real_image_offset_trunk_has_one_owner_and_retains_crossing(monkeypatch):
    from pathlib import Path
    from PIL import Image
    from identifyfibers_engine import core
    image=np.asarray(Image.open(Path(__file__).parent/'fixtures/2B_D9_ROI2.tif'),float)/255
    settings=FiberSettings(tracing_method='fire2d',max_width=12,threshold_correction=.9,
                           minimum_length=15,crossing_max_angle=35)
    repair=core.resolve_shared_segments
    monkeypatch.setattr(core,'resolve_shared_segments',
        lambda p,d,m,minimum_length=0,**kw:repair(p,d,m,minimum_length))
    before=analyze_fibers(image,settings=settings)
    monkeypatch.setattr(core,'resolve_shared_segments',repair)
    after=analyze_fibers(image,settings=settings)
    def owners(r):
        matches=[]
        for f in r.fibers:
            p=f.coordinates
            local=p[(p[:,0]>=130)&(p[:,0]<=154)&(p[:,1]>=194)&(p[:,1]<=206)]
            if len(local)>12 and np.ptp(local[:,0])>=20 and np.ptp(local[:,1])<=8:
                matches.append(f)
        return matches
    assert len(owners(before))==2 and len(owners(after))==1
    # The oblique crossing through this corridor remains a separate path.
    cross=next(f for f in before.fibers if np.array_equal(f.coordinates[0],[130,210]))
    assert any(np.array_equal(f.coordinates,cross.coordinates) for f in after.fibers)
    assert np.array_equal(before.binary_mask,after.binary_mask)
    assert np.array_equal(before.label_image>0,after.label_image>0)
    assert np.isclose(sum(f.intensity_integrated for f in before.fibers),
                      sum(f.intensity_integrated for f in after.fibers))


def test_dim_resolved_parallel_fibers_survive_beside_a_bright_bundle():
    a,b,mask,image=corridor_fixture(two_peaks=True)
    image *= .03
    mask[90:100,10:155] = True
    image[90:100,10:155] = 1.
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15,image=image)
    assert n==0 and signature(fixed)==signature([a,b])
