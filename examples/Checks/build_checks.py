"""Create reproducible teaching samples for the optional revision-17 controls.

Use the CellProfiler 4.2.8 development environment, with the root of the
IdentifyFibers package in place. These generated images are not validation data.
"""
from pathlib import Path
import sys
import numpy as np
import tifffile

DEST = Path(__file__).resolve().parent
ROOT = DEST.parents[1]
sys.path[:0] = [str(ROOT/'active_plugins'), str(ROOT)]

def slides():
    y, x = np.indices((129,129),dtype=float)-64
    def band(d, t, sigma, end=48):
        return np.exp(-.5*(d**2+np.maximum(abs(t)-end,0)**2)/sigma**2)
    def cross(theta,rot):
        angle=np.radians(theta/2)
        a,b=np.sin(angle),np.cos(angle)
        z=np.radians(rot)
        Y,X=y*np.cos(z)-x*np.sin(z), x*np.cos(z)+y*np.sin(z)
        return (band(Y*b-X*a,X*b+Y*a,1.65) + .8*band(Y*b+X*a,X*b-Y*a,1.65))
    yield 'Crossings', np.block([[cross(i,j) for i in (15,30,45,60)] for j in (0,15,30,45)])
    g=band(y,x,1.5)
    pair=[]
    for residual in (.0,.02,.05,.1,.2):
        pair.append(g*np.where(abs(x)<=5,residual,1.))
    yield 'Tips', np.concatenate([q[48:81] for q in pair])
    yy, xx = np.indices((88,128))
    t = xx - 64
    mid = 44+10*np.cos(t*np.pi/42.)
    width = 4.5+.8*np.sin(t*np.pi/34.)
    both = sum(np.exp(-.5*((yy-mid+side*width/2)/1.3)**2) for side in (-1,1))
    both[abs(t)>42] = 0.
    yield 'Neighbors',both

def depth():
    from audits.synthetic.stress import emit
    t=np.linspace(0.,1.,161)
    curve=np.column_stack((2+20*t,5+2*np.sin(t*2*np.pi),3+18*t))
    shape=(33,56,96)
    axes=[np.arange(n)*d for n,d in zip(shape,(.75,.25,.25))]
    raw=sum(emit(curve+[0,off,0],1.,1.,axes) for off in (0.,3.))
    raw*=np.exp(-np.log(40)*(axes[0]-2)/20)[:,None,None]
    return raw+.015+np.random.default_rng(1).normal(0,.005,shape)

def write_images(folder):
    for dim in ('2D','3D'):
        (folder/dim/'input').mkdir(parents=True,exist_ok=True)
    for name, im in slides():
        tifffile.imwrite(folder/'2D/input'/(name+'.tif'),np.rint(65535*im/im.max()).astype('uint16'),
                         photometric='minisblack',metadata=None)
    im=depth()
    im=np.clip(im,0,None)
    tifffile.imwrite(folder/'3D/input/Depth.ome.tif',np.rint(65535*im/im.max()).astype('uint16'),
                      photometric='minisblack',ome=True,compression='deflate',
                      metadata={'axes':'ZYX','PhysicalSizeZ':.75,'PhysicalSizeX':.25,'PhysicalSizeY':.25,
                                'PhysicalSizeZUnit':'µm','PhysicalSizeXUnit':'µm','PhysicalSizeYUnit':'µm'})

def pipelines(folder):
    from cellprofiler_core.preferences import set_headless,set_plugin_directory
    set_headless()
    set_plugin_directory(str(ROOT/'active_plugins'),globally=False)
    from cellprofiler_core.pipeline import Pipeline
    planar=('refine_junctions','bridge_gaps','protect_valleys')
    for filename, fields in [('Reference',()),('Junctions',planar[:1]),('Otsu',()),('Gaps',planar[1:2]),
                             ('Valleys',planar[2:]),('Combined',planar),
                             ('Continuity',()),('Depth',('depth_correction',))]:
        volume=filename in ('Continuity','Depth')
        p=Pipeline()
        p.load(str(ROOT/'demo'/('Fiber3D_continuity.cppipe' if volume else 'Fiber2D_ridge.cppipe')))
        m=p.modules()[4]
        assert m.module_name=='IdentifyFibers' and m.variable_revision_number==18
        m.show_advanced.value=True
        m.use_fft.value=False
        if filename in ("Otsu","Gaps"):
            m.threshold_method.value = "Otsu"
        if volume:
            p.modules()[2].z.value_text='3.0'
            m.vol_min.value=.5
            m.vol_max.value=2.
            m.vol_length.value=3.
        for field in fields:
            getattr(m,field).value=True
        with (folder/('3D' if volume else '2D')/(filename+'.cppipe')).open('w',encoding='utf8',newline='\n') as f:
            p.dump(f,save_image_plane_details=False)

if __name__=='__main__':
    directory=Path(sys.argv[1]) if len(sys.argv)>1 else DEST
    write_images(directory)
    pipelines(directory)
