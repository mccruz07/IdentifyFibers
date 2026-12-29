"""Constrain the optional offline export to one, unmodified acquisition."""
import numpy as np
import pytest
import tifffile
from pathlib import Path
from tools.inspect_contacts import export

def test_blank_local_viewer(tmp_path):
    q=tmp_path/'test.tif'
    tifffile.imwrite(q,np.zeros((38,41),np.uint8))
    out=tmp_path/'test.html'
    export(q,out)
    html=out.read_text(encoding='utf-8')
    assert '2B_D9_ROI2.tif' not in html and 'test.tif' not in html
    assert html.count('"tracks":[]')==2
    with pytest.raises(FileExistsError):
        export(q,out)

@pytest.mark.parametrize('shape,dtype',[((64,64,3),np.uint8),((7,64,64),np.uint16),((64,64),np.float32)])
def test_invalid_export(tmp_path,shape,dtype):
    q=tmp_path/'test.tif'
    tifffile.imwrite(q,np.zeros(shape,dtype))
    with pytest.raises(ValueError):
        export(q,tmp_path/'review.html')


def test_inverted_grayscale_is_not_silently_treated_as_bright(tmp_path):
    src=tmp_path/'inverse.tif'
    tifffile.imwrite(src, np.zeros((16,16), np.uint8), photometric='miniswhite')
    with pytest.raises(ValueError, match='MINISBLACK'):
        export(src, tmp_path/'out.html')
