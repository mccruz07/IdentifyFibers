"""Independent geometries for the RC6 / RC7 Ridge hysteresis comparison.

Distances use one lateral pixel as unit. Rendering integrates a continuous
Gaussian line-spread function over a sampled 3D or 2D centerline. A Gaussian
has infinite tails. The gap cases contain two distinct emitters with a
finite gap between their endpoints, observed after optical spread and noise.
The paired positive controls have a continuously emitting dim middle.
The stub is an additional, independent short emitter above the length limit.
No threshold, route or geometry from the plugin is used for generation.

Half the emitting line's apparent FWHM is the matching radius. An end cap
contains centerline samples within one FWHM of an end in physical arc length.
A paired reference has a path reaching both caps without visiting another
reference's half-maximum tube. A mixed prediction visits two distinct tubes,
even if the visit is partial. Fragmentation, missing caps and repeated
detections are recorded separately. A gap link requires visits to both
independently generated emitters. A missing neighbor is a counterfactual
curve at the paired case's second location. Ghost predictions are counted
only if they span both caps of that empty curve. Count excess includes
fragments and is not a specific test of hallucinations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.spatial.distance import cdist

from identifyfibers_engine import __version__
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.volume import Settings3D, analyze_volume


# Same engine controls for all cases, with Z calibration passed separately.
PLANAR = FiberSettings(tracing_method="fire2d", closing_radius=1,
                       threshold_method="ridge hysteresis")
VOLUME = Settings3D(1., 8., 15., ridge_hysteresis=True)
# Rotation (degrees), axial/lateral step, separation, axial extent of
# the dim region along the undeformed curve, distance between gap tips.
DESIGNS = ((-32., 1.5, 5.5, 18., 8.), (19., 2.5, 7., 24., 12.),
           (64., 2., 5.5, 24., 12.), (103., 1.75, 7., 18., 8.))
CASES = ("parallel", "faint_neighbor", "no_neighbor", "curve_full",
         "curve_15", "curve_30", "curve_45", "gap", "gap_stub")


def arc(points):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]


def emit(points, fwhm, signal, axes):
    """Trapezoidal line integral. Unit brightness is a straight line's peak."""
    sigma = fwhm / np.sqrt(8 * np.log(2.))
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    weights = (np.r_[0., steps] + np.r_[steps, 0.]) / 2
    weights *= signal / (sigma * np.sqrt(2 * np.pi))
    g = [np.exp(-.5*((x[None, :] - y[:, None])/sigma)**2)
         for x, y in zip(axes, points.T)]
    if len(g) == 2:
        return g[0].T @ (weights[:, None] * g[1])
    xy = (g[1][:, :, None]*g[2][:, None, :]).reshape(len(points), -1)
    return ((g[0].T * weights) @ xy).reshape(tuple(map(len, axes)))


def generate(dim, index, case):
    """Produce matched optical conditions for isolated and paired emitters."""
    angle, dz, separation, span, gap = DESIGNS[index]
    pitch = np.asarray((dz, 1., 1.))[-dim:]
    shape = (17, 85, 85)[-dim:]
    axes = [(np.arange(n)-(n-1)/2)*d for n, d in zip(shape, pitch)]
    angle = np.deg2rad(angle)
    t = np.linspace(-30., 30., 241)
    signal = np.ones(shape)*.035
    truth = []
    ghost = None

    def path(y, z, select=slice(None)):
        x1 = t*np.cos(angle) - y*np.sin(angle)
        y1 = t*np.sin(angle) + y*np.cos(angle)
        return np.column_stack((z, y1, x1))[select, -dim:]

    def add(p, width, amplitude):
        signal[:] += emit(p, width, amplitude, axes)
        truth.append((p, width))

    if case in CASES[:3]:
        offset = 1.5*np.sin(t/12.)
        z = 2.5*np.cos(t/14.)
        first = path(offset-separation/2, z)
        second = path(offset+separation/2, z)
        add(first, 3.8, 1 + .12*np.sin(t/7.))
        if case == "no_neighbor":
            ghost = (second, 2.7)
        else:
            strength = .3 if case == "faint_neighbor" else 1.
            add(second, 2.7, strength*(1 + .17*np.cos(t/9.)))
    else:
        y, z = 5.5*np.cos(np.pi*t/30), 4.5*np.sin(np.pi*t/30)
        if case.startswith("gap"):
            add(path(y, z, t<=-gap/2), 3.4, 1.)
            add(path(y, z, t>=gap/2), 3.4, 1.)
            if case == "gap_stub":
                add(path(y+separation, z, abs(t)<=10.), 2.7, .65)
        else:
            dim_level = 1. if case == "curve_full" else float(case[6:])/100
            add(path(y, z), 3.4, np.where(np.abs(t)<=span/2, dim_level, 1.))

    # Shot noise at 128 photons per unit, plus independent Gaussian read noise.
    # The same initial seed and read noise are used within each matched design.
    shot = np.random.default_rng([20261221, dim, index, 0])
    read = np.random.default_rng([20261221, dim, index, 1])
    image = shot.poisson(signal * 128.)/128. + read.normal(0., .015, shape)
    center = np.array([a[0] for a in axes])
    convert = lambda ref: (ref[0]-center, ref[1])
    refs = [convert(ref) for ref in truth]
    for i, (a, wa) in enumerate(refs):
        for b, wb in refs[:i]:
            assert cdist(a, b).min() > (wa+wb)/2
    return np.maximum(image, 0).astype(np.float32), pitch, refs, (
        convert(ghost) if ghost is not None else None)


