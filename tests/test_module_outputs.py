"""Exercise actual run and measurement methods using small CellProfiler doubles."""
import ast
import pytest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from identifyfibers_engine.core import FiberSettings, analyze_fibers, measure_neighbors
from test_settings_schema import module_settings


@pytest.mark.parametrize("method", ["Ridge hysteresis", "Coherence hysteresis"])
def test_run_registers_diagnostic_image_and_matching_measurement_schema(method):
    source = Path(__file__).parents[1]/'active_plugins/identifyfibers_engine/cellprofiler_module.py'
    cls = next(n for n in ast.parse(source.read_text()).body if isinstance(n, ast.ClassDef))
    methods = {'_instance_suffix', 'run', '_add_measurements', '_summary_measurements', '_axial_orientation_statistics',
               '_planar_features', 'get_measurement_columns', 'get_categories', 'get_measurements'}
    nodes = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in methods]
    class Image:
        def __init__(self, data, parent_image=None):
            self.pixel_data=data; self.mask=np.ones(data.shape, bool); self.dimensions=2
    class Objects: pass
    called=[]
    def tracked_analysis(*args, **kwargs):
        called.append(args[3].tracing_method)
        return analyze_fibers(*args, **kwargs)
    namespace=dict(np=np, Image=Image, Objects=Objects, FiberSettings=FiberSettings,
                   analyze_fibers=tracked_analysis, measure_neighbors=measure_neighbors,
                   COLTYPE_FLOAT='float', COLTYPE_INTEGER='integer')
    tree=ast.Module(body=[ast.ClassDef(name='Runtime', bases=[], keywords=[], body=nodes, decorator_list=[])], type_ignores=[])
    from identifyfibers_engine.probability11 import PROBABILITY
    namespace["PROBABILITY"] = PROBABILITY
    exec(compile(ast.fix_missing_locations(tree), str(source), 'exec'), namespace)
    mod=module_settings()
    for name in methods:
        setattr(type(mod), name, namespace['Runtime'].__dict__[name])
    for node in cls.body:
        if isinstance(node, ast.Assign) and node.targets[0].id in {'QC_FEATURES','SUMMARY_FEATURES','FEATURES','INTEGER_FEATURES'}:
            setattr(mod, node.targets[0].id, ast.literal_eval(node.value))
    mod.threshold_method.value=method
    mod.show_window=False; mod.use_fft.value=False
    y,x=np.indices((64,64)); image=Image(np.exp(-((y-32)/3.)**2)*((x>5)&(x<59)))
    images={}; objects={}; values={}
    workspace=SimpleNamespace(pipeline=None,
        image_set=SimpleNamespace(get_image=lambda *a, **k:image, add=lambda n, v:images.update({n:v})),
        object_set=SimpleNamespace(add_objects=lambda v,n:objects.update({n:v})),
        measurements=SimpleNamespace(
            add_measurement=lambda o,n,v:values.update({(o,n):v}),
            add_image_measurement=lambda n,v:values.update({('Image',n):v})))
    mod.run(workspace)
    assert called==["fire2d"]
    assert values['Image','FiberQC_BoundaryDirectionGuidance']==1.0
    assert 'FiberUncoveredSkeleton' in images
    assert images['FiberUncoveredSkeleton'].pixel_data.dtype==bool
    columns={(o,n) for o,n,_ in mod.get_measurement_columns(None)}
    assert set(values)==columns
    assert 'FiberQC' in mod.get_categories(None,'Image')
    assert mod.get_measurements(None,'Image','FiberQC')==list(mod.QC_FEATURES)
    assert 0 <= values['Image','FiberQC_CoveragePercent'] <= 100
    labels=objects['Fibers'].segmented
    assert np.isclose(values['Fibers','Fiber_IntensityIntegrated'].sum(), image.pixel_data[labels>0].sum())

    flag = "FlankSupportFraction"
    assert (flag in mod.get_measurements(None,"Fibers","Fiber")) == (method == "Coherence hysteresis")
    if method == "Coherence hysteresis":
        frac = values["Fibers","Fiber_" + flag]
        assert len(frac) and np.all((frac > 0) & (frac <= 1))
