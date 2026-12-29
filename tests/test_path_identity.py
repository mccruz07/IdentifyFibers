from types import SimpleNamespace
import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line
from identifyfibers_engine.path_identity import resolve_shared_tails
from identifyfibers_engine.core import FiberSettings, analyze_fibers


def polyline(vertices):
    parts=[np.column_stack(line(*a,*b)) for a,b in zip(vertices,vertices[1:])]
    p=np.vstack(parts)
    return p[np.r_[True,np.any(np.diff(p,axis=0),axis=1)]]


def y_fixture():
    main=polyline([(40,20),(33,100),(25,180)])
    branch=polyline([(110,5),(33,100),(25,180)])
    mask=np.zeros((140,210),bool)
    for p in (main,branch): mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=2)
    return main,branch,mask


@pytest.mark.parametrize('reverse_main,reverse_branch,swap',[(False,False,False),(True,False,False),(False,True,False),(True,True,True)])
def test_y_assigns_shared_tail_to_straight_continuation(reverse_main,reverse_branch,swap):
    main,branch,mask=y_fixture()
    paths=[main[::-1] if reverse_main else main,branch[::-1] if reverse_branch else branch]
    if swap: paths=paths[::-1]
    repaired,count=resolve_shared_tails(paths,ndi.distance_transform_edt(mask),mask)
    assert count==1 and len(repaired)==2
    upper=[p for p in repaired if p[:,0].max()<50][0]
    side=[p for p in repaired if p[:,0].max()>90][0]
    assert set(map(tuple,upper))==set(map(tuple,main))
    assert side[:,1].max()<=102
    assert side[:,1].min()==5
    assert sum((p[:,1]>115).any() for p in repaired)==1
    assert all(mask[p[:,0],p[:,1]].all() for p in repaired)
    assert all(np.max(np.abs(np.diff(p,axis=0)))<=1 for p in repaired)
    again,n=resolve_shared_tails(repaired,ndi.distance_transform_edt(mask),mask)
    assert n==0 and all(np.array_equal(a,b) for a,b in zip(again,repaired))


def test_true_crossing_and_parallel_background_gap_are_not_trimmed():
    for paths in ([polyline([(15,20),(100,100)]),polyline([(100,20),(15,100)])],
                  [polyline([(20,10),(20,100)]),polyline([(22,10),(22,100)])]):
        mask=np.zeros((120,120),bool)
        for p in paths:mask[p[:,0],p[:,1]]=True
        repaired,n=resolve_shared_tails(paths,ndi.distance_transform_edt(mask),mask)
        assert n==0 and all(np.array_equal(a,b) for a,b in zip(paths,repaired))


def test_short_shared_crossing_area_does_not_trigger_identity_change():
    a=polyline([(10,10),(35,35),(40,40)])
    b=polyline([(10,50),(35,35),(40,40)])
    mask=np.zeros((60,60),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=1)
    repaired,n=resolve_shared_tails([a,b],ndi.distance_transform_edt(mask),mask)
    assert n==0


def test_core_repairs_markers_before_regions_and_preserves_assigned_mask(monkeypatch):
    from identifyfibers_engine import fire2d,core
    main,branch,mask=y_fixture()
    monkeypatch.setattr(fire2d,'trace_network',lambda *a:([main,branch],ndi.distance_transform_edt(mask),main[:1]))
    settings=FiberSettings(tracing_method='fire2d',closing_radius=0,minimum_area=1,minimum_length=15)
    result=analyze_fibers(mask.astype(float),segmentation_mask=mask,settings=settings)
    assert result.resolved_shared_tails==1 and len(result.fibers)==2
    assert np.array_equal(result.label_image>0,mask)
    assert np.isclose(sum(f.intensity_integrated for f in result.fibers),mask.sum())
    upper=next(f for f in result.fibers if f.coordinates[:,0].max()<50)
    assert set(np.unique(result.label_image[mask & (np.indices(mask.shape)[1]>115)]))=={upper.number}


def test_full_sato_fire_y_pipeline_no_longitudinal_identity_switch():
    main,branch,mask=y_fixture()
    result=analyze_fibers(mask.astype(float),settings=FiberSettings(tracing_method='fire2d',
        threshold_correction=1.2,minimum_length=15,minimum_area=10,
        closing_radius=1,crossing_max_angle=25,tangent_points=5))
    assert result.resolved_shared_tails==1 and len(result.fibers)==2
    assert sum((f.coordinates[:,1]>115).any() for f in result.fibers)==1
    upper=next(f for f in result.fibers if f.coordinates[:,0].max()<50)
    region=result.label_image[(result.label_image>0)&(np.indices(mask.shape)[1]>115)]
    assert set(region)=={upper.number}


def test_balanced_y_remains_explicitly_ambiguous():
    a=polyline([(10,10),(40,40),(40,100)])
    b=polyline([(70,10),(40,40),(40,100)])
    mask=np.zeros((90,120),bool)
    for p in (a,b):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=2)
    repaired,n=resolve_shared_tails([a,b],ndi.distance_transform_edt(mask),mask)
    assert n==0 and all(np.array_equal(p,q) for p,q in zip(repaired,[a,b]))


def test_path_below_length_filter_cannot_steal_accepted_tail():
    main=polyline([(20,10),(20,40)])
    branch=polyline([(80,5),(20,20),(20,40)])
    mask=np.zeros((100,60),bool)
    for p in (main,branch):mask[p[:,0],p[:,1]]=True
    mask=ndi.binary_dilation(mask,iterations=1)
    repaired,n=resolve_shared_tails([main,branch],ndi.distance_transform_edt(mask),mask,minimum_length=35)
    assert n==0 and np.array_equal(repaired[1],branch)
