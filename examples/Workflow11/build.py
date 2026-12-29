"""Rebuild small functional examples in a development environment with CellProfiler."""
from pathlib import Path
import sys

import numpy as np
from tifffile import imwrite
from cellprofiler_core.preferences import set_headless, set_plugin_directory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
set_headless()
set_plugin_directory(str(ROOT / 'active_plugins'), globally=False)
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.modules.namesandtypes import ASSIGN_RULES


def save(pipe, name, folder):
    with (folder/(name + '.cppipe')).open('w', encoding='utf-8', newline='\n') as out:
        pipe.dump(out,save_image_plane_details=False)


def build(folder):
    """Create separate intensity and evidence channels. These are software tests."""
    for dim in ('2D', '3D'):
        stack = dim == '3D'
        target = folder / dim
        dest = target / 'input'
        dest.mkdir(parents=True,exist_ok=True)
        pipe = Pipeline()
        pipe.load(str(ROOT/'demo'/('Fiber'+dim+'_ridge.cppipe')))
        names, module = pipe.modules()[2], pipe.modules()[4]
        names.assignment_method.value = ASSIGN_RULES
        names.add_assignment()
        assert len(names.assignments)==2
        module.probability_image.value='FiberScore'
        module.measure_network.value=True
        module.show_advanced.value=True
        if stack:
            module.vol_seg.value='Fiber probability map'
        else:
            module.threshold_method.value='Fiber probability map'
            module.use_fft.value=False
            module.save_review.value=True
            writer=pipe.modules()[5]
            writer.image_name.value=module.review_name.value
            writer.file_name_suffix.value='_Review'
        for assign,name in zip(names.assignments,('FiberSignal','FiberScore')):
            assign.rule_filter.value='and (file does contain "'+name+'")'
            assign.image_name.value=name
        save(pipe,'Probability',target)
        zz,yy,xx=np.ogrid[:13,:98,:133]
        # The structures are parallel in XY but differ in Z and brightness.
        # The equal foreground likelihoods cannot encode the two intensities.
        score = np.zeros((13,98,133))
        raw = np.full_like(score,0.03)
        for y,z,amp in [(30,4,.8),(66,8,.28)]:
            d=np.hypot((yy-y-6*np.sin(xx/30))/2, (zz-z)/.8)
            profile=np.exp(-.5*(d*d+(np.maximum(0,abs(xx-66)-50)/2)**2))
            score=np.maximum(score,profile)
            raw += amp*profile
        for name,data in [('FiberSignal',raw),('FiberScore',score)]:
            data=np.rint(65535*(data if stack else data.max(0))).astype('uint16')
            if stack:
                meta=dict(axes='ZYX',PhysicalSizeY=.25,PhysicalSizeX=.25,PhysicalSizeZ=.8,
                          PhysicalSizeYUnit='µm',PhysicalSizeXUnit='µm',PhysicalSizeZUnit='µm')
                imwrite(dest/(name+'.ome.tif'),data,photometric='minisblack',ome=True,metadata=meta)
            else:
                imwrite(dest/(name+'.tif'),data,photometric='minisblack',metadata=None)
        if not stack:
            module.threshold_method.value='Ridge hysteresis'
            module.audit_stability.value=True
            save(pipe, 'Sensitivity',target)


if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
