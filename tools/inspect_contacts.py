"""Make a local, offline contact viewer for a single grayscale TIFF.
This is an optional Python utility, not a required CellProfiler dependency.
It reruns the engine twice, without loading a CellProfiler pipeline.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import tifffile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "active_plugins"))
from identifyfibers_engine import FiberSettings, analyze_fibers


def export(source, target, min_width=1., max_width=8., length=15., factor=1.):
    if target.suffix.lower() != ".html":
        raise ValueError("Use .html for the output")
    if target.exists():
        raise FileExistsError(target)
    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)
    with tifffile.TiffFile(source) as tf:
        if len(tf.pages) != 1 or len(tf.series) != 1:
            raise ValueError("Select a single 2D TIFF plane")
        if tf.pages[0].photometric != 1:
            raise ValueError("Expected grayscale TIFF with black at zero (MINISBLACK)")
        plane = tf.asarray()
    if plane.ndim != 2 or plane.dtype.kind != 'u' or plane.itemsize not in (1,2):
        raise ValueError("One unsigned 8- or 16-bit grayscale plane required")
    image = plane.astype(np.float32) / np.float32(np.iinfo(plane.dtype).max)
    pixels = plane.astype(plane.dtype.newbyteorder('<'),copy=False).tobytes()
    view = dict(shape=plane.shape,bytes=plane.itemsize,raw=base64.b64encode(pixels).decode())
    for key,method in [('ridge','ridge hysteresis'),('contact','ridge + contact check')]:
        cfg = FiberSettings(tracing_method='fire2d',threshold_method=method,
                            min_width=min_width,max_width=max_width,
                            minimum_length=length,threshold_correction=factor)
        cfg.validate()
        result = analyze_fibers(image,settings=cfg)
        idx = np.flatnonzero(result.label_image)
        tracks = [dict(id=int(f.number),xy=f.coordinates[:,::-1].astype(int).ravel().tolist(),
                       ratio=float(f.shared_centerline_fraction),length=float(f.centerline_length),
                       fit=int(f.contact_refined),warn=int(f.ridge_pair_warning)) for f in result.fibers]
        view[key] = dict(tracks=tracks,index=idx.tolist(),owner=result.label_image.ravel()[idx].tolist())
        print(method,len(tracks))
        del result
    # A content ID avoids writing the original filename, metadata or path into the HTML.
    key = 'field_'+hashlib.sha256(pixels).hexdigest()[:16]
    data = {key:view,'custom':dict(caption='TIFF · '+key[6:],
            note=(f'Campo inteiro · Largura {min_width:g}–{max_width:g} px · '
                  f'Comprimento mínimo {length:g} px · Fator {factor:g}. '
                  'Resultados do motor local. Este arquivo contém a imagem de entrada.'))}
    template = (ROOT/'examples/Contact/Inspect.html').read_text(encoding='utf-8')
    first,body = template.split('/*BEGIN*/')
    _,last = body.split('/*END*/')
    payload = json.dumps(data,allow_nan=False,separators=(',',':'))
    with target.open('x',encoding='utf-8') as output:
        output.write(first + payload + last)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('target', type=Path)
    p.add_argument('--min-width',type=float,default=1.)
    p.add_argument('--max-width',type=float,default=8.)
    p.add_argument('--length',type=float,default=15.)
    p.add_argument('--factor',type=float,default=1.)
    export(**vars(p.parse_args()))
