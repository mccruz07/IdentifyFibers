"""Conservative crossing recovery for a single unresolved, elongated trunk.

Operates on whole isolated connected components only. A foreground support
test and two resolved terminal peaks on each side are required. Endpoints
are paired by straight-through continuity. A crossing is a geometric
interpretation, not proof of the physical identity of two touching fibers.
"""
from collections import defaultdict
from itertools import product
import numpy as np
from scipy import ndimage as ndi
from .path_identity import has_valley
from . import crossing


def _tips(mask, signal, columns, width):
    """Find two terminal ridges separated by background or a resolved valley."""
    hits = []
    for x in columns:
        pos = np.flatnonzero(mask[:, x])
        if len(pos) < 2:
            continue
        cuts = np.flatnonzero(np.diff(pos) > 1)
        if len(cuts) > 1:
            continue
        if cuts.size:
            left, right = np.split(pos, cuts+1)
            lo, hi = np.rint([left.mean(), right.mean()]).astype(int)
        elif signal is not None:
            left, right = np.array_split(pos, 2)
            lo = left[np.argmax(signal[left, x])]
            hi = right[np.argmax(signal[right, x])]
            lines = np.arange(lo, hi+1)
            if not has_valley(signal, lines, np.full_like(lines, x)):
                continue
        else:
            continue
        # Convergence must be visible in the full envelope, not just a
        # gray level dip at two ends of a constant-width parallel pair.
        if pos[-1]-pos[0]+1 > width:
            hits.append((x, lo, hi))
    # A one-column dip does not define a persistent pair of ridges.
    for a, b in zip(hits,hits[1:]):
        if abs(a[0]-b[0]) == 1 and max(abs(a[1]-b[1]), abs(a[2]-b[2])) <= 1:
            return b
    return None


def _cross(mask, signal, cfg):
    """Model two chords from the terminal peaks of a tapered component."""
    if mask.shape[0] > mask.shape[1]:
        q = _cross(mask.T, None if signal is None else signal.T, cfg)
        return None if q is None else [p[:,::-1] for p in q]
    h,w = mask.shape
    # An elongated component must allow two terminal windows and a waist.
    if h < 3 or w < cfg.minimum_length/cfg.pixel_size:
        return None
    top = mask.argmax(axis=0)
    bot = h-1-mask[::-1].argmax(axis=0)
    diam = bot-top+1
    extent = int(np.ceil(np.median(diam)))
    if extent < 2 or w <= 3*extent:
        return None
    center = slice((w-extent)//2,(w+extent)//2)
    width = np.median(diam[center])
    if width > cfg.max_width or np.any(mask[:,center].sum(axis=0) != diam[center]):
        return None
    if min(np.median(diam[:extent]), np.median(diam[-extent:])) <= width:
        return None
    left = _tips(mask, signal, range(extent), width)
    if left is None:
        return None
    right = _tips(mask, signal, range(w-1,w-extent-1,-1), width)
    if right is None:
        return None
    # Two separated central ridges overrule the crossing hypothesis even
    # inside a merged segmentation band.
    if _tips(mask, signal, range(center.start, center.stop), 0) is not None:
        return None
    x0, a, b = left
    x1, c, d = right
    span = x1-x0
    angle = np.rad2deg(np.arctan2(d-a,span)-np.arctan2(c-b,span))
    if not 0 < angle <= cfg.crossing_max_angle:
        return None
    x = np.arange(x0,x1+1)
    tracks = np.stack([np.linspace(a,d,len(x)),np.linspace(b,c,len(x))])
    y = np.rint(tracks).astype(int)
    # Require both chords to stay in foreground. On a lattice, near the
    # crossing the two ordinates may round to the same row. Assign distinct
    # supported bracketing pixels with minimum transverse rounding error.
    must_choose = (y[0] == y[1]) | ~mask[y, x].all(axis=0)
    for i in np.flatnonzero(must_choose):
        lo, hi = tracks[:,i]
        if lo == hi:
            if not mask[y[0,i], x[i]]:
                return None
            continue
        options = [(abs(u-lo)+abs(v-hi), u, v)
                   for u,v in product((int(np.floor(lo)),int(np.ceil(lo))),
                                      (int(np.floor(hi)),int(np.ceil(hi))))
                   if (u-v)*(lo-hi)>0 and mask[u,x[i]] and mask[v,x[i]]]
        if not options:
            return None
        _,y[0,i],y[1,i]=min(options)
    if np.any(np.abs(np.diff(y,axis=1)) > 1):
        return None
    lengths = np.sum(np.hypot(1., np.diff(y,axis=1)), axis=1)
    if np.min(lengths)*cfg.pixel_size < cfg.minimum_length:
        return None
    return [np.column_stack([rows,x]) for rows in y]


def recover(paths, labels, signal, cfg, *, ridge_signal=None):
    """Keep accepted complex networks unchanged. Test only isolated trunks."""
    groups = defaultdict(list)
    for i,path in enumerate(paths):
        groups[labels[tuple(path[0])]].append(i)
    boxes = ndi.find_objects(labels)
    changed = {}
    minimum = cfg.minimum_length / cfg.pixel_size
    for key, idx in groups.items():
        if not key:
            continue
        box=boxes[key-1]
        span=max(s.stop-s.start for s in box)
        if span < minimum or min(s.stop-s.start for s in box)<3:
            continue
        if ridge_signal is not None and len(idx)<=4:
            origin = np.array([s.start for s in box])
            pair = crossing.split(
                labels[box] == key, ridge_signal[box], np.ones(2), cfg.max_width,
                minimum, cfg.crossing_max_angle, [paths[i]-origin for i in idx],
                dark=cfg.polarity=="dark")
            if pair is not None:
                for i in idx:
                    changed[i]=[]
                changed[idx[0]]=[p+origin for p in pair]
                continue
        if len(idx) > 1:
            axis = np.argmax([s.stop-s.start for s in box])
            projected = [paths[i][:, axis] for i in idx]
            if sum(np.ptp(t) >= span - cfg.max_width for t in projected) >= 2:
                continue
            if len(idx) > 2:
                # A complete crossing may be represented by one spanning
                # path and two broken arms, or four broken arms. Reject
                # internal branches and more than two arms at either end.
                left = np.array([t.min() - box[axis].start < cfg.max_width for t in projected])
                right = np.array([box[axis].stop - 1 - t.max() < cfg.max_width for t in projected])
                if left.sum() > 2 or right.sum() > 2 or not np.all(left | right):
                    continue
        pair = _cross(labels[box]==key,None if signal is None else signal[box],cfg)
        if pair is None:
            continue
        offset = np.array([s.start for s in box])
        for i in idx:
            changed[i]=[]
        changed[idx[0]]=[p+offset for p in pair]
    return [p for i,q in enumerate(paths) for p in changed.get(i,[q])]
