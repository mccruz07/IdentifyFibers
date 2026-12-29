"""The optional review tool must report ID conflicts without editing pixels."""
import base64
import csv
import numpy as np
import pytest
import tifffile
from tools import compare_traces as c


def test_sparse_intersections_include_background():
    a=np.array([[0,1,1,2],[0,1,1,2]])
    b=np.array([[3,0,2,2],[0,1,2,2]])
    assert c.intersections(a,b)==[(0,3,1),(1,0,1),(1,1,1),(1,2,2),(2,2,2)]
    with pytest.raises(ValueError):c.intersections(a,-b)
    with pytest.raises(ValueError):c.intersections(a,b[:1])
    large=np.array([[65535,0],[0,250000]])
    assert c.intersections(large,large)==[(65535,65535,1),(250000,250000,1)]


@pytest.mark.parametrize('n',[1,2,31,94])
def test_exact_packed_region_roundtrip(n):
    a=np.random.default_rng(n).integers(0,100000,(n,n))
    a[::2]=0
    out=np.zeros_like(a)
    for start,count,label in np.frombuffer(base64.b64decode(c.spans(a)),dtype='<u4').reshape(-1,3):
        out.ravel()[start:start+count]=label
    np.testing.assert_array_equal(a,out)


def test_one_site_shared_by_three_paths_and_a_repeated_endpoint():
    labels=np.array([[[1,1,1],[2,1,2],[3,3,3]]])
    paths=[np.array([[0,0],[1,1],[0,0]]),np.array([[1,0],[1,1],[1,2]]),
           np.array([[2,0],[1,1],[2,2]])]
    ref=labels.copy()
    info=c.view(labels,paths,[1.,2.,3.],'test')
    assert info['shared']==[[0,1,1,1,[1,2,3]]]
    assert [r['shared'] for r in info['records']]==[1,1,1]
    assert [r['foreign'] for r in info['records']]==[0,1,1]
    assert [r['centers'] for r in info['records']]==[2,3,3]
    np.testing.assert_array_equal(labels,ref)


@pytest.mark.parametrize('kind',['uint8','uint16','float32'])
def test_read_tiff_dimensions_and_scaling(tmp_path,kind):
    p=tmp_path/'a.tif'
    a=np.arange(48,dtype=kind).reshape(3,4,4)
    tifffile.imwrite(p,a,photometric='minisblack',metadata={'axes':'ZYX'})
    with pytest.raises(ValueError):c.read_tiff(p,None)
    x=c.read_tiff(p,[1,1,1])
    factor=1 if 'float' in kind else np.iinfo(a.dtype).max
    np.testing.assert_allclose(x,a.astype(float)/factor,rtol=1.e-7)
    tifffile.imwrite(p,a,photometric='minisblack',metadata={'axes':'CYX'})
    with pytest.raises(ValueError):c.read_tiff(p,[1,1,1])


def test_rgb_and_nonfinite_rejected(tmp_path):
    p=tmp_path/'a.tif'
    tifffile.imwrite(p,np.zeros((5,7,3),'u1'),photometric='rgb')
    with pytest.raises(ValueError):c.read_tiff(p,None)
    with pytest.raises(ValueError):c.read_tiff(p,[1,1,1])
    tifffile.imwrite(p,np.full((5,7),np.nan,'f4'))
    with pytest.raises(ValueError):c.read_tiff(p,None)


@pytest.mark.parametrize('vol',[False,True])
def test_empty_image_is_valid_and_output_not_replaced(tmp_path,vol):
    x=np.zeros((5,21,24) if vol else (21,24),'f4')
    params=dict(spacing=[1.,1.,1.] if vol else None,width=[1.,2.],length=3.,correction=1.,
                angle=35.,reference='Ridge hysteresis')
    data=c.assemble(x,params)
    assert not data['intersections']
    out=tmp_path/'out'
    c.write(out,data)
    assert '/*PAYLOAD*/null' not in (out/'Inspect.html').read_text(encoding='utf8')
    for tab in ('Overlaps','Regions','SharedCenters'):
        with (out/(tab+'.csv')).open() as f: assert list(csv.DictReader(f))==[]
    with pytest.raises(FileExistsError):c.write(out,data)


@pytest.mark.parametrize('length',['0','0.1','-1','nan','inf'])
def test_length_cli_matches_native(tmp_path,monkeypatch,length):
    image=tmp_path/'empty.tif'
    tifffile.imwrite(image,np.zeros((13,17),'u1'))
    out=tmp_path/'review'
    monkeypatch.setattr(c.sys,'argv',['compare_traces',str(image),str(out),'--width','1','8','--length',length])
    if np.isfinite(float(length)) and float(length)>=0:
        c.main()
        assert (out/'Inspect.html').is_file()
    else:
        with pytest.raises(SystemExit):c.main()
        assert not out.exists()
