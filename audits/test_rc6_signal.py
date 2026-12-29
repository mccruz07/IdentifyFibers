"""Regression checks for raw-signal support and exclusive region measurements."""
from dataclasses import replace
import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine import volume
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.directional import foreground_support

CFG = FiberSettings(tracing_method='fire2d',threshold_method='ridge hysteresis')

def test_raw_support_empty_flat_and_two_level():
    a=np.zeros((11,17),np.float32)
    roi=np.ones_like(a,bool)
    assert not foreground_support(a,roi).any()
    assert not foreground_support(a,~roi).any()
    a[4:7]=1
    np.testing.assert_array_equal(foreground_support(a,roi),a>0)

@pytest.mark.parametrize('width',[1,2,4])
def test_dark_valley_survives_closing_and_signal_is_conserved(width):
    a=np.zeros((80,112),np.float32)
    a[29:33,8:99]=1
    a[33+width:37+width,8:99]=1
    r=analyze_fibers(a,settings=replace(CFG,closing_radius=3))
    assert not r.binary_mask[33:33+width].any()
    assert len(r.fibers)==2
    assert np.isclose(sum(f.intensity_integrated for f in r.fibers),
                      a[r.label_image>0].sum())
    for f in r.fibers:
        assert a[tuple(f.coordinates.T)].all()

def test_support_polarity_gain_roi_and_external_input():
    a=np.zeros((96,128),np.float32)
    a[32:35,10:115]=1
    valid=np.ones_like(a,bool)
    valid[:,62:70]=False
    ref=analyze_fibers(a,settings=CFG,mask=valid)
    assert len(ref.fibers)==2
    b=2-a
    b[~valid]=np.nan
    dark=analyze_fibers(b,mask=valid,settings=replace(CFG,polarity='dark'))
    np.testing.assert_array_equal(ref.binary_mask,dark.binary_mask)
    external=np.zeros_like(valid)
    external[52:55,10:115]=True
    out=analyze_fibers(a,settings=CFG,segmentation_mask=external)
    np.testing.assert_array_equal(out.binary_mask,external)

@pytest.mark.parametrize('pitch',[(2.,1.,1.),(.2,.4,.4),(1.,1.,1.)])
@pytest.mark.parametrize('shape',[(13,25,40),(2,40,3),(7,3,5)])
def test_blocked_contrast_support_equals_entire_volume(monkeypatch,pitch,shape):
    cfg=volume.Settings3D(1.,8.,15.,ridge_hysteresis=True)
    rng=np.random.default_rng(777)
    pitch=np.array(pitch)
    size=2*np.ceil(np.sqrt(cfg.width_min*cfg.width_max)/2/pitch).astype(int)+1
    a=rng.normal(size=shape).astype(np.float32)
    valid=rng.random(shape)>.6
    high=ndi.maximum_filter(np.where(valid,a,-np.inf),size=size)
    low=ndi.minimum_filter(np.where(valid,a,np.inf),size=size)
    expected=valid&(a>0)&((high-a)<=(a-low))
    for n in (1,2,4,100):
        monkeypatch.setattr(volume,'_SMOOTH_VOXELS',n*shape[1]*shape[2])
        np.testing.assert_array_equal(volume._bright_side(a,0.,valid,pitch,cfg),expected)

def test_three_dimensional_support_and_unchanged_binary():
    z,y,x=np.indices((13,41,81))
    pitch=np.array([2.,1.,1.])
    cfg=volume.Settings3D(1.,8.,15.,ridge_hysteresis=True)
    tube=((2*(z-6))**2+(y-20)**2<=4)&(x>8)&(x<72)
    pair=tube | (((2*(z-6))**2+(y-27)**2<=4)&(x>8)&(x<72))
    orig=volume.analyze_volume(pair.astype(float),pitch,cfg)
    bright=volume.analyze_volume(300+900.*pair,pitch,cfg)
    assert len(orig.fibers)==2
    np.testing.assert_array_equal(orig.labels,bright.labels)
    assert not volume.analyze_volume(np.ones_like(pair,float),pitch,cfg).fibers
    a=volume.analyze_volume(pair,pitch,cfg,binary=pair)
    b=volume.analyze_volume(pair,pitch,replace(cfg,ridge_hysteresis=False),binary=pair)
    np.testing.assert_array_equal(a.labels,b.labels)
    assert all(np.array_equal(f["path"],g["path"]) for f,g in zip(a.fibers,b.fibers))
    clip=volume.analyze_volume(tube,pitch,cfg,mask=x!=40)
    assert len(clip.fibers)==2 and not clip.labels[:,:,40].any()

@pytest.mark.parametrize('axis',[0,1])
def test_dense_lines_can_fill_contrast_distribution(axis):
    image=np.zeros((128,128),np.float32)
    for y in range(4,126,8):
        image[y-1:y+2,10:118]=1
    if axis:
        image=image.T.copy()
    result=analyze_fibers(image,settings=CFG)
    assert len(result.fibers)==16
    for f in result.fibers:
        assert np.ptp(f.coordinates[:,1-axis])>100
        assert np.ptp(f.coordinates[:,axis])<=2

@pytest.mark.parametrize('shape',[(3,30),(7,3),(20,20),(128,128)])
def test_dense_exception_does_not_override_blank_or_independent_noise(shape):
    rng=np.random.default_rng(908)
    for image in (np.zeros(shape),rng.normal(size=shape),rng.poisson(.1,shape)):
        assert not analyze_fibers(image,settings=CFG).fibers
