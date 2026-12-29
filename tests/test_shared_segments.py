"""Regression controls for beta 7 internal, partial centerline duplication."""
from pathlib import Path
import itertools
import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.io import imread
from identifyfibers_engine import core, fire2d
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.path_identity import resolve_shared_segments
from test_path_identity import polyline, y_fixture


def fixture():
    main = polyline([(60,10),(60,150)])
    side = polyline([(15,10),(60,45),(60,110),(105,150)])
    mask = np.zeros((125,170),bool)
    for p in (main,side): mask[p[:,0],p[:,1]]=True
    return main,side,ndi.binary_dilation(mask,iterations=2)


def signature(paths):
    return sorted(tuple(sorted(map(tuple,p))) for p in paths)


@pytest.mark.parametrize('ra,rb,swap',list(itertools.product((False,True),repeat=3)))
def test_internal_duplicate_gets_one_owner_and_both_exclusive_arms_survive(ra,rb,swap):
    a,b,mask=fixture()
    paths=[a[::-1] if ra else a,b[::-1] if rb else b]
    if swap: paths.reverse()
    fixed,n=resolve_shared_segments(paths,ndi.distance_transform_edt(mask),mask,15)
    assert n==1 and len(fixed)==3
    assert sum(((p[:,1]>60)&(p[:,1]<95)&(p[:,0]==60)).any() for p in fixed)==1
    assert any(np.array_equal(p,a) for p in fixed)
    assert any(np.array_equal(p[0],b[0]) for p in fixed)
    assert any(np.array_equal(p[-1],b[-1]) for p in fixed)
    assert all(mask[p[:,0],p[:,1]].all() for p in fixed)
    assert all(np.max(np.abs(np.diff(p,axis=0)))<=1 for p in fixed)
    again,n=resolve_shared_segments(fixed,ndi.distance_transform_edt(mask),mask,15)
    assert n==0 and signature(again)==signature(fixed)
    expected,_=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,15)
    assert signature(fixed)==signature(expected)


@pytest.mark.parametrize('case',['crossing','parallel_gap','parallel_touching','short_shared'])
def test_does_not_merge_distinct_fibers(case):
    if case=='crossing':
        paths=[polyline([(10,10),(90,90)]),polyline([(90,10),(10,90)])]
    elif case.startswith('parallel'):
        paths=[polyline([(30,10),(30,100)]),polyline([(34,10),(34,100)])]
    else:
        paths=[polyline([(10,10),(35,35),(40,40)]),polyline([(10,60),(35,35),(40,40)])]
    mask=np.zeros((115,115),bool)
    for p in paths:mask[p[:,0],p[:,1]]=True
    if case!='parallel_gap': mask=ndi.binary_dilation(mask,iterations=2)
    fixed,n=resolve_shared_segments(paths,ndi.distance_transform_edt(mask),mask)
    assert n==0 and signature(fixed)==signature(paths)


def test_tied_continuations_have_deterministic_single_owner():
    paths=[polyline([(10,10),(40,40),(40,100)]),polyline([(70,10),(40,40),(40,100)])]
    mask=np.zeros((90,120),bool)
    for p in paths:mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=2)
    fixed,n=resolve_shared_segments(paths,ndi.distance_transform_edt(mask),mask)
    reverse,n2=resolve_shared_segments([p[::-1] for p in paths[::-1]],ndi.distance_transform_edt(mask),mask)
    assert n==n2==1 and signature(fixed)==signature(reverse)
    assert sum((p[:,1]>65).any() for p in fixed)==1


def test_pipeline_preserves_mask_and_integrated_intensity(monkeypatch):
    a,b,mask=fixture()
    image=mask*(.2+.8*np.indices(mask.shape)[1]/mask.shape[1])
    monkeypatch.setattr(fire2d,'trace_network',lambda *args:([a,b],None,None))
    result=analyze_fibers(image,segmentation_mask=mask,settings=FiberSettings(
        tracing_method='fire2d',minimum_length=15,minimum_area=1,closing_radius=0))
    assert len(result.fibers)==3 and result.resolved_shared_segments==1
    assert np.array_equal(result.label_image>0,mask)
    assert np.isclose(sum(f.intensity_integrated for f in result.fibers),image[mask].sum())
    # The entire cross-section in the interior of the common corridor has one owner.
    rows,cols=np.indices(mask.shape)
    owners=np.unique(result.label_image[mask&(cols>60)&(cols<95)])
    assert len(owners)==1 and owners[0]>0


