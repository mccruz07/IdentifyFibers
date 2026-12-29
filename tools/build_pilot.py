"""Build the local annotated field viewer from the released engine and audit CSVs.

Developer task. Requires the full source tree and the separate validation folder.
Run with the 3.8 CellProfiler environment used for the archived results.
No web requests or training. Transfer measurements, not the target annotation,
determine the range of detector widths. The source TIFF is already inverted.
"""
import argparse
import base64
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import tifffile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'active_plugins'))
import identifyfibers_engine as engine


def read(path):
    with path.open('r',encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def encode(m):
    """Lossless run-length encoding for nonnegative integer overlays."""
    flat=m.ravel()
    bounds=np.r_[0,np.flatnonzero(flat[1:]!=flat[:-1])+1,flat.size]
    a,b=bounds[:-1],bounds[1:]
    keep=flat[a]!=0
    assert b.size and flat.max()<=255 and (b-a)[keep].max()<256
    records=np.empty((int(keep.sum()),5),np.uint8)
    for i in range(3):
        records[:,i]=(a[keep]>>(8*i))&255
    records[:,3]=(b-a)[keep]
    records[:,4]=flat[a[keep]]
    return base64.b64encode(records.tobytes()).decode('ascii')


def extract(archive):
    sys.path.insert(0,str(archive/'real2d'))
    from readers.irm.irm_panel import scores,digest
    src=ROOT/'examples'/'IRM'
    raw=tifffile.imread(src/'input/IRM_000_inverted.tif')
    with np.load(src/'IRM_000_reference.npz',allow_pickle=False) as f:
        ref=f['masks']
    assert raw.shape==(512,512) and ref.shape==(65,512,512)
    raw8=np.rint(255*raw).astype('u1')
    assert np.max(abs(raw-raw8/255.))<1.e-6
    data=dict(pixels=base64.b64encode(raw8.tobytes()).decode('ascii'),
              annotations=encode(ref.sum(0)),cases={})
    standards=read(archive/'transfer/pilot.csv')
    transfers=read(archive/'transfer/part0.csv')
    full=read(archive/'real2d/results/irm.csv')
    for mode,name in [('ridge','ridge hysteresis'),('coherence','coherence hysteresis'),
                      ('oriented','oriented tracks')]:
        for arm in ('auto','low','middle','high'):
            if arm=='auto':
                row=next(r for r in full if r['mode']==mode and int(r['field'])==0)
                item={k[5:]:v for k,v in row.items() if k.startswith('auto_')}
                item['lo'],item['hi']=item['min_px'],item['max_px']
                num=1
            else:
                n=next(r for r in standards if r['mode']==mode and r['choice']==arm)
                num=int(n['image_number'])
                item=next(r for r in transfers if int(r['target'])==0 and
                          int(r['source'])==num-1 and r['mode']==mode)
            cfg=engine.FiberSettings(tracing_method='fire2d',threshold_method=name,
                min_width=float(item['lo']),max_width=float(item['hi']),num_scales=int(item['scales']))
            result=engine.analyze_fibers(raw,settings=cfg)
            assert digest(result)==item['digest']
            measures=scores(result.label_image,ref)
            for q in ('matched','union'):
                assert abs(measures[q]-float(item[q]))<1.e-12
            line=np.zeros_like(result.label_image)
            for obj in result.fibers:
                y,x=obj.coordinates.T
                line[y,x]=obj.number
            assert len(result.fibers)==int(item['objects']) and line.max()<=len(result.fibers)
            tag=mode+'_'+arm
            data['cases'][tag]=dict(source=num,n=len(result.fibers),low=cfg.min_width,
                high=cfg.max_width,regions=encode(result.label_image),paths=encode(line),
                matched=measures['matched'],union=measures['union'],digest=item['digest'])
            print(tag,num,len(result.fibers),round(measures['matched'],4),flush=True)
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('validation',type=Path)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError('Enable assertions.')
    payload=extract(args.validation.resolve())
    template=(ROOT/'tools/pilot_template.html.in').read_text(encoding='utf8')
    assert template.count('@@PAYLOAD@@')==1
    view=template.replace('@@PAYLOAD@@',json.dumps(payload,separators=(',',':'),allow_nan=False))
    output=ROOT/'docs/assets/Compare.html'
    if args.write:
        output.write_bytes(view.encode('utf8'))
    assert view.encode('utf8')==output.read_bytes()
    print('Verified 12 recorded outcomes: '+hashlib.sha256(output.read_bytes()).hexdigest())
