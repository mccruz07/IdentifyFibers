"""Post-freeze stress test. Both fibers span the entire longitudinal field.

One sinusoidal 3D trajectory fades or has a real missing interval. The
second is a translated copy along Z or along the in-plane transverse axis.
Pair separation refers to the imposed translation in units of the apparent
FWHM in that direction. It is not the shortest distance between curves.
Run the same settings for both implementations. No reference reaches the
analysis routine. This is a synthetic sensitivity analysis only.
"""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
from scipy.spatial.distance import cdist

from . import confirm as base

WIDTH = np.hypot([.60, .30, .30], .18)
FACTORS = (1.25, 2., 3.)
DOSES = (0., .05, .15, 1.)


def geometry(index, direction, factor):
    pitch = np.array([(.20, .25, .30)[index % 3], .1, .1])
    center = (np.array(base.SHAPE)-1)*pitch/2
    rng = np.random.default_rng([372814, index])
    center += rng.uniform(-.5, .5, 3)*pitch
    phi = index*np.pi/6
    u = np.array([0., np.sin(phi), np.cos(phi)])
    v = np.array([0., np.cos(phi), -np.sin(phi)])
    z = np.array([1., 0., 0.])
    t = np.linspace(-3., 3., 241)
    phase = rng.uniform(-np.pi, np.pi)
    curve = (center + np.outer(t, u) + np.outer(.29*np.sin(t+phase), v)
             + np.outer(.22*np.cos(1.2*t-phase), z))
    shift = factor*(z*WIDTH[0] if direction == 'Z' else v*WIDTH[2])
    a, b = curve-shift/2, curve+shift/2
    assert np.min(cdist(a/WIDTH, b/WIDTH)) > 1.
    for line in (a, b):
        assert np.all(line >= pitch) and np.all(line < (np.array(base.SHAPE)-1)*pitch)
    return dict(curve=a, stub=b, interval=(84, 156), apparent_fwhm=WIDTH, pitch=pitch,
                index=index+617, background=5., read_sd=1.5, photons=240.)


def run(check):
    if not check:
        from identifyfibers_engine.volume import Settings3D, analyze_volume
        from identifyfibers_engine import __version__
        settings = Settings3D(**base.CFG)
    rows = []
    for idx in range(6):
        for axis in ('XY','Z'):
            for factor in FACTORS:
                d = geometry(idx, axis, factor)
                if check:
                    continue
                pitch = d['pitch']
                for dose, second, a, refs, middle in base.matched(d):
                    if not second or dose not in DOSES:
                        continue
                    base.self_test(refs, middle, WIDTH, dose == 0., True)
                    res = analyze_volume(a, pitch.copy(), settings)
                    paths = [f['path']*pitch for f in res.fibers]
                    lengths = [f['PathLength_um'] for f in res.fibers]
                    m = base.score(refs, paths, lengths, middle, WIDTH, dose == 0., True)
                    assert np.all(res.labels[res.centers] > 0)
                    assert np.isclose(sum(f['Volume_um3'] for f in res.fibers),
                                      np.count_nonzero(res.labels)*pitch.prod())
                    assert np.isclose(sum(f['IntensityIntegrated'] for f in res.fibers),
                                      a[res.labels > 0].sum(dtype=float))
                    # 'stub' in the shared scorer denotes the full second fiber.
                    rows.append(dict(design=idx, axis=axis, separation=factor,
                                     emission_fraction=dose,
                                     input_sha256=hashlib.sha256(a.tobytes()).hexdigest(),
                                     **m))
    if check:
        return
    assert len(rows) == 144 and len({x['input_sha256'] for x in rows}) == len(rows)
    dest = Path(sys.argv[1]) / f'long_pair_{__version__}.json'
    dest.write_text(json.dumps(dict(
        version=__version__, settings=base.CFG, apparent_fwhm=WIDTH.tolist(),
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        renderer_sha256=hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest(),
        rows=rows), allow_nan=False, indent=2) + '\n')
    print(dest, len(rows))


if __name__ == '__main__':
    run(sys.argv[1]=='--self-test')
