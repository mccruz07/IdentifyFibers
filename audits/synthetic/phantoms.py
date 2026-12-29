"""Independent synthetic end-association challenge for RC5 and RC6.

All coordinates are in units of one XY pixel. The known generating paths
are sampled once per x column. Each sample contributes a ball of radius R.
Tolerances for the proximity test and terminal caps are defined by that
known tube radius. No score is thresholded. These are model experiments,
not simulations of a specific microscope or estimates of biological accuracy.

For each reference ID, test whether an extracted path visits both terminal
caps (tube within one diameter of either end along the path). A path visiting
caps from distinct IDs is a mixed path. A split means both ends were found,
but on different paths. If one or both ends are absent the case is a miss.
These diagnostics are conservative proxies: interior fragments and mergers
that do not reach another cap need not be detected. End-to-end successes
require one pure extracted ID; mixed paths get no such credit. Score the
entire path separately by maximizing total bidirectional point-proximity F1
over a rectangular one-to-one assignment. Unmatched IDs contribute zero.

The complete-gap challenge deliberately erases all observable support in a
band. Its generating ID remains continuous by construction. Splitting here
is a reasonable conservative response, so it is reported separately.
"""
import argparse
import json
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from identifyfibers_engine import __version__
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.volume import Settings3D, analyze_volume

R = 2.0
CASES = ("crossing", "near_collinear", "parallel", "faint_parallel",
         "dim_curve", "complete_gap", "separate_depth")


def generate(dim, case, rng):
    """Return a noisy raw acquisition, visible binary union, pitch and truth."""
    shape = (61, 81) if dim == 2 else (13, 61, 81)
    pitch = np.array([2., 1., 1.])[-dim:]
    x = np.arange(9., 72.)
    t = x - 40
    center = 30 + rng.uniform(-1, 1)
    bend = rng.uniform(-1, 1)
    y = center + bend * np.sin(t / 8)
    z = 12 + rng.uniform(-1, 1) + 4 * np.sin(t / 18)
    angle = rng.uniform(8, 14) if case == "near_collinear" else rng.uniform(48, 67)
    slope = np.tan(np.deg2rad(angle / 2))
    if case in ("parallel", "faint_parallel"):
        delta = rng.uniform(3, 4)
        lines = [(y - delta, z), (y + delta, z)]
    elif case in ("dim_curve", "complete_gap"):
        lines = [(y + rng.uniform(6, 10) * np.sin(t / 10), z)]
    elif case == "separate_depth":
        lines = [(y + t * slope, z - 4), (y - t * slope, z + 4)]
    else:
        lines = [(y + t * slope, z), (y - t * slope, z)]

    paths = [np.column_stack((zz, yy, x))[:, -dim:] for yy, zz in lines]
    # Draw the ideal union directly from generating balls, independent of
    # the plugin's filtering, segmentation, thinning and path reconstruction.
    ext = np.ceil(R / pitch).astype(int)
    delta = np.indices(tuple(2 * ext + 1)).reshape(dim, -1).T - ext
    image = np.zeros(shape, dtype=np.float32)
    for i, path in enumerate(paths):
        pos = np.rint(path / pitch).astype(int)[:, None, :] + delta
        inside = ((np.sum((pos * pitch - path[:, None, :]) ** 2, axis=-1) <= R**2)
                  & (pos >= 0).all(axis=-1) & (pos < shape).all(axis=-1))
        image[tuple(pos[inside].T)] = .2 if i and case == "faint_parallel" else 1.
    if case == "dim_curve":
        image[..., 32:49] *= rng.uniform(.1, .3)
    if case == "complete_gap":
        image[..., 37:44] = 0
    visible = image > 0
    # A fixed blur in XY units, followed by independent additive read noise.
    image = gaussian_filter(image, 1 / pitch)
    image += rng.normal(0, .04, image.shape)
    return np.clip(image, 0, 1), visible, pitch, paths


