"""Matched-volume confirmation study for a frozen 3D fiber detector.

The physical curve is defined by integration of a unit tangent. Photon
sources are rasterized on a threefold finer lattice in all axes, convolved
with the Gaussian source and optical point spread and integrated over each
lateral camera pixel. Z samples denote focal planes. This forward model
does not simulate any particular instrument.

The two outer sources and their noise realizations are identical within a
design. Every increase in emitted fraction adds independent Poisson draws
from the middle arc. A nonzero fraction defines one continuous emitter.
Zero means two physically separate sources at the same end positions. A
separate short curve is independently added to each matched series. The
same acquisition noise and geometry recur across conditions, so these are
paired simulation controls rather than independent replicates.

All reference coordinates and distances in the JSON are in micrometers,
ordered Z,Y,X, with the first voxel center as origin. Design records contain
the complete curve, the optional stub and inclusive indices of the test
interval. In gap controls the indices are the tips of disjoint emitters.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

SHAPE = (19, 85, 85)
OVERSAMPLE = 3
DS = .025
FRACTIONS = (0., .02, .05, .08, .15, .30, 1.)
CFG = dict(width_min=.10, width_max=.80, min_length=1.50, correction=1.,
           max_angle=35., ridge_hysteresis=True)
# Azimuth, turn and elevation amplitudes in degrees, Z pitch, lateral and
# axial PSF FWHM, filament FWHM, nominal peak, background and read SD in
# photons, half-span in arc steps, shift in arc steps and stub offset.
TABLE = (
    (14, 23, 16, .18, .29, .57, .16, 120, 4, 1.0, 32, -8, .75),
    (42, 31, 19, .24, .33, .74, .21, 300, 9, 2.0, 44, 12, .85),
    (58, 39, 12, .32, .26, .63, .18, 180, 3, 1.5, 26,-13, .72),
    (86, 26, 24, .20, .35, .82, .22, 480, 8, 2.5, 38,  6, .95),
    (97, 34, 10, .30, .32, .66, .19, 450, 4, 1.0, 46,-11, .70),
    (116, 21, 27, .16, .27, .54, .15, 190, 9, 2.0, 28,  8, .83),
    (143, 38, 20, .26, .34, .78, .20, 100, 7, 1.5, 36, -6, .90),
    (167, 30, 14, .22, .30, .62, .16, 320, 3, 2.5, 40, 10, .76),
)


def arc(points):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]


def mass(points):
    steps = np.diff(arc(points))
    return (np.r_[steps, 0.] + np.r_[0., steps]) / 2


def design(index):
    theta, bend, elev, dz, lat, axial, width, photons, bg, sd, half, shift, offset = TABLE[index]
    pitch = np.array([dz, .10, .10])
    rng = np.random.default_rng([421715, index])
    origin = ((np.asarray(SHAPE)-1)/2 + rng.uniform(-.5, .5, 3)) * pitch
    azimuth, turn, elevation = np.deg2rad([theta, bend, elev])
    phase = rng.uniform(-np.pi/3, np.pi/3)
    angles = 2*np.pi*(np.arange(256)+.5-128)/256
    yaw = azimuth + turn*np.sin(angles + phase)
    tilt = elevation*np.cos(angles - phase)
    unit = np.column_stack((np.sin(tilt), np.cos(tilt)*np.sin(yaw),
                            np.cos(tilt)*np.cos(yaw)))
    curve = DS*np.vstack((np.zeros(3), np.cumsum(unit, axis=0)))
    curve += origin - curve[128]
    hub = 128 + shift
    # A laterally displaced neighbor partially spans the same arc.
    stub = curve[hub-42:hub+43].copy()
    stub += (-1)**index * offset * np.array([0., np.cos(azimuth), -np.sin(azimuth)])
    stub[:, 0] += np.linspace(-.12, .12, len(stub))
    fwhm = np.hypot([axial, lat, lat], width)
    ends = (hub-half, hub+half)
    assert cdist(curve/fwhm, stub/fwhm).min() > 1
    assert arc(stub)[-1] > CFG["min_length"]
    for q in (curve, stub):
        assert np.all(q >= 0.) and np.all(q < (np.asarray(SHAPE)-1)*pitch)
    return dict(index=index, pitch=pitch, psf_fwhm=np.array([axial, lat, lat]),
                filament_fwhm=width, apparent_fwhm=fwhm, photons=photons,
                background=bg, read_sd=sd, interval=ends, curve=curve, stub=stub)


def render(p, pitch, apparent):
    """Trilinear flux deposition followed by a finite, normalized optical PSF."""
    up = OVERSAMPLE
    fine = pitch/up
    sigma = apparent / np.sqrt(8*np.log(2.))
    lattice = np.zeros(tuple(up*n for n in SHAPE), dtype=np.float32)
    pos = p/fine + up//2
    low = np.floor(pos).astype(int)
    frac = pos-low
    flux = mass(p)
    for corner in np.ndindex((2, 2, 2)):
        weights = np.prod(np.where(corner, frac, 1.-frac), axis=1)
        np.add.at(lattice, tuple((low+corner).T), flux*weights)
    assert np.isclose(lattice.sum(dtype=float), flux.sum())
    ndi.gaussian_filter(lattice, sigma/fine, output=lattice, mode="constant")
    # Unit peak for an infinite X-directed emitter in the continuous limit.
    planes = lattice[up//2::up].reshape(SHAPE[0], SHAPE[1], up, SHAPE[2], up)
    return planes.mean(axis=(2, 4), dtype=float) * (2*np.pi*sigma[0]*sigma[1]/fine.prod())


def matched(d):
    curve, stub = d["curve"], d["stub"]
    a, b = d["interval"]
    left, middle, right = curve[:a+1], curve[a:b+1], curve[b:]

    def photons(p):
        return d["photons"] * render(p, d["pitch"], d["apparent_fwhm"])

    rng = np.random.default_rng([421716, d["index"]])
    z, y, x = np.ogrid[-1:1:complex(SHAPE[0]), -1:1:complex(SHAPE[1]),
                       -1:1:complex(SHAPE[2])]
    background = d["background"]*(1 + .2*x - .1*z + .15*np.cos(np.pi*y))
    observed = rng.poisson(background + photons(left) + photons(right)).astype(float)
    observed += rng.normal(0., d["read_sd"], SHAPE)
    neighbor = rng.poisson(.6*photons(stub))
    interval = photons(middle)
    previous = 0.
    for fraction in FRACTIONS:
        observed += rng.poisson((fraction-previous)*interval)
        previous = fraction
        for with_stub in (False, True):
            frame = observed + neighbor if with_stub else observed
            # Camera offset and digitization. Primary dose is specified before
            # blur, sampling, offset, background and counting statistics.
            image = np.clip(np.rint(frame+32), 0, 4095).astype(np.float32)
            refs = [curve] if fraction else [left, right]
            if with_stub:
                refs.append(stub)
            yield fraction, with_stub, image, refs, middle


def score(refs, pred, lengths, middle, fwhm, gap, stub):
    """Test both caps, exclusive identity and central interval trajectory.

    A single trajectory visiting both caps and no other reference's tube
    earns a pair. A cap spans one lateral apparent FWHM in arc length.
    The matching ellipsoid has the apparent half widths as semiaxes. Gap
    and stub links require contact anywhere on both distinct emitters.
    Report signed length error only for a unique pure primary prediction.
    """
    nr, nc = len(refs), len(pred)
    radius = fwhm/2
    caps = np.zeros((nr, nc, 2), bool)
    touches = np.zeros((nr, nc), bool)
    scores = np.zeros((nr, nc))
    for i, ref in enumerate(refs):
        s = arc(ref)
        for j, p in enumerate(pred):
            close = cdist(ref/radius, p/radius) <= 1
            if not close.any():
                continue
            hit = close.any(axis=1)
            touches[i, j] = True
            caps[i, j] = hit[s<=fwhm[2]].any(), hit[s>=s[-1]-fwhm[2]].any()
            recall = np.average(hit, weights=mass(ref))
            precision = np.average(close.any(axis=0), weights=mass(p))
            scores[i, j] = 2*precision*recall/(precision+recall)
    mixed = touches.sum(axis=0) > 1
    full = caps.all(axis=2)
    pure = full & ~mixed
    paired = pure.any(axis=1)
    ii, jj = linear_sum_assignment(-scores)
    seen = caps.any(axis=1).all(axis=1)
    mid = len(middle)//2
    mid_hit, coverage, error = False, 0., None
    for j, p in enumerate(pred):
        close = (cdist(middle/radius, p/radius) <= 1).any(axis=1)
        if gap:
            mid_hit |= bool(close[mid])
        elif pure[0, j]:
            mid_hit |= bool(close[mid])
            coverage = max(coverage, float(np.average(close, weights=mass(middle))))
            if pure[0].sum() == 1:
                error = float(lengths[j]/arc(refs[0])[-1]-1)
    return dict(references=nr, predictions=nc, paired=int(paired.sum()),
                primary_paired=None if gap else int(paired[0]),
                stub_paired=int(paired[-1]) if stub else None,
                missing_end=int((~seen).sum()),
                split=int((seen & ~full.any(axis=1)).sum()),
                mixed_only=int((~paired & full.any(axis=1)).sum()),
                mixed_paths=int(mixed.sum()),
                duplicates=int(np.maximum(pure.sum(axis=1)-1, 0).sum()),
                gap_link=int(gap and (touches[0] & touches[1]).any()),
                stub_link=int(stub and (touches[-1] & touches[:-1].any(axis=0)).any()),
                through_middle=None if gap else int(mid_hit),
                gap_center_hit=int(mid_hit) if gap else None,
                interval_recall=None if gap else coverage,
                primary_length_error_fraction=error,
                sum_f1=float(scores[ii, jj].sum()))


def self_test(refs, middle, fwhm, gap, stub):
    def evaluate(paths):
        return score(refs, paths, [arc(p)[-1] for p in paths], middle, fwhm, gap, stub)
    exact = evaluate(refs)
    assert exact["paired"] == len(refs) and np.isclose(exact["sum_f1"], len(refs))
    assert exact["gap_link"] == exact["stub_link"] == 0
    assert evaluate([])["missing_end"] == len(refs)
    assert evaluate([refs[0], refs[0]])["duplicates"] == 1
    if gap:
        assert exact["gap_center_hit"] == 0
        assert evaluate([np.vstack(refs[:2])])["gap_link"] == 1
    else:
        assert exact["through_middle"] and exact["interval_recall"] == 1.
        assert evaluate(np.array_split(refs[0], 2))["split"] == 1
    if stub:
        assert evaluate([np.vstack([refs[0], refs[-1]])])["stub_link"] == 1


def aggregate(rows):
    result = {}
    for case in dict.fromkeys(row["case"] for row in rows):
        group = [row for row in rows if row["case"] == case]
        totals = {}
        for key in ("references", "predictions", "paired", "primary_paired", "stub_paired",
                    "mixed_paths", "split", "mixed_only", "missing_end", "duplicates",
                    "gap_link", "stub_link", "through_middle", "gap_center_hit"):
            totals[key] = None if group[0][key] is None else sum(row[key] for row in group)
        assert totals["paired"] + totals["mixed_only"] + totals["split"] + totals["missing_end"] == totals["references"]
        errors = [r["primary_length_error_fraction"] for r in group
                  if r["primary_length_error_fraction"] is not None]
        result[case] = dict(
            fields=len(group), **totals,
            symmetric_f1=2*sum(r["sum_f1"] for r in group)/(totals["references"]+totals["predictions"]),
            mean_interval_recall=None if group[0]["gap"] else float(np.mean([r["interval_recall"] for r in group])),
            primary_length_n=len(errors),
            median_abs_length_error_fraction=float(np.median(np.abs(errors))) if errors else None)
    return result


def run():
    from identifyfibers_engine import __version__
    from identifyfibers_engine.volume import Settings3D, analyze_volume
    settings = Settings3D(**CFG)
    rows, designs = [], []
    for index in range(len(TABLE)):
        d = design(index)
        pitch = d["pitch"]
        designs.append({k: x.tolist() if isinstance(x, np.ndarray) else x
                        for k, x in d.items()})
        for frac, stub, image, refs, middle in matched(d):
            gap = frac == 0
            case = ("gap" if gap else f"curve_{round(frac*100):02d}") + ("_stub" if stub else "")
            self_test(refs, middle, d["apparent_fwhm"], gap, stub)
            start = time.perf_counter()
            r = analyze_volume(image, pitch, settings)
            elapsed = time.perf_counter()-start
            assert np.all(r.labels[r.centers] > 0)
            assert np.isclose(sum(f["IntensityIntegrated"] for f in r.fibers),
                              image[r.labels>0].sum(dtype=float))
            assert np.isclose(sum(f["Volume_um3"] for f in r.fibers),
                              (r.labels>0).sum()*pitch.prod())
            m = score(refs, [f["path"]*pitch for f in r.fibers],
                      [f["PathLength_um"] for f in r.fibers], middle,
                      d["apparent_fwhm"], gap, stub)
            rows.append(dict(case=case, design=index, stub=stub, gap=gap,
                             emission_fraction=frac, seconds=elapsed,
                             input_sha256=hashlib.sha256(image.tobytes()).hexdigest(), **m))
    return dict(version=__version__, generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                settings=CFG, shape_zyx=SHAPE, designs=designs,
                summary=aggregate(rows), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.out.mkdir(exist_ok=True, parents=True)
    dest = args.out / ("confirm_" + result["version"] + ".json")
    dest.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(dest, len(result["rows"]), "volumes")
