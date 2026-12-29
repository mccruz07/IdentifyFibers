"""Settings saved by older CellProfiler revisions and calibrated exports."""
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("cellprofiler_core")
from cellprofiler_core.preferences import set_headless
set_headless()
from identifyfibers import IdentifyFibers
from identifyfibers_engine.options11 import DEFAULTS
from identifyfibers_engine.volume_summary import SUMMARY_KEYS


def test_revision13_preserves_parameter_positions_through_revision19():
    module = IdentifyFibers()
    old = json.loads((Path(__file__).parent / "fixtures/settings_revision13.json").read_text())
    values, revision = module.upgrade_settings(old["values"], 13, "IdentifyFibers")
    expected = [v for i, v in enumerate(old["values"]) if i not in (15, 16, 30)]
    assert revision == module.variable_revision_number == 19
    assert values == expected + list(module.VOLUME_DEFAULTS) + ["No"]*4 + list(DEFAULTS) + ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    assert values[30] == "2D image"


@pytest.mark.parametrize("choice", ["2D image", "3D volume (test candidate)", "3D volume"])
def test_revision15_changes_only_the_dimensionality_choice(choice):
    module = IdentifyFibers()
    module.y_um.value = .082
    module.vol_seg.value = "Sato + ridge hysteresis"
    old = [setting.value_text for setting in module.settings()[:36]]
    old[0] = "3D volume (test candidate)"  # even a matching image name is left alone
    assert module.settings()[30] is module.workflow
    old[30] = choice
    saved = old.copy()
    new, revision = module.upgrade_settings(old, 15, "IdentifyFibers")
    assert old == saved
    assert revision == 19
    expected = "2D image" if choice == "2D image" else "3D volume"
    assert new == saved[:30] + [expected] + saved[31:] + ["No"]*4 + list(DEFAULTS) + ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    assert module.upgrade_settings(new, revision, "IdentifyFibers") == (new, 19)


@pytest.mark.parametrize("n", [0, 30, 35, 37])
def test_malformed_revision15_is_not_silently_treated_as_2d(n):
    with pytest.raises(ValueError, match="revision 15"):
        IdentifyFibers().upgrade_settings([""] * n, 15, "IdentifyFibers")


def test_newer_revisions_are_left_to_cellprofiler():
    assert IdentifyFibers().upgrade_settings(["future"], 20, "IdentifyFibers") == (["future"], 20)


@pytest.mark.parametrize("use_parent", [False, True])
def test_summary_discovery_matches_declared_columns(use_parent):
    m = IdentifyFibers()
    m.workflow.value = m.VOLUME
    if use_parent:
        m.analysis_mode.value = m.MODE_OBJECTS
        m.input_objects.value = "Tissue"
    columns = m.get_measurement_columns(None)
    assert len({(obj, name) for obj, name, _ in columns}) == len(columns)
    for obj in ["Image", "Tissue", "Fibers"]:
        expected = set(SUMMARY_KEYS) if obj == "Image" or (obj == "Tissue" and use_parent) else set()
        assert ("FiberSummary" in m.get_categories(None, obj)) == bool(expected)
        assert set(m.get_measurements(None, obj, "FiberSummary")) == expected
        assert {key for name, key, _ in columns if name == obj and key.startswith("FiberSummary_")} == {
            "FiberSummary_" + k for k in expected
        }


@pytest.mark.parametrize("n", [0, 30, 35, 37, 40])
def test_malformed_revision16_is_detected(n):
    with pytest.raises(ValueError, match="revision 16"):
        IdentifyFibers().upgrade_settings([""] * n, 16, "IdentifyFibers")


def test_revision16_leaves_all_four_options_off_and_preserves_values():
    m = IdentifyFibers()
    assert len(m.settings()) == 53
    old = [s.value_text for s in m.settings()[:36]]
    old[35] = "Sato + continuity"
    values, version = m.upgrade_settings(tuple(old), 16, m.module_name)
    assert version == 19 and values == old + ["No"]*4 + list(DEFAULTS) + ["Fixed widths", "None", "No", "No", "0.0", "0.0"]
    assert m.upgrade_settings(values, version, m.module_name) == (values, version)
