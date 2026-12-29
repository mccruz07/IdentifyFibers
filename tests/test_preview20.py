"""Exercise the actual CellProfiler workspace and stored Image measurements."""
from pathlib import Path

import numpy as np
import pytest
from tifffile import imread

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()
from cellprofiler_core.image import Image, ImageSetList
from cellprofiler_core.measurement import Measurements
from cellprofiler_core.object import ObjectSet, Objects
from cellprofiler_core.pipeline import Pipeline
from cellprofiler_core.setting import ValidationError
from cellprofiler_core.workspace import Workspace
from estimatefiberwidths import EstimateFiberWidths
from identifyfibers import IdentifyFibers

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "QuickStart"


def pixels(volume=False, group="input"):
    path = next((EXAMPLES / ("3D" if volume else "2D") / group).glob("*.tif"))
    return imread(path).astype("f") / 65535


def module(kind=EstimateFiberWidths, volume=False, direct=True):
    m = kind()
    m.set_module_num(1)
    m.show_window = True
    m.input_image.value = "Input"
    if volume:
        m.workflow.value = m.VOLUME
        m.manual_spacing.value = direct
        m.z_um.value, m.y_um.value, m.x_um.value = (.8, .25, .5)
    return m


def execute(m, raw, tmp_path, mask=None, parents=None, relative=None):
    ims, models, pipe = ImageSetList(), ObjectSet(), Pipeline()
    pipe.add_module(m)
    channel = ims.get_image_set(0)
    if raw.ndim == 3 and relative is None:
        # Same metadata supplied by the 4.2.8 loader with X=2, Y=1, Z=3.2.
        relative = (3.2, 2., 1.)
    image = Image(raw, mask=mask, dimensions=raw.ndim, spacing=relative)
    channel.add("Input", image)
    if parents is not None:
        obj = Objects()
        obj.segmented = parents
        obj.parent_image = image
        models.add_objects(obj, "Tissue")
        if m.module_name == "EstimateFiberWidths":
            m.region.value = m.PARENTS
            m.parents.value = "Tissue"
        else:
            m.analysis_mode.value = m.MODE_OBJECTS
            m.input_objects.value = "Tissue"
    before = tuple(s.value_text for s in m.settings())
    store = Measurements(filename=str(tmp_path/"test.h5"))
    try:
        workspace = Workspace(pipe, m, channel, models, store, ims)
        m.validate_module(pipe)
        pipe.run_module(m, workspace)
        category = "FiberSurvey" if m.module_name == "EstimateFiberWidths" else "FiberSetup"
        expected = {f for n, f, _ in m.get_measurement_columns(pipe)
                    if n == "Image" and f.startswith(category + "_")}
        names = {key for key in store.get_feature_names("Image") if key.startswith(category + "_")}
        assert names == expected
        assert category in m.get_categories(pipe, "Image")
        assert {category + "_" + f for f in m.get_measurements(pipe, "Image", category)} == names
        assert before == tuple(s.value_text for s in m.settings())
        if category == "FiberSurvey":
            assert not store.has_feature("Image", "Count_Fibers")
        if raw.ndim == 3 and m.manual_spacing.value and category == "FiberSetup":
            for k, v in zip("ZYX", (m.z_um.value, m.y_um.value, m.x_um.value)):
                assert store.get_current_image_measurement("Fiber3D_VoxelSize"+k+"_um") == v
        vals = {key.split("_", 1)[1]: store.get_current_image_measurement(key) for key in names}
        return vals, workspace.display_data
    finally:
        store.close()


