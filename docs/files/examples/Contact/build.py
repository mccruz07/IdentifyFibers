"""Generate synthetic, quantitatively defined TIFF fixtures for CellProfiler.
The central separation is known by construction. These are not tissue images.
"""
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from tifffile import imwrite

def field(name):
    y, x = np.indices((80, 141))
    sigma = 1.3
    fall = np.exp(-.5 * ((x - 70) / 15.)**2)
    spacing = 7. - (7. if name == "Coincident" else 4.) * fall
    envelope = ndtr((x - 14) / sigma) * ndtr((126 - x) / sigma)
    def line(offset):
        return envelope * np.exp(-.5 * ((y - 40. - offset) / sigma)**2)
    lower = .8 * line(spacing / 2)
    if name == "Interrupted":
        lower[:, 65:76] = 0
    image = line(-spacing / 2) + lower
    return np.rint(image / image.max() * 65535).astype(np.uint16)

if __name__ == "__main__":
    folder = Path(__file__).parent / 'input'
    folder.mkdir(exist_ok=True)
    for case in ("Approach", "Coincident", "Interrupted"):
        imwrite(folder / (case + ".tif"), field(case), photometric='minisblack', metadata=None)
