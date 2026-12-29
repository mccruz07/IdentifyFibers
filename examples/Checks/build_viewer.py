"""Build the self-contained teaching viewer from actual unmodified engine outputs.

Run with the root of the output tree created by the validation exercise.py to
cross-check every displayed path length against CellProfiler's exported table.
"""
import base64
import csv
import json
from pathlib import Path
import sys
import numpy as np
import tifffile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]/'active_plugins'))
from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine.volume import Settings3D, analyze_volume

CASES=[('Crossings',1,'Reference','Junctions'), ('Neighbors',2,'Reference','Valleys'),
       ('Tips',3,'Otsu','Gaps'), ('Depth.ome',1,'Continuity','Depth')]

def run(source, variant):
    x = source.astype('float32') / 65535
    if x.ndim == 3:
        cfg = Settings3D(ridge_hysteresis=True, continuity=True, depth_correction=variant=='Depth')
        result = analyze_volume(x, np.array([.75,.25,.25]), cfg)
        return [(f['path'], f['PathLength_um'],0.) for f in result.fibers]
    cfg = FiberSettings(tracing_method='fire2d',
        threshold_method='otsu' if variant in ('Otsu','Gaps') else 'ridge hysteresis',
        bridge_gaps=variant=='Gaps', refine_junctions=variant=='Junctions', protect_valleys=variant=='Valleys')
    r = analyze_fibers(x,settings=cfg)
    return [(f.coordinates, f.centerline_length, getattr(f,'inferred_length',0.)) for f in r.fibers]

def dataset(exports=None):
    out=[]
    for name,i,off,on in CASES:
        plane='3D' if name=='Depth.ome' else '2D'
        src=tifffile.imread(ROOT/plane/'input'/(name+'.tif'))
        signals=base64.b64encode(src.astype('<u2',copy=False).tobytes()).decode('ascii')
        rec=dict(name=name,shape=src.shape,raw=signals,names=[off,on],traces=[])
        for variant in (off,on):
            paths=run(src,variant)
            if exports:
                table=exports/plane/variant/'Fibers.csv'
                with table.open() as f:
                    rows=[v for v in csv.DictReader(f) if int(v['ImageNumber'])==i]
                col='Fiber_CenterlineLength' if plane=='2D' else 'Fiber3D_PathLength_um'
                assert len(paths)==len(rows),(variant,name)
                for (coordinates,length,link),row in zip(paths,rows):
                    assert float(row[col])==length,(variant,name,length,row[col])
                    assert float(row.get('Fiber_InferredLength',0))==link
            rec['traces'].append([dict(points=path.tolist(),length=float(length),link=float(link))
                                  for path,length,link in paths])
        print(name,[len(tracks) for tracks in rec['traces']])
        out.append(rec)
    return out

if __name__=='__main__':
    payload=json.dumps(dataset(Path(sys.argv[1]) if len(sys.argv)>1 else None),separators=(',',':'),allow_nan=False)
    template=ROOT/'viewer.template'
    if template.is_file():
        (ROOT/'Inspect.html').write_text(template.read_text(encoding='utf8').replace('__TRACES__',payload),encoding='utf8')
