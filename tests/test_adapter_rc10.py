"""Test switch activation, output columns and measurements in CellProfiler 4.2.8."""
from pathlib import Path
import numpy as np
import pytest
import tifffile

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.object import ObjectSet
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.workspace import Workspace
from cellprofiler_core.pipeline import Pipeline
from identifyfibers import IdentifyFibers

ROOT = Path(__file__).resolve().parents[1] / 'examples' / 'Checks'

def offered(m):
    return {s.key() for s in m.visible_settings()}

def test_no_stale_controls_or_columns():
    m=IdentifyFibers()
    flags=m.settings()[36:40]
    assert len(flags)==4
    assert all(not x.value and x.key() not in offered(m) and x.doc for x in flags)
    m.threshold_method.value="Ridge hysteresis"
    m.show_advanced.value=True
    assert all(x.key() in offered(m) for x in flags[:3])
    assert flags[3].key() not in offered(m)
    for s in flags:
        s.value=True
    m.show_advanced.value=False
    assert all(x.key() in offered(m) for x in flags[:3])
    m.threshold_method.value="CellProfiler binary image"
    assert not any(x.key() in offered(m) for x in flags)
    assert not m._planar_options()
    assert "InferredLength" not in m._planar_features()
    m.workflow.value=m.VOLUME
    m.vol_seg.value="CellProfiler binary volume"
    assert not any(x.key() in offered(m) for x in flags)
    assert "DepthLogSlopePerUm" not in m._volume_features()
    m.vol_seg.value="Sato + continuity"
    assert m.depth_correction.key() in offered(m)
    assert "DepthLogSlopePerUm" in m._volume_features()

@pytest.mark.parametrize("name,method,key",[
    ("Crossings","Ridge hysteresis","Fiber_JunctionRefined"),
    ("Neighbors","Ridge hysteresis","Fiber_ValleyRefined"),
    ("Tips","Otsu","Fiber_InferredLength"),
    ("Depth","Sato + continuity","Fiber3D_DepthLogSlopePerUm")])
@pytest.mark.parametrize("blank",[False, True])
def test_exported_measures_and_raw_intensity(tmp_path,name,method,key,blank):
    volume = name=="Depth"
    location = ROOT/("3D" if volume else "2D")/"input"
    im=tifffile.imread(location/(name+(".ome.tif" if volume else ".tif"))).astype(np.float32)/65535
    if blank:
        im.fill(0.)
    original=im.copy()
    module=IdentifyFibers()
    # These fixtures test the original switches under the fixed preset.
    module.width_mode.value = "Fixed widths"
    module.set_module_num(1)
    module.show_window=True
    module.input_image.value="Signal"
    for sw in module.settings()[36:40]:
        sw.value=True
    if volume:
        module.workflow.value=module.VOLUME
        module.y_um.value=.25
        module.vol_seg.value=method
    else:
        module.threshold_method.value=method
    images=ImageSetList()
    src=images.get_image_set(0)
    src.add("Signal",Image(im,dimensions=im.ndim,**({"spacing":(.75,.25,.25)} if volume else {})))
    pipe=Pipeline()
    pipe.add_module(module)
    store=Measurements(filename=str(tmp_path/"m.h5"))
    try:
        result=ObjectSet()
        module.run(Workspace(pipe,module,src,result,store,images))
        labels=result.get_objects('Fibers').segmented
        n=store.get_current_image_measurement("Count_Fibers")
        assert int(n)==int(labels.max())
        assert (n==0)==blank
        get=lambda k:store.get_current_measurement("Fibers",k)
        for obj,feature,typ in module.get_measurement_columns(pipe):
            assert feature in store.get_feature_names(obj)
            if obj=="Fibers":
                assert len(get(feature))==n
        if not blank:
            assert np.any(get(key)!=0)
            if name=='Tips':
                assert np.allclose(get("Fiber_CenterlineLength"),
                                   get("Fiber_InferredLength")+get("Fiber_ObservedLength"))
            if name=='Neighbors':
                assert np.all(get("Fiber_AssignedWidthMean")>0)
            prefix="Fiber3D_" if volume else "Fiber_"
            assigned=np.bincount(labels.ravel(),weights=original.ravel())[1:]
            assert np.allclose(get(prefix+"IntensityIntegrated"),assigned)
        np.testing.assert_array_equal(original,im)
    finally:
        store.close()
