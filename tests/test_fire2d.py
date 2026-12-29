import numpy as np
from scipy import ndimage as ndi
from identifyfibers_engine.fire2d import trace_network


def test_empty_and_repeatable_line():
    z=np.zeros((64,64),bool)
    assert not trace_network(z)[0]
    z[28:33,5:59]=True
    a,_,seeds=trace_network(z)
    b,_,_=trace_network(z)
    assert a and len(seeds)
    assert len(a)==len(b) and all(np.array_equal(x,y) for x,y in zip(a,b))
    assert any(p[:,1].max()-p[:,1].min()>40 for p in a)
    assert all(z[p[:,0],p[:,1]].all() for p in a)


def test_gap_and_parallel_lines():
    z=np.zeros((80,80),bool);z[20:25,5:75]=True;z[40:45,5:75]=True
    z[:,38:42]=False
    paths,_,_=trace_network(z)
    assert paths
    for p in paths:
        assert z[p[:,0],p[:,1]].all()
        assert p[:,0].max()-p[:,0].min()<6
        assert not (p[:,1].min()<38 and p[:,1].max()>=42)


def test_integration_parent_bounds_and_intensity():
    from identifyfibers_engine.core import analyze_fibers,FiberSettings
    img=np.zeros((80,100),float);img[35:41,5:95]=.8
    labels=np.zeros(img.shape,int);labels[:,:50]=1;labels[:,50:]=2
    result=analyze_fibers(img,labels=labels,segmentation_mask=img>0,
        settings=FiberSettings(tracing_method='fire2d',minimum_length=5,closing_radius=0))
    assert result.fibers
    assert {f.parent_object for f in result.fibers}=={1,2}
    for f in result.fibers:
        assert (labels[f.coordinates[:,0],f.coordinates[:,1]]==f.parent_object).all()
        values=img[result.label_image==f.number]
        assert np.isclose(f.intensity_mean,values.mean())
        assert np.isclose(f.intensity_integrated,values.sum())


def test_crossing_paths_stay_supported_and_reach_all_arms():
    z=np.zeros((81,81),bool);z[37:44,5:76]=True;z[5:76,37:44]=True
    paths,_,seeds=trace_network(z)
    assert paths and len(seeds)
    pixels=np.vstack(paths)
    assert z[pixels[:,0],pixels[:,1]].all()
    assert pixels[:,0].min()<12 and pixels[:,0].max()>68
    assert pixels[:,1].min()<12 and pixels[:,1].max()>68
