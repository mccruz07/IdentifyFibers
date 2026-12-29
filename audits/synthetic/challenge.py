"""Independent synthetic 3D challenge for the frozen RC7 and RC8 engines.

All distances are in micrometers and arrays are Z,Y,X. This is an optical
model, not a measured point-spread function or a biological accuracy study.
The line integral, noise, labels and scoring do not use the detector. Each
design shares geometry and background across matched variants. Emission
levels refer to the line source before blur, sampling, background and noise. The designs
are simulation conditions, not independent biological replicates.

Each reference has a permanent index in its field. Its end caps have an
arc length of one lateral apparent FWHM. A paired reference needs a path
touching both caps without touching another reference's cap. Crossings can
share a central segment. Gap controls count contacts with both disconnected
emitters anywhere, even when their terminal caps were missed.

The matching ellipsoid has semiaxes equal to half the pre-sampling FWHM of
the Gaussian filament convolved with the optical PSF. Scores use original
physical paths and arc-length weights. A one-to-one assignment maximizes
summed bidirectional proximity F1, with zero credit for unmatched tracks.
The length diagnostic uses the plugin's exported PathLength_um only for the
unique pure pairings. End pairing and proximity are distinct measurements.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from scipy.special import ndtr

SHAPE = (19, 83, 83)
PSF_FWHM = np.array([.60, .30, .30])
FILAMENT_FWHM = .18
FWHM = np.hypot(PSF_FWHM, FILAMENT_FWHM)
SIGMA = FWHM / np.sqrt(8 * np.log(2.))
RADIUS = FWHM / 2
SETTINGS = dict(width_min=.10, width_max=.80, min_length=1.5,
                max_angle=35., correction=1., ridge_hysteresis=True)
CASES = ("curve_full", "curve_30", "curve_15", "curve_05", "parallel",
         "faint_parallel", "shallow_x", "separate_depth", "gap", "gap_neighbor",
         "blank")
# Vary axial sampling, XY separation, emission and angle independently
# of fitted measurements. The X angle refers to the separation in projection.
DESIGNS = [
    dict(angle_deg=22.5*i + 7., dz_um=dz, separation_um=sep,
         weak_fraction=dim, x_angle_deg=phi, gap_um=gap,
         z_separation_um=depth, photons=photons)
    for i, (dz, sep, dim, phi, gap, depth, photons) in enumerate([
        (.16, .55, .30, 11., .90, .90, 160),
        (.24, .70, .20, 18., 1.20, 1.15, 240),
        (.20, .60, .40, 14., 1.40, 1., 160),
        (.28, .80, .30, 9., 1.10, 1.20, 240),
        (.24, .55, .40, 21., 1.40, 1.20, 240),
        (.16, .70, .30, 16., 1.10, 1., 240),
        (.28, .60, .20, 12., .90, 1.15, 160),
        (.20, .80, .20, 20., 1.20, .90, 160)])]


def arc(p):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def quadrature(p):
    step = np.linalg.norm(np.diff(p, axis=0), axis=1)
    return (np.r_[0., step] + np.r_[step, 0.]) / 2.


def emit(points, intensity, pitch):
    """Integrate line emission with a separable Z PSF and finite XY pixels.

    An infinite straight line along X with unit emission has unit peak
    in the limit of infinitesimal lateral sampling. The PSF is evaluated
    at each focal plane. Z pitch is not an integration thickness.
    """
    axes = [np.arange(n)*h for n, h in zip(SHAPE, pitch)]
    z = np.exp(-.5*((axes[0][None, :] - points[:, :1])/SIGMA[0])**2)
    xy = []
    for k in (1, 2):
        d = axes[k][None, :] - points[:, k, None]
        w = pitch[k]
        integral = ndtr((d+w/2)/SIGMA[k])-ndtr((d-w/2)/SIGMA[k])
        xy.append(integral * (SIGMA[k]*np.sqrt(2*np.pi)/w))
    kernel = (xy[0][:, :, None]*xy[1][:, None, :]).reshape(len(points), -1)
    weights = intensity * quadrature(points) / (np.sqrt(2*np.pi)*SIGMA[2])
    return ((z.T * weights) @ kernel).reshape(SHAPE)


def generate(index, case):
    """Render one image and return centerlines in the same physical frame."""
    d = DESIGNS[index]
    pitch = np.array([d["dz_um"], .10, .10])
    center = (np.array(SHAPE)-1)*pitch/2
    rng = np.random.default_rng([817635, index])
    center += pitch*rng.uniform(-.5, .5, 3)
    t = np.linspace(-3.2, 3.2, 257)
    theta = np.deg2rad(d["angle_deg"])
    sign = (-1)**index
    phase = rng.uniform(-np.pi/4, np.pi/4)
    z = sign*.38*np.sin(1.24*t + phase)
    y = .54*np.cos(1.08*t + phase) + .12*np.sin(1.8*t)
    refs = []
    field = np.zeros(SHAPE, dtype=float)

    def add(lateral=y, axial=z, strength=1., select=slice(None)):
        x = np.cos(theta)*t - np.sin(theta)*lateral
        v = np.sin(theta)*t + np.cos(theta)*lateral
        p = np.column_stack((axial, v, x))[select] + center
        assert np.all(p >= 0) and np.all(p <= (np.array(SHAPE)-1)*pitch)
        assert arc(p)[-1] > SETTINGS["min_length"]
        emission = np.broadcast_to(strength, t.shape)[select]
        field[:] += emit(p, emission, pitch)
        refs.append(p)

    if case.startswith("curve_"):
        fraction = 1. if case == "curve_full" else int(case[6:])/100.
        # A finite dim plateau with a smooth onset and recovery. A matched
        # blank does not contain the emitter, even outside this segment.
        s = np.clip((np.abs(t-.25*sign) - (.75+.1*(index % 3)))/.30, 0, 1)
        add(strength=fraction + (1-fraction)*(.5-.5*np.cos(np.pi*s)))
    elif case in ("parallel", "faint_parallel"):
        shift = d["separation_um"]/2
        add(y/2-shift, z)
        scale = d["weak_fraction"] if case == "faint_parallel" else 1.
        add(y/2+shift, z, scale)
    elif case in ("shallow_x", "separate_depth"):
        u = t - sign*.35
        slope = np.tan(np.deg2rad(d["x_angle_deg"]/2))
        # Small opposing out-of-plane inclinations in a true crossing.
        # The depth control has the same XY projection and a constant Z gap.
        offset = .055*u if case == "shallow_x" else d["z_separation_um"]/2
        for arm in (-1, 1):
            add(.07*t + arm*slope*u, .22*np.sin(t) + arm*offset)
    elif case in ("gap", "gap_neighbor"):
        gap = d["gap_um"]
        add(select=t <= -gap/2)
        add(select=t >= gap/2)
        if case == "gap_neighbor":
            add(y + d["separation_um"], z, .65, select=np.abs(t) <= 1.1)
    elif case != "blank":
        raise ValueError(case)

    # A spatially varying, nonnegative background shared by matched variants.
    # A Gaussian field is blurred at the PSF scale before exponentiation.
    # Conditional noise includes photon and read components.
    raw = rng.normal(size=SHAPE)
    blur = gaussian_filter(raw, PSF_FWHM/(np.sqrt(8*np.log(2.))*pitch))
    background = 6. * np.exp(.20*(blur-blur.mean())/blur.std() - .20**2/2)
    shot = np.random.default_rng([817636, index])
    read = np.random.default_rng([817637, index])
    image = shot.poisson(background + d["photons"]*field) + read.normal(0., 1., SHAPE)
    return np.maximum(image, 0).astype(np.float32), pitch, refs


def score(refs, curves, lengths, gap):
    """Keep terminal association, whole-path overlap and length errors separate."""
    nr, nc = len(refs), len(curves)
    caps = np.zeros((nr, nc, 2), dtype=bool)
    body = np.zeros((nr, nc), dtype=bool)
    f1 = np.zeros((nr, nc))
    for i, p in enumerate(refs):
        a = arc(p)
        for j, q in enumerate(curves):
            near = cdist(p / RADIUS, q / RADIUS) <= 1.
            hit = near.any(axis=1)
            if not hit.any():
                continue
            body[i, j] = True
            caps[i, j] = hit[a<=FWHM[2]].any(), hit[a>=a[-1]-FWHM[2]].any()
            recall = np.average(hit, weights=quadrature(p))
            precision = np.average(near.any(axis=0), weights=quadrature(q))
            f1[i, j] = 2*recall*precision/(recall+precision)
    mixed = caps.any(axis=2).sum(axis=0)>1
    complete = caps.all(axis=2)
    pure = complete & ~mixed
    paired = pure.any(axis=1)
    seen = caps.any(axis=1).all(axis=1)
    i, j = linear_sum_assignment(-f1)
    errors = []
    for idx in np.flatnonzero(pure.sum(axis=1)==1):
        k = int(np.flatnonzero(pure[idx])[0])
        errors.append(float(lengths[k]/arc(refs[idx])[-1]-1))
    result = dict(
        references=nr, predictions=nc, paired=int(paired.sum()),
        missing_end=int((~seen).sum()),
        split=int((seen & ~complete.any(axis=1)).sum()),
        mixed_only=int((~paired & complete.any(axis=1)).sum()),
        mixed_paths=int(mixed.sum()),
        duplicate=int(np.maximum(pure.sum(axis=1)-1, 0).sum()),
        gap_link=int(gap and (body[0] & body[1]).any()),
        neighbor_link=int(gap and nr==3 and (body[2] & (body[0] | body[1])).any()),
        sum_f1=float(f1[i, j].sum()), length_error_fraction=errors)
    assert sum(result[k] for k in ("paired","missing_end","split","mixed_only")) == nr
    return result


def check_reference(refs, gap):
    lengths = [arc(p)[-1] for p in refs]
    m = score(refs, refs, lengths, gap)
    assert m["paired"] == len(refs) and np.isclose(m["sum_f1"], len(refs))
    assert not (m["mixed_paths"] or m["neighbor_link"] or m["gap_link"])
    assert score(refs, [], [], gap)["missing_end"] == len(refs)
    if gap:
        wrong = np.vstack(refs[:2])
        assert score(refs, [wrong], [arc(wrong)[-1]], gap)["gap_link"] == 1
    if len(refs) >= 2:
        # Swapping endpoints must fail even if every end is visited.
        a, b = (np.array_split(p, 2) for p in refs[:2])
        switched = [np.vstack((a[0], b[1])), np.vstack((b[0], a[1]))]
        m = score(refs, switched, [arc(p)[-1] for p in switched], gap)
        assert m["paired"] == 0 and m["mixed_paths"] == 2
    if refs:
        doubled = [refs[0]]*2
        assert score(refs, doubled, lengths[:1]*2, gap)["duplicate"] == 1
        broken = np.array_split(refs[0], 2)
        assert score(refs, broken, [arc(p)[-1] for p in broken], gap)["split"] == 1


def run():
    from identifyfibers_engine import __version__
    from identifyfibers_engine.volume import analyze_volume, Settings3D
    cfg = Settings3D(**SETTINGS)
    rows, summary = [], {}
    for case in CASES:
        gap = case.startswith("gap")
        totals, errors = {}, []
        for index in range(len(DESIGNS)):
            image, pitch, refs = generate(index, case)
            check_reference(refs, gap)
            start = time.perf_counter()
            result = analyze_volume(image, pitch, cfg)
            seconds = time.perf_counter()-start
            paths = [f["path"]*pitch for f in result.fibers]
            lengths = [f["PathLength_um"] for f in result.fibers]
            assigned = result.labels>0
            assert np.all(assigned[result.centers])
            assert np.isclose(sum(f["IntensityIntegrated"] for f in result.fibers),
                              image[assigned].sum(dtype=float))
            assert np.isclose(sum(f["Volume_um3"] for f in result.fibers),
                              assigned.sum()*pitch.prod())
            m = score(refs, paths, lengths, gap)
            for k, value in m.items():
                if k != "length_error_fraction":
                    totals[k] = totals.get(k, 0) + value
            errors.extend(m["length_error_fraction"])
            rows.append(dict(case=case, design=index, seconds=seconds,
                             input_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
                             ref_lengths_um=[float(arc(ref)[-1]) for ref in refs],
                             **m))
        count = totals["references"] + totals["predictions"]
        summary[case] = dict(
            **totals, symmetric_f1=2*totals["sum_f1"]/count if totals["references"] else None,
            paired_length_n=len(errors),
            median_length_error_fraction=float(np.median(errors)) if errors else None,
            median_abs_length_error_fraction=float(np.median(np.abs(errors))) if errors else None)
    return dict(version=__version__, shape_zyx=SHAPE, psf_fwhm_um=PSF_FWHM.tolist(),
                filament_fwhm_um=FILAMENT_FWHM, designs=DESIGNS, settings=SETTINGS,
                summary=summary, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    result = run()
    target = args.out / ("challenge_" + result["version"] + ".json")
    target.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(target, len(result["rows"]), "fields", sum(r["seconds"] for r in result["rows"]), "analysis s")
