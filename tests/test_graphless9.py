"""Exercise actual imports and tracing without the optional scikit-image graph package."""
import importlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest


HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent / "active_plugins"


def _run(case):
    # Fresh process: importing the complete library in a previous test
    # must not hide an import failure in a frozen distribution.
    paths = [str(HERE / "graphless"), str(PLUGIN)]
    if os.environ.get("PYTHONPATH"):
        paths.append(os.environ["PYTHONPATH"])
    subprocess.run([sys.executable, str(Path(__file__).resolve()), case],
                   env=dict(os.environ, PYTHONPATH=os.pathsep.join(paths)), check=True)


def test_graphless_ridge_modes_and_volume_fallback():
    _run("engine")


@pytest.mark.skipif(importlib.util.find_spec("cellprofiler_core") is None,
                    reason="Requires CellProfiler discovery")
def test_graphless_cellprofiler_discovery():
    _run("discovery")


def _discovery():
    from cellprofiler_core.preferences import set_headless, set_plugin_directory

    set_headless()
    set_plugin_directory(str(PLUGIN), globally=False)
    from cellprofiler_core.utilities.core.modules import fill_modules, instantiate_module

    fill_modules()
    module = instantiate_module("IdentifyFibers")
    loaded = sys.modules[type(module).__module__]
    assert PLUGIN in Path(loaded.__file__).resolve().parents
    assert module.workflow.value == "2D image"
    assert module.threshold_method.value == "Ridge hysteresis"


def _engine():
    import numpy as np
    import tifffile
    from identifyfibers_engine.core import FiberSettings, analyze_fibers

    image = tifffile.imread(HERE / "fixtures" / "2B_D9_ROI2.tif").astype(np.float32) / 255
    for method, count in (("otsu", 105), ("ridge hysteresis", 225),
                          ("ridge + contact check", 225), ("ridge + transverse support", 224)):
        settings = FiberSettings(tracing_method="fire2d", threshold_method=method)
        result = analyze_fibers(image, settings=settings)
        assert len(result.fibers) == count, method
        np.testing.assert_array_equal(np.unique(result.label_image), np.arange(count + 1))

    from identifyfibers_engine.volume import Settings3D, analyze_volume

    # Use the calibration and settings saved in Fiber3D_continuity.cppipe.
    phantom = tifffile.imread(HERE.parent / "demo" / "fiber_phantom.ome.tif")
    options = Settings3D(width_min=.6, width_max=1.5, min_length=4.,
                         ridge_hysteresis=True, continuity=True)
    result = analyze_volume(phantom, (.8, .25, .25), options)
    assert len(result.fibers) == 3

    # Lee thinning erases the entire 2 x 2 cross-section. Require a real
    # geodesic recovery spanning all 30 planes of the anisotropic tube.
    mask = np.zeros((38, 10, 10), bool)
    mask[4:-4, 4:6, 4:6] = True
    volume = analyze_volume(mask.astype(np.float32), (.8, .25, .25), binary=mask)
    fiber, = volume.fibers
    assert fiber["FallbackTrace"] == 1
    np.testing.assert_array_equal(volume.labels > 0, mask)
    np.testing.assert_array_equal(volume.centers.sum(axis=(1, 2)), mask.any(axis=(1, 2)))
    assert not volume.centers[~mask].any()


if __name__ == "__main__":
    with pytest.raises(ModuleNotFoundError, match="blocked by compatibility test"):
        importlib.import_module("skimage.graph")
    {"discovery": _discovery, "engine": _engine}[sys.argv[1]]()
    assert "skimage.graph" not in sys.modules
