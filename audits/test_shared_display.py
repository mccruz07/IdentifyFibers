"""3D quality-control overlay. No change to regions, the skeleton or measurement columns."""
from types import SimpleNamespace
import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()
from matplotlib.colors import Normalize
from identifyfibers_engine.volume_module import IdentifyFibers, _display_paths
from identifyfibers_engine.geometry import label_overlay

SHAPE=(3,5,7)


@pytest.mark.parametrize('n',[0,1,2,3,10])
def test_unique_sites_and_self_visits(n):
    p=np.array([[0,0,0],[1,1,1],[2,2,2],[1,1,1],[0,0,0]])
    canvas,count=_display_paths([dict(path=p)]*n,SHAPE)
    assert count==(3 if n>1 else 0)
    assert canvas.shape==SHAPE and canvas.dtype==np.int32
    assert np.count_nonzero(canvas)==(3 if n else 0)
    assert canvas.max()==(n+1 if n>1 else n)


def test_colormap_and_center_ids_match():
    a=np.array([[1,1,0],[1,1,1],[1,1,2],[1,1,3]])
    b=np.array([[0,1,1],[1,1,1],[2,1,1]])
    canvas,count=_display_paths([dict(path=a),dict(path=b)],SHAPE)
    assert count==1
    assert canvas[1,1,1]==3 and canvas[0,1,1]==2 and canvas[1,1,2]==1
    owners=canvas.copy()
    owners[1,1,1]=1
    original=owners.copy()
    d=SimpleNamespace(source=owners,detection=owners,labels=owners,centers=canvas,
                      shared_sites=count,count=2,volume_rows=[])
    panels={}
    class Figure:
        def set_subplots(self,*args,**kwargs):pass
        def subplot_imshow_grayscale(self,*args,**kwargs):return self
        def subplot_table(self,*args,**kwargs):pass
        def subplot_imshow(self,x,y,im,**kw):
            colors=kw['colormap'](Normalize(kw['vmin'],kw['vmax'])(im))[...,:3]
            panels[x]=colors
            if x==1:assert 'white' in kw['title']
    mod=IdentifyFibers()
    mod.workflow.value=mod.VOLUME
    mod.display(SimpleNamespace(display_data=d),Figure())
    np.testing.assert_equal(owners,original)
    np.testing.assert_allclose(panels[1][1,1,1],np.ones(3))
    np.testing.assert_allclose(panels[0],np.stack([label_overlay(k) for k in original]))
    np.testing.assert_equal(panels[0][canvas<3],panels[1][canvas<3])


@pytest.mark.parametrize('advanced',[False,True])
def test_preflight_only_checks_relevant_widths_and_bounds(advanced):
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.setting import ValidationError
    mod=IdentifyFibers()
    mod.show_advanced.value=advanced
    pipe=Pipeline()
    mod.set_module_num(1)
    pipe.add_module(mod)
    mod.min_width.value=9
    mod.max_width.value=4
    mod.validate_module(pipe)  # Inactive fields in automatic mode.
    mod.width_mode.value="Fixed widths"
    with pytest.raises(ValidationError,match='width'):mod.validate_module(pipe)
    mod.min_width.value=4
    mod.threshold_lower.value=.6
    mod.threshold_upper.value=.5
    for method in ('Ridge hysteresis','Ridge + transverse support','Ridge + contact check'):
        mod.threshold_method.value=method
        with pytest.raises(ValidationError,match='threshold bounds'):mod.validate_module(pipe)
    mod.threshold_method.value="Manual"
    mod.validate_module(pipe)
    mod.threshold_method.value="Ridge hysteresis"
    mod.threshold_upper.value=.6
    mod.validate_module(pipe)
    mod.workflow.value=mod.VOLUME
    mod.y_um.value=.2
    mod.min_width.value=9
    mod.threshold_lower.value=.9
    mod.validate_module(pipe)


@pytest.mark.parametrize('vol',[False,True])
def test_preflight_nonfinite_length(vol):
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.setting import ValidationError
    mod=IdentifyFibers()
    mod.set_module_num(1)
    pipe=Pipeline()
    pipe.add_module(mod)
    if vol:
        mod.workflow.value=mod.VOLUME
        mod.y_um.value=.2
        mod.vol_length.value=float('nan')
    else:mod.minimum_length.value=float('nan')
    with pytest.raises(ValidationError,match='finite'):mod.validate_module(pipe)
