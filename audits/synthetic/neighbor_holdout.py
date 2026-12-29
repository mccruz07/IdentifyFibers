"""Paired synthetic 3D holdout for a dim bend beside a distinct short emitter.

An asymmetric lateral sigmoid and a displaced axial bump define a spatial
bend. Attenuation is off-center along the primary fiber. A straight fragment
approaches one shoulder obliquely or crosses its projection in a different
focal plane. The disjoint reference centerlines are separated by more than
one apparent FWHM in the anisotropic optical metric. In zero-dose controls
the two arms are separate emitters. At full dose there is no attenuation.

Use the paired source, camera, scoring and controls in confirm.py. Distances
are in micrometers, in ZYX order. Each physical design is a matched block,
with shared arms, background, read noise and incremental shot noise. Compare
within blocks. The 64 volumes are not independent biological replicates.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

if __package__:
    from . import confirm as base
else:
    import confirm as base


FRACTIONS = (0., .05, .15, 1.)
# Angle in degrees, lateral offset amplitude and bend scale, axial pitch,
# lateral and axial optical FWHM, filament FWHM, peak and background counts,
# read SD, shoulder shift and half span in steps, fragment angle and side.
# The first four fragments approach laterally, the others cross in projection.
TABLE = (
    (-12, .56, .84, .17, .28, .55, .16, 160, 6, 1.5,  33, 42,  7,  1),
    ( 23, .63, .70, .29, .31, .77, .17, 410, 4, 2.0, -43, 31, 17, -1),
    ( 49, .49, .76, .21, .35, .70, .19, 280, 9, 2.5,  46, 37, 31, -1),
    ( 68, .71, .94, .25, .27, .62, .15, 110, 3, 1.0, -36, 40, 24,  1),
    ( 92, .65, .83, .31, .32, .76, .18, 230, 8, 2.0,  40, 35, 34, -1),
    (118, .50, .74, .18, .26, .56, .16, 460, 6, 1.5, -47, 29, 52,  1),
    (144, .60, .91, .23, .33, .68, .17, 130, 4, 1.0,  32, 43, 73,  1),
    (171, .69, .68, .27, .30, .64, .18, 320, 7, 2.5, -39, 38, 82, -1),
)


def design(index):
    theta, amp, scale, dz, lat, ax, width, photons, bg, sd, shift, half, phi, side = TABLE[index]
    pitch = np.array([dz, .10, .10])
    rng = np.random.default_rng([902481, index])
    bound = (np.asarray(base.SHAPE)-1)*pitch
    origin = bound/2 + rng.uniform(-.5, .5, 3)*pitch
    theta, phi = np.deg2rad([theta, phi])

    def world(t, y, z):
        return origin + np.column_stack((z, t*np.sin(theta)+y*np.cos(theta),
                                        t*np.cos(theta)-y*np.sin(theta)))

    t = np.arange(-174, 175)*.02
    hub = len(t)//2 + shift
    q = t-t[hub]
    y = amp*np.tanh((q-.20*side)/scale) - .06*q + .06*np.cos(1.3*q)
    z = .45*np.exp(-.5*((q-.55*side)/.75)**2) - .16 + .07*q
    curve = world(t, y, z)
    a, b = hub-half, hub+half
    k = hub+side*half
    if index < 4:
        kind = "lateral"
        s = np.linspace(0., 2., 101)
        stub = world(t[k]-side*s*np.cos(phi), y[k]+side*(.68+s*np.sin(phi)),
                     z[k]+side*.08*s)
    else:
        kind = "depth"
        s = np.linspace(-1., 1., 101)
        stub = world(t[k]+s*np.cos(phi), y[k]-s*np.sin(phi), z[k]-1.02+side*.08*s)
    psf = np.array([ax, lat, lat])
    apparent = np.hypot(psf, width)
    assert cdist(curve/apparent, stub/apparent).min() > 1.
    for p in (curve[:a+1], curve[b:], stub):
        assert base.arc(p)[-1] > base.CFG["min_length"]
    for p in (curve, stub):
        assert np.all(p >= 0.) and np.all(p < bound)
    # Offset the camera seed namespace from the original confirm.py fields.
    return dict(index=index, camera_index=index+100, geometry=kind, pitch=pitch,
                psf_fwhm=psf, filament_fwhm=width, apparent_fwhm=apparent,
                photons=photons, background=bg, read_sd=sd, interval=(a, b),
                curve=curve, stub=stub)


def fields(d):
    for frac, stub, image, refs, middle in base.matched(dict(d, index=d["camera_index"])):
        if frac in FRACTIONS:
            assert image.shape == base.SHAPE and np.isfinite(image).all()
            base.self_test(refs, middle, d["apparent_fwhm"], frac == 0., stub)
            yield frac, stub, image, refs, middle


def self_test():
    """Check only the synthetic experiment and metrics, without a detector."""
    hashes = set()
    for i in range(len(TABLE)):
        d = design(i)
        frames = {}
        for frac, stub, image, refs, middle in fields(d):
            frames[frac, stub] = image
            hashes.add(hashlib.sha256(image.tobytes()).hexdigest())
        for frac in FRACTIONS:
            excess = frames[frac, True]-frames[frac, False]
            assert excess.max() > 0 and excess.min() >= 0
            assert np.array_equal(excess, frames[0., True]-frames[0., False])
        for low, high in zip(FRACTIONS, FRACTIONS[1:]):
            assert np.all(frames[high, False] >= frames[low, False])
    assert len(hashes) == 2*len(TABLE)*len(FRACTIONS)
    print("Generator and metric checks passed for", len(hashes), "volumes")


def run():
    from identifyfibers_engine import __version__
    from identifyfibers_engine.volume import Settings3D, analyze_volume
    settings = Settings3D(**base.CFG)
    rows, designs = [], []
    for i in range(len(TABLE)):
        d = design(i)
        pitch = d["pitch"]
        designs.append({k: v.tolist() if isinstance(v, np.ndarray) else v
                        for k, v in d.items()})
        for frac, stub, image, refs, middle in fields(d):
            gap = frac == 0
            case = ("gap" if gap else f"curve_{round(frac*100):02d}") + ("_stub" if stub else "")
            digest = hashlib.sha256(image.tobytes()).hexdigest()
            start = time.perf_counter()
            r = analyze_volume(image, pitch.copy(), settings)
            elapsed = time.perf_counter()-start
            assert np.all(r.labels[r.centers] > 0)
            assert np.isclose(sum(f["IntensityIntegrated"] for f in r.fibers),
                              image[r.labels>0].sum(dtype=float))
            assert np.isclose(sum(f["Volume_um3"] for f in r.fibers),
                              (r.labels>0).sum()*pitch.prod())
            m = base.score(refs, [f["path"]*pitch for f in r.fibers],
                           [f["PathLength_um"] for f in r.fibers],
                           middle, d["apparent_fwhm"], gap, stub)
            rows.append(dict(case=case, design=i, geometry=d["geometry"], stub=stub,
                             gap=gap, emission_fraction=frac, seconds=elapsed,
                             input_sha256=digest, **m))
    assert len(rows) == len(TABLE)*len(FRACTIONS)*2
    return dict(version=__version__, generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                renderer_sha256=hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest(),
                settings=base.CFG, shape_zyx=base.SHAPE, designs=designs,
                summary=base.aggregate(rows), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        result = run()
        args.out.mkdir(exist_ok=True, parents=True)
        dest = args.out / ("neighbor_holdout_" + result["version"] + ".json")
        dest.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(dest, len(result["rows"]), "volumes")