def compare(truth, predicted):
    """Assess endpoints and full trajectories in physical coordinates."""
    nr, npred = len(truth), len(predicted)
    caps = np.zeros((nr, npred, 2), dtype=bool)
    score = np.zeros((nr, npred))
    for i, ref in enumerate(truth):
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ref, axis=0), axis=1))]
        for j, pred in enumerate(predicted):
            near = cdist(ref, pred) <= R
            hit = near.any(axis=1)
            caps[i, j] = hit[arc <= 2*R].any(), hit[arc >= arc[-1] - 2*R].any()
            recall, precision = hit.mean(), near.any(axis=0).mean()
            if recall + precision:
                score[i, j] = 2 * recall * precision / (recall + precision)
    ii, jj = linear_sum_assignment(-score)
    mixed = caps.any(axis=2).sum(axis=0) > 1
    paired = caps.all(axis=2)
    both = caps.any(axis=1).all(axis=1)
    pure = (paired & ~mixed).any(axis=1)
    # End categories are disjoint. A mixed path can visit two IDs, so
    # mixed_paths counts predictions and is not itself a reference category.
    return dict(references=nr, predictions=npred, paired=int(pure.sum()),
                split=int((both & ~paired.any(axis=1)).sum()),
                mixed_only=int((~pure & paired.any(axis=1)).sum()),
                missing_end=int((~both).sum()), mixed_paths=int(mixed.sum()),
                sum_f1=float(score[ii, jj].sum()))


def evaluate(image, visible, pitch, paths, binary, directional, ridge=False):
    mask = visible if binary else None
    if image.ndim == 2:
        cfg = FiberSettings(tracing_method="fire2d", closing_radius=0 if binary else 1,
                            threshold_method="ridge hysteresis" if ridge else ("directional hysteresis" if directional else "otsu"))
        result = analyze_fibers(image, segmentation_mask=mask, settings=cfg)
        predictions = [f.coordinates * pitch for f in result.fibers]
    else:
        cfg = (Settings3D(1., 8., 15., ridge_hysteresis=True) if ridge else
               Settings3D(1., 8., 15., hysteresis=directional))
        result = analyze_volume(image, pitch, settings=cfg, binary=mask)
        predictions = [f["path"] * pitch for f in result.fibers]
    return compare(paths, predictions)


def summarize(rows):
    keys = ("references", "predictions", "paired", "split", "mixed_only",
            "missing_end", "mixed_paths", "sum_f1")
    totals = {k: sum(row[k] for row in rows) for k in keys}
    n = totals["references"]
    return dict(**totals, pair_fraction=totals["paired"] / n,
                mean_f1=totals["sum_f1"] / n,
                symmetric_f1=2 * totals["sum_f1"] / (n + totals["predictions"]))


def run(seed=0, directional=False, ridge=False):
    """Use seed 0 for development. Reserve a distinct seed for a fresh draw."""
    rows, summary = [], {}
    for dim in ((2,) if ridge and not hasattr(Settings3D, "ridge_hysteresis") else (2, 3)):
        for i, case in enumerate(CASES):
            if case == "separate_depth" and dim == 2:
                continue
            rng = np.random.default_rng([seed, dim, i])
            inputs = generate(dim, case, rng)
            for binary in (False, True):
                mode = f"{dim}d_" + ("binary" if binary else "raw")
                metrics = evaluate(*inputs, binary=binary, directional=directional, ridge=ridge)
                rows.append(dict(mode=mode, case=case, **metrics))
    for mode in sorted({r["mode"] for r in rows}):
        summary[mode] = summarize([r for r in rows if r["mode"] == mode
                                   and r["case"] != "complete_gap"])
    return dict(version=__version__, seed=seed, directional=directional, ridge=ridge,
                radius_xy=R, summary_excludes=["complete_gap"], rows=rows, summary=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--directional", action="store_true")
    parser.add_argument("--ridge", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.seed, args.directional, args.ridge), indent=2, allow_nan=False))
