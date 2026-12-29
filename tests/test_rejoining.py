import numpy as np
import pytest

from identifyfibers_engine.volume import _rejoining_counts, FEATURES

MAIN = [(1, 1, x) for x in range(7)]
ARM = [(1, 1, 1), (1, 2, 2), (1, 2, 3), (1, 2, 4), (1, 1, 5)]


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("swap", [True, False])
def test_two_paths_and_direction_invariance(reverse, swap):
    paths = [np.array(MAIN), np.array(ARM[::-1] if reverse else ARM)]
    assert _rejoining_counts(paths[::-1] if swap else paths) == [1, 1]


def test_no_automatic_repair_or_single_contact_warning():
    group = [
        np.array(MAIN),
        np.array(ARM[:-1]),
        np.array(MAIN[::-1]),
        np.array(ARM + [ARM[0]]),
    ]
    saved = [p.copy() for p in group]
    assert _rejoining_counts(group) == [0, 0, 0, 0]
    for left, right in zip(saved, group):
        np.testing.assert_array_equal(left, right)


def test_mutual_rejoin_counts_once():
    assert _rejoining_counts([np.array(MAIN[1:-1]), np.array(ARM)]) == [1, 1]


def test_multiple_partners_and_absent_paths():
    # Two detours on one main path with distinct endpoints.
    alt = [(1, 1, 0), (1, 0, 1), (1, 0, 2), (1, 1, 3)]
    assert _rejoining_counts([np.array(MAIN), None, np.array(ARM), np.array(alt)]) == [
        2,
        0,
        1,
        1,
    ]
    assert _rejoining_counts([]) == []


def test_interface_and_legacy_choices():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless

    set_headless()
    from identifyfibers import IdentifyFibers

    m = IdentifyFibers()
    assert m.threshold_method.value == "Ridge hysteresis"
    assert "Coherence hysteresis" in m.threshold_method.choices
    m.threshold_method.value = "Coherence hysteresis"
    assert m.width_mode.value == "Estimate per image"
    assert m.threshold_correction not in m.visible_settings()
    m.width_mode.value = "Fixed widths"
    m.record_setup.value = False
    assert m.threshold_correction in m.visible_settings()
    old = [v.value_text for v in m.settings()]
    assert m.upgrade_settings(old[:36], 16, "IdentifyFibers") == (old, 19)
    assert m.upgrade_settings(old[:40], 17, "IdentifyFibers") == (old, 19)
    assert m.upgrade_settings(old[:47], 18, "IdentifyFibers") == (old, 19)
    m.workflow.value = m.VOLUME
    assert "RejoiningPathCount" in FEATURES
    assert "Fiber3D_RejoiningPathCount" in {
        r[1] for r in m.get_measurement_columns(None)
    }


@pytest.mark.parametrize("offset", [1, 6, 15])
@pytest.mark.parametrize("dilations", [0, 1, 2])
def test_volume_rejoining_report_follows_resolved_paths(offset, dilations):
    from scipy.ndimage import binary_dilation
    from skimage.draw import line_nd
    from identifyfibers_engine.volume import analyze_volume, Settings3D
    b = np.zeros((13, 80, 92), bool)
    b[6, 25, 4:91] = True
    branch = [(6, 25, 24), (6, 25+offset, 31), (6, 25+offset, 57), (6, 25, 64)]
    for a, c in zip(branch, branch[1:]):
        b[line_nd(a, c, endpoint=True)] = True
    if dilations:
        b = binary_dilation(b, iterations=dilations)
    result = analyze_volume(b.astype('f'), (0.30, 0.20, 0.20), Settings3D(), binary=b)
    assert result.enhanced is None
    assert not np.any(result.labels[~b])
    expected = [0] if offset == 1 else [1, 1]
    assert [f['RejoiningPathCount'] for f in result.fibers] == expected
    assert all(f['ComponentPathCount'] == len(expected) for f in result.fibers)
