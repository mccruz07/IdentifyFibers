"""Compare native modes on one grayscale TIFF without a GUI or server.

Use --help for units and formats. The report contains a display copy of your
image and exact regions and centerlines. Keep it private if the source is private.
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
from identifyfibers_engine import __version__, FiberSettings, analyze_fibers
from identifyfibers_engine import volume


def read_tiff(src,spacing):
    with tifffile.TiffFile(src) as t:
        if len(t.series)!=1:
            raise ValueError('Select a TIFF with a single image series.')
        series=t.series[0]
        want=('ZYX','QYX','IYX') if spacing is not None else ('YX',)
        if series.axes not in want or series.pages[0].photometric!=1:
            raise ValueError('Expected bright features in a grayscale YX image or one ZYX stack with --spacing Z Y X. Found '+series.axes)
        if len(series.shape)==3 and series.shape[0]<2:
            raise ValueError('At least two Z planes are needed.')
        dt=series.dtype
        if not (dt.kind=='u' and dt.itemsize<=2 or dt.kind=='f'):
            raise ValueError('Use uint8, uint16 or a floating-point TIFF.')
        x=series.asarray().astype(np.float32)
    if dt.kind=='u':
        x/=np.iinfo(dt).max
    if not np.isfinite(x).all():
        raise ValueError('Non-finite intensities. Export one finite channel.')
    return x


def pack(buf):
    return base64.b64encode(np.ascontiguousarray(buf).tobytes()).decode('ascii')


def spans(plane):
    """Value runs starting at the first nonzero of each ID. Runs can wrap rows."""
    data=plane.ravel()
    if not data.size:return ''
    boundaries=np.r_[0,np.flatnonzero(data[:-1]!=data[1:])+1,data.size]
    start=boundaries[:-1]
    ids=data[start]
    entries=np.column_stack([start,np.diff(boundaries),ids])[ids>0]
    return pack(entries.astype('<u4'))


def intersections(left,right):
    """Sparse exact counts. Zero on either side is background. Exclude (0,0)."""
    if left.shape!=right.shape:raise ValueError('Different shapes')
    if left.min()<0 or right.min()<0:raise ValueError('Labels must be nonnegative')
    base=int(right.max())+1
    counts={}
    for a,b in zip(left,right):
        foreground=(a!=0)|(b!=0)
        keys=a[foreground].astype(np.int64)*base+b[foreground]
        values,numbers=np.unique(keys,return_counts=True)
        for value,n in zip(values,numbers):
            pair=divmod(int(value),base)
            counts[pair]=counts.get(pair,0)+int(n)
    return sorted((i,j,n) for (i,j),n in counts.items())


def view(labels,paths,lengths,title):
    counts=np.bincount(labels.ravel())
    if len(counts)!=len(paths)+1 or np.any(counts[1:]==0):
        raise ValueError('Region IDs and paths differ.')
    records=[]
    sites=[]
    if len(paths)!=len(lengths):raise ValueError("Missing length")
    for i,(p,length) in enumerate(zip(paths,lengths),1):
        if p.shape[1]==2:p=np.column_stack([np.zeros(len(p),int),p])
        p=np.asarray(p,int)
        center=np.unique(np.ravel_multi_index(p.T,labels.shape))
        sites.append(center)
        owners=labels.ravel()[center]
        records.append(dict(id=i,size=int(counts[i]),length=float(length),centers=len(center),
                            shared=0,foreign=int(np.count_nonzero((owners>0)&(owners!=i))),
                            background=int(np.count_nonzero(owners==0)),z=int(p[len(p)//2,0]),
                            path=p.tolist()))
    shared=[]
    if sites:
        flat=np.concatenate(sites)
        ids=np.repeat(np.arange(1,len(sites)+1),[len(c) for c in sites])
        ordered=np.argsort(flat,kind='stable')
        unique,first,mass=np.unique(flat[ordered],return_index=True,return_counts=True)
        for group in np.flatnonzero(mass>1):
            start=first[group]
            trace_ids=ids[ordered[start:start+mass[group]]].tolist()
            for i in trace_ids:
                records[i-1]['shared']+=1
            place=[int(x) for x in np.unravel_index(unique[group],labels.shape)]
            shared.append([*place,int(labels.ravel()[unique[group]]),trace_ids])
    return dict(title=title,records=records,regions=[spans(a) for a in labels],shared=shared)


def native(image,params,alternate):
    if image.ndim==2:
        name=params.get('comparison', 'Ridge + transverse support') if alternate else params['reference']
        cfg=FiberSettings(tracing_method='fire2d',threshold_method=name.lower(),
                          min_width=params['width'][0],max_width=params['width'][1],
                          minimum_length=params['length'],threshold_correction=params['correction'],
                          crossing_max_angle=params['angle'])
        result=analyze_fibers(image,settings=cfg)
        labels=result.label_image[None]
        paths=[f.coordinates for f in result.fibers]
        lengths=[f.centerline_length for f in result.fibers]
    else:
        name='Sato + continuity' if alternate else 'Sato + ridge hysteresis'
        cfg=volume.Settings3D(width_min=params['width'][0],width_max=params['width'][1],
                              min_length=params['length'],max_angle=params['angle'],correction=params['correction'],
                              ridge_hysteresis=True,continuity=alternate)
        result=volume.analyze_volume(image,np.array(params['spacing'],float),cfg)
        labels=result.labels
        paths=[f['path'] for f in result.fibers]
        lengths=[f['PathLength_um'] for f in result.fibers]
    return labels,view(labels,paths,lengths,name)


def assemble(image,params):
    orig=image[None] if image.ndim==2 else image
    if not np.isfinite(orig).all():
        raise ValueError("The preview needs a TIFF with finite intensities.")
    low,high=float(orig.min()),float(orig.max())
    display=[pack(np.rint((slice_.astype(float)-low)*255/(high-low if high>low else 1)).clip(0,255).astype('u1')) for slice_ in orig]
    left,one=native(image,params,False)
    right,two=native(image,params,True)
    table=intersections(left,right)
    for j,mode in enumerate([one,two]):
        conserved=np.bincount([t[j] for t in table],weights=[t[2] for t in table],minlength=len(mode['records'])+1)
        if [r['size'] for r in mode['records']]!=list(conserved[1:]):
            raise RuntimeError('Inconsistent region sums')
    return dict(version=__version__,shape=list(orig.shape),params=params,display=display,
                range=[low,high],modes=[one,two],intersections=table,
                input_float32_sha256=hashlib.sha256(image.tobytes()).hexdigest())


def write(out,data):
    payload=json.dumps(data,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    page=Path(__file__).with_name('compare_traces.template').read_text(encoding='utf-8')
    if page.count('/*PAYLOAD*/null')!=1:raise ValueError('The HTML template is missing or incomplete.')
    out.mkdir(parents=True,exist_ok=False)
    with (out/'Regions.csv').open('x',newline='',encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['Mode','ID','Size','PathLength','CenterSites','SharedCenterSites','CentersInOtherRegions','CentersInBackground'])
        for mode in data['modes']:
            for r in mode['records']:
                w.writerow([mode['title']]+[r[k] for k in ('id','size','length','centers','shared','foreign','background')])
    with (out/'SharedCenters.csv').open('x',newline='',encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['Mode','Z','Y','X','OwnerID','TraceIDs'])
        for mode in data['modes']:
            for z,y,x,owner,ids in mode['shared']:
                w.writerow([mode['title'],z,y,x,owner,' '.join(map(str,ids))])
    with (out/'Overlaps.csv').open('x',newline='',encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['ReferenceID','AlternativeID','SharedSites'])
        w.writerows(data['intersections'])
    info={k:v for k,v in data.items() if k not in ('display','modes','intersections')}
    info.update(modes=[m['title'] for m in data['modes']],unit='px' if data['params']['spacing'] is None else 'um')
    (out/'Settings.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    (out/'Inspect.html').write_text(page.replace('/*PAYLOAD*/null',payload),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path,help='New folder for the report and tables')
    p.add_argument('--spacing',nargs=3,type=float,metavar=('Z','Y','X'),help='Required for 3D, in micrometers. Unnamed page stacks are interpreted as ZYX.')
    p.add_argument('--width',nargs=2,type=float,metavar=('MIN','MAX'),required=True,help='Expected widths in pixels (2D) or micrometers (3D)')
    p.add_argument('--length',type=float,required=True,help='Minimum path length, same units as width')
    p.add_argument('--correction',type=float,default=1.)
    p.add_argument('--angle',type=float,default=35.)
    p.add_argument('--contact',action='store_true',help='In 2D use Ridge + contact check as reference')
    p.add_argument('--tracks',action='store_true',help='Compare Coherence hysteresis with Oriented tracks in 2D')
    a=p.parse_args()
    if a.tracks and (a.contact or a.spacing is not None):
        p.error('--tracks is for 2D only and selects both methods.')
    if a.output.exists():p.error('Output already exists. Choose a new folder.')
    if a.contact and a.spacing is not None:p.error('--contact applies to 2D only.')
    numbers=a.width+[a.correction]+(a.spacing or [])
    if not np.isfinite(a.length) or a.length<0:
        p.error('Minimum length must be finite and nonnegative.')
    if not all(np.isfinite(q) and q>0 for q in numbers) or a.width[0]>a.width[1] or not 0<=a.angle<=90:
        p.error('Use positive, finite, ordered widths, positive spacing and correction, and an angle in [0,90].')
    ref=('Sato + ridge hysteresis' if a.spacing else ('Ridge + contact check' if a.contact else 'Ridge hysteresis'))
    params=dict(width=a.width,length=a.length,spacing=a.spacing,angle=a.angle,correction=a.correction,reference=ref)
    if a.tracks:
        params.update(reference='Coherence hysteresis', comparison='Oriented tracks')
    try:
        image=read_tiff(a.input,a.spacing)
        report=assemble(image,params)
        write(a.output,report)
        print('Objects by method:',*[len(m['records']) for m in report['modes']])
        print('Open Inspect.html locally. It contains a display copy of your data.')
    except (OSError,ValueError) as exc:
        p.error(str(exc))

if __name__=='__main__':main()