@pytest.mark.parametrize("vol", [False, True])
@pytest.mark.parametrize("masked", [False, True])
def test_preview_agrees_with_full_analysis(tmp_path, vol, masked):
    raw = pixels(vol)
    parent = None
    mask = None
    if masked:
        parent = np.ones_like(raw, dtype=np.int32)
        parent[..., raw.shape[-2]//2:, :] = 0
        mask = np.ones_like(raw, bool)
        mask[..., :4] = False
    s, d = execute(module(volume=vol), raw, tmp_path, mask, parent)
    t, trace = execute(module(IdentifyFibers, vol), raw, tmp_path, mask, parent)
    assert s["Supported"] == t["Applied"] == 1
    assert t["ThresholdRegions"] == 1
    assert s["Profiles"] == len(d.widths) >= 3
    assert d.image.ndim == 2 and d.image.shape == raw.shape[-2:]
    assert d.points.shape[1] == 2
    if masked:
        assert (d.points[:, 0] < raw.shape[-2]//2).all()
    if vol:
        assert [s["VoxelSize"+v+"_um"] for v in "ZYX"] == [.8, .25, .5]
        assert s["MedianFWHM_um"] == pytest.approx(1.2*np.sqrt(8*np.log(2)), rel=.03)
    for k in s.keys() & t.keys():
        assert s[k] == t[k]


@pytest.mark.parametrize("method", [
    "Ridge hysteresis", "Ridge + contact check", "Ridge + transverse support",
    "Coherence hysteresis", "Oriented tracks", "Otsu", "Li",
    "Directional hysteresis", "Percentile", "Manual",
])
def test_all_grayscale_methods_use_the_same_widths_as_preview(tmp_path, method):
    raw = pixels(False)
    m, full = module(), module(IdentifyFibers)
    m.method.value = full.threshold_method.value = method
    s, _ = execute(m, raw, tmp_path)
    t, _ = execute(full, raw, tmp_path)
    for k in s.keys() & t.keys():
        assert s[k] == t[k]
    assert s["Supported"] == 1
    assert (s["Scales"] == 0) == (method == "Oriented tracks")
    assert t["ThresholdRegions"] == 1
    assert t["MedianHighCut"] >= t["MedianLowCut"] >= 0
    if method == "Manual":
        assert t["MedianLowCut"] == t["MedianHighCut"] == full.threshold_value.value


@pytest.mark.parametrize("vol", [False, True])
def test_blank_preview_and_tracer_match(tmp_path, vol):
    raw = np.zeros_like(pixels(vol))
    m = module(volume=vol)
    s, d = execute(m, raw, tmp_path)
    assert s["Supported"] == s["Profiles"] == 0
    assert len(d.points) == 0 and d.reason
    t, _ = execute(module(IdentifyFibers, vol), raw, tmp_path)
    assert t["Applied"] == t["ThresholdRegions"] == 0 and t["Fallback"] == 1
    assert np.isnan(t["MedianLowCut"]) and np.isnan(t["MedianHighCut"])
    assert s["Scales"] == t["Scales"]
    for key in s:
        if key.startswith(("MinWidth", "MaxWidth")):
            assert s[key] == t[key]


def test_native_3d_spacing_override_is_optional(tmp_path):
    m = module(volume=True, direct=False)
    s, _ = execute(m, pixels(True), tmp_path, relative=(.8, .25, .50))
    assert [s["VoxelSize"+v+"_um"] for v in "ZYX"] == [.8, .25, .5]
    assert m.z_um not in m.visible_settings() and m.x_um not in m.visible_settings()
    m.manual_spacing.value = True
    assert m.x_um in m.visible_settings() and m.z_um in m.visible_settings()


@pytest.mark.parametrize("kind", [EstimateFiberWidths, IdentifyFibers])
@pytest.mark.parametrize("key", ["x_um", "y_um", "z_um"])
@pytest.mark.parametrize("value", ["nan", "inf", "0"])
def test_missing_or_invalid_spacing(kind, key, value):
    m = module(kind, True)
    getattr(m, key).value = value
    with pytest.raises(ValidationError):
        m.validate_module(None)


@pytest.mark.parametrize("vol", [False, True])
def test_repeated_modules_do_not_overwrite_measurements(vol):
    p = Pipeline()
    first, second = module(volume=vol), module(volume=vol)
    p.add_module(first)
    second.set_module_num(2)
    p.add_module(second)
    keys = lambda m: {k for obj, k, _ in m.get_measurement_columns(p)}
    assert keys(first).isdisjoint(keys(second))
    assert {k+"_2" for k in keys(first)} == keys(second)
    assert not first.get_measurements(p, "Fibers", "FiberSurvey")
    assert not first.get_categories(p, "Fibers")


def test_cannot_apply_micrometer_fallback_to_nanometer_field(tmp_path):
    data = np.zeros((30, 96, 96), np.float32)
    for kind in (EstimateFiberWidths, IdentifyFibers):
        m = module(kind, volume=True)
        m.x_um.value = m.y_um.value = m.z_um.value = .0018
        if kind is IdentifyFibers:
            with pytest.raises(ValueError, match="fallback"):
                execute(m, data, tmp_path)
        else:
            values, _ = execute(m, data, tmp_path)
            assert values["Supported"] == 0
            assert np.isnan(values["MinWidth_um"]) and np.isnan(values["MaxWidth_um"])


def test_preview_disallows_binary_data(tmp_path):
    with pytest.raises(ValueError, match="grayscale"):
        execute(module(), pixels() > .5, tmp_path)


def test_preview_dimension_mismatch(tmp_path):
    with pytest.raises(ValueError, match="dimensionality"):
        execute(module(), pixels(True), tmp_path)


def test_preview_skips_costly_detector(tmp_path, monkeypatch):
    from identifyfibers_engine import volume_module, cellprofiler_module
    def forbidden(*args, **kwargs):
        pytest.fail("Preview must not run tracing")
    monkeypatch.setattr(cellprofiler_module, "analyze_fibers", forbidden)
    monkeypatch.setattr(volume_module, "analyze_volume", forbidden)
    for vol in (True, False):
        assert execute(module(volume=vol), pixels(vol), tmp_path)[0]["Supported"] == 1