def hit(ref, pred):
    p, width = ref
    supported = (cdist(p, pred) <= width/2).any(axis=1)
    d = arc(p)
    return (supported.any(), supported[d<=width].any(),
            supported[d>=d[-1]-width].any())


def evaluate(refs, predicted, ghost=None, gap=False):
    hits = np.zeros((len(refs), len(predicted), 3), bool)
    for i, ref in enumerate(refs):
        for j, p in enumerate(predicted):
            hits[i, j] = hit(ref, p)
    body = hits[:, :, 0]
    mixed = body.sum(axis=0)>1
    both = hits[:, :, 1:].all(axis=2)
    complete = (both & ~mixed).sum(axis=1)
    found = hits[:, :, 1:].any(axis=1).all(axis=1)
    paired = complete>0
    m = dict(references=len(refs), predictions=len(predicted),
             paired=int(paired.sum()), mixed_only=int((~paired & both.any(axis=1)).sum()),
             split=int((found & ~both.any(axis=1)).sum()), missing_end=int((~found).sum()),
             duplicate=int(np.maximum(complete-1, 0).sum()),
             mixed_paths=int(mixed.sum()), excess=int(max(0, len(predicted)-len(refs))),
             gap_link=int(gap and (body[0] & body[1]).any()),
             stub_link=int(len(refs)==3 and (body[2] & (body[0] | body[1])).any()),
             ghost=int(ghost is not None and any(all(hit(ghost, p)) for p in predicted)))
    assert sum(m[k] for k in ("paired", "split", "mixed_only", "missing_end"))==len(refs)
    return m


def run():
    rows, summary = [], {}
    for dim in (2, 3):
        for case in CASES:
            totals = {}
            for index in range(len(DESIGNS)):
                image, pitch, refs, ghost = generate(dim, index, case)
                truth = [r[0] for r in refs]
                gap = case.startswith("gap")
                assert evaluate(refs, truth, ghost, gap)["paired"] == len(refs)
                assert evaluate(refs, [], ghost, gap)["missing_end"] == len(refs)
                if gap:
                    assert evaluate(refs, [np.vstack(truth)], gap=True)["gap_link"]==1
                if ghost:
                    assert evaluate(refs, [ghost[0]], ghost)["ghost"]==1
                t = time.perf_counter()
                if dim==2:
                    result = analyze_fibers(image, settings=PLANAR)
                    predicted = [f.coordinates * pitch for f in result.fibers]
                else:
                    result = analyze_volume(image, pitch, VOLUME)
                    predicted = [f["path"] * pitch for f in result.fibers]
                elapsed = time.perf_counter()-t
                metrics = evaluate(refs, predicted, ghost, gap)
                for k, n in metrics.items():
                    totals[k] = totals.get(k, 0)+n
                rows.append(dict(dim=dim, case=case, design=index,
                                 seconds=elapsed, input_sha256=hashlib.sha256(
                                     image.tobytes()).hexdigest(), **metrics))
            summary[f"{dim}d_{case}"] = totals
    return dict(version=__version__, designs=DESIGNS, method="ridge hysteresis",
                summary=summary, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(exist_ok=True, parents=True)
    result = run()
    path = out / f"stress_{__version__}.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(path, "analysis seconds", sum(row["seconds"] for row in result["rows"]))
