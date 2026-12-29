"""Development controls. Same structured background with vs without an emitter."""
import csv
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage as ndi

from .stress import VOLUME, __version__, analyze_volume, generate, evaluate


def sample(sigma, amplitude, design):
    image, pitch, refs, _ = generate(3, design, 'curve_full')
    field = np.random.default_rng(design).normal(size=image.shape)
    field = ndi.gaussian_filter(field, sigma)
    # The line is rendered with read/shot noise. A constant offset keeps
    # matched experiments in the same intensity range without clipping.
    signal = (image - .035)*amplitude + .04*field/field.std() + .2
    return signal, pitch, refs if amplitude else []


def measure():
    for sigma in (0., .75, 1., 1.75, 2.5, 4.):
        for amplitude in (0., .12, .3, 1.):
            for design in range(4):
                signal, pitch, refs = sample(sigma, amplitude, design)
                res = analyze_volume(signal, pitch, VOLUME)
                predicted = [f['path']*pitch for f in res.fibers]
                paired = evaluate(refs, predicted)['paired'] if refs else 0
                yield dict(sigma=sigma, amplitude=amplitude, design=design,
                           references=len(refs), predictions=len(predicted), paired=paired)


if __name__ == '__main__':
    rows = list(measure())
    with (Path(sys.argv[1])/f'texture_{__version__}.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
