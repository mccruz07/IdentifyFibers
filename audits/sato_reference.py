"""Reference for the finite-difference Sato filter bundled with CP 4.2.8."""
from inspect import signature
import numpy as np
from skimage import feature, filters


def cp428_sato(image, sigmas):
    if "use_gaussian_derivatives" not in signature(feature.hessian_matrix).parameters:
        # Direct full-field comparison on the actual CellProfiler stack.
        return filters.sato(image, sigmas=sigmas, black_ridges=False, mode="constant")
    # Newer Sato defaults differ. Request the original derivative convention
    # explicitly using the public Hessian API and materialize every scale.
    responses = []
    for sigma in sigmas:
        elements = feature.hessian_matrix(1 - image, sigma=sigma, mode="constant",
                                           order="xy", use_gaussian_derivatives=False)
        # NumPy 1.x multiplies a float32 array by a representable float
        # scalar in float32. Retain that convention on NumPy 2 even when
        # sigma comes from np.linspace and is a NumPy float64 scalar.
        eigenvalues = feature.hessian_matrix_eigvals([v * float(sigma**2) for v in elements])
        responses.append(np.maximum(eigenvalues.max(axis=0), 0))
    return np.max(responses, axis=0).astype(float)


if __name__ == "__main__":
    # Regenerate the cross-version fixture directly from the pinned dependency.
    from pathlib import Path
    import skimage
    if skimage.__version__ != "0.18.3":
        raise RuntimeError("Use CellProfiler 4.2.8's scikit-image to freeze this fixture.")
    a = np.random.default_rng(131).random((31, 43), dtype=np.float32)
    a[:5, 3:6] = 1
    a[-4:] = 0
    path = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "sato_cp428.npz"
    np.savez_compressed(path, input=a, fine=cp428_sato(a, [.5]),
                        combined=cp428_sato(a, [.5, 1., 2.25, 4.]))