def test_real_roi_exact_screenshot_settings_and_no_shared_upper_trunk(monkeypatch):
    image=imread(Path(__file__).parent/'fixtures/2B_D9_ROI2.tif').astype(float)/255.
    settings=FiberSettings(tracing_method='fire2d',max_width=12,threshold_correction=.9,
                           minimum_length=15,crossing_max_angle=35)
    repair=core.resolve_shared_segments
    monkeypatch.setattr(core,'resolve_shared_segments',lambda p,d,m,minimum_length=0,**kwargs:(p,0))
    before=analyze_fibers(image,settings=settings)
    monkeypatch.setattr(core,'resolve_shared_segments',repair)
    after=analyze_fibers(image,settings=settings)
    # Reference with identity repair disabled, using eight-connected mask cleaning.
    assert len(before.fibers)==112
    assert np.isclose(np.mean([f.centerline_length for f in before.fibers]),46.41192598949814)
    assert np.array_equal(before.label_image>0,after.label_image>0)
    assert np.isclose(sum(f.intensity_integrated for f in before.fibers),
                      sum(f.intensity_integrated for f in after.fibers))
    assert after.resolved_shared_segments>0
    # Independent corridor from the screenshot, away from either junction.
    trunk=polyline([(121,102),(121,109),(123,115),(125,120)])
    def follows(result):
        return sum(np.mean(cKDTree(f.coordinates).query(trunk)[0]<=1.5)>.8 for f in result.fibers)
    assert follows(before)==2 and follows(after)==1
    winner=max(after.fibers,key=lambda f:np.mean(cKDTree(f.coordinates).query(trunk)[0]<=1.5))
    assert np.all(after.label_image[trunk[:,0],trunk[:,1]]==winner.number)


def test_too_short_owner_cannot_replace_a_valid_path():
    a=polyline([(20,10),(20,40)])
    b=polyline([(80,5),(20,20),(20,40)])
    mask=np.zeros((100,60),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=1)
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask,35)
    assert any(set(map(tuple,p))==set(map(tuple,b)) for p in fixed)


def test_nearest_neighbor_jump_cannot_erase_a_real_detour():
    a=polyline([(50,10),(50,100)])
    b=polyline([(50,10),(50,45),(20,45),(20,46),(50,46),(50,100)])
    mask=np.zeros((75,115),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask)
    # A genuine duplicate tail may be repaired; the exclusive excursion must
    # survive in full and remain connected, not be swallowed by an index jump.
    detour=set(map(tuple,b[b[:,0]<48]))
    assert detour <= {tuple(point) for p in fixed for point in p}
    assert all(np.max(np.abs(np.diff(p,axis=0)))<=1 for p in fixed)


def test_shared_trunk_between_close_junctions_is_not_counted_twice():
    a=polyline([(40,5),(40,90)])
    b=polyline([(22,5),(40,36),(40,48),(58,80)])
    mask=np.zeros((85,100),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=4)
    fixed,n=resolve_shared_segments([a,b],ndi.distance_transform_edt(mask),mask)
    trunk=polyline([(40,38),(40,46)])
    assert n==1
    assert sum(np.mean(cKDTree(p).query(trunk)[0]<=1.5)>.8 for p in fixed)==1
    assert any(np.array_equal(p,a) for p in fixed)
    assert set(map(tuple,b[b[:,0]<34])) <= {tuple(v) for p in fixed for v in p}
    assert set(map(tuple,b[b[:,0]>46])) <= {tuple(v) for p in fixed for v in p}


def test_left_vertical_corridor_with_width_six_has_one_owner(monkeypatch):
    image=imread(Path(__file__).parent/'fixtures/2B_D9_ROI2.tif').astype(float)/255
    settings=FiberSettings(tracing_method='fire2d',max_width=6,threshold_correction=1.,
                           minimum_length=15,crossing_max_angle=45)
    result=analyze_fibers(image,settings=settings)
    # Interior of the left shared corridor, away from junction endpoints.
    trunk=polyline([(125,83),(128,81),(130,80),(132,79)])
    follows=[f for f in result.fibers if np.mean(cKDTree(f.coordinates).query(trunk)[0]<=1.5)>.8]
    assert len(follows)==1
    owners=result.label_image[trunk[:,0],trunk[:,1]]
    assert np.all(owners==follows[0].number)
