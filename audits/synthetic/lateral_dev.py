"""Probe whether a nearby bright shaft competes with a longitudinal trough."""
from pathlib import Path
import json,sys,hashlib
import numpy as np
if __package__:
    from . import challenge as c
else:
    import challenge as c
from identifyfibers_engine.volume import analyze_volume,Settings3D
from identifyfibers_engine import __version__

def generate(index, neighbor, fraction):
    basis = c.generate
    fields = []
    original = c.emit
    d = c.DESIGNS[index]
    theta = np.deg2rad(d['angle_deg'])
    # Preserve the reference geometry, photon noise and background.
    def emit(points, intensity, pitch):
        result = original(points, intensity, pitch)
        if not fields:
            t = np.linspace(-3.2, 3.2, 257)
            shift = neighbor * np.array([0., np.cos(theta), -np.sin(theta)])
            if fraction:
                stub = points[np.abs(t) <= 1.15] + shift
            else:
                # Gap cases include a third emitter, rendered by the generator.
                return result
            fields.append(stub)
            result += original(stub, np.full(len(stub), .65), pitch)
        return result
    prev = d['separation_um']
    try:
        d['separation_um']=neighbor
        c.emit=emit
        a,p,r = basis(index, f'curve_{fraction:02d}' if fraction else 'gap_neighbor')
    finally:
        d['separation_um']=prev
        c.emit=original
    return a,p,r+fields

if __name__=='__main__':
    rows=[]
    for i in range(8):
        for dist in (.55,.75,1.,1.25):
            for fraction in (0,5,15,30):
                a,p,r = generate(i, dist, fraction)
                out = analyze_volume(a,p,Settings3D(**c.SETTINGS))
                paths=[x['path']*p for x in out.fibers]
                m=c.score(r,paths,[x['PathLength_um'] for x in out.fibers],not fraction)
                assert np.all(out.labels[out.centers]>0)
                rows.append(dict(index=i,distance=dist,fraction=fraction,input_sha256=hashlib.sha256(a.tobytes()).hexdigest(),**m))
    Path(sys.argv[1],f'lateral_{__version__}.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
    for fraction in (0,5,15,30):
        rr=[r for r in rows if r['fraction']==fraction]
        print(fraction, *(sum(x[k] for x in rr) for k in ('references','paired','mixed_paths','split','gap_link','neighbor_link')), [sum(r['paired'] for r in rr if r['distance']==d) for d in (.55,.75,1.,1.25)])
