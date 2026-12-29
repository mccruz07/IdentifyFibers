"""A bend can hit the projected tangent while preserving a curved ridge."""
import numpy as np

from identifyfibers_engine.fire2d import _next_step, trace_network


def test_curved_arm_can_leave_the_initial_tangent_without_crossing_background():
    mask = np.ones((17, 17), bool)
    mask[8, 12:] = False
    d = np.ones(mask.shape, float)
    d[8, 8:12] = [3., 3., 2., 1.]
    d[6, 12] = 3.
    limits = {r: np.cos(np.deg2rad(35)) for r in range(1, 7)}

    def peaks(point, radius, all_foreground):
        return [np.array([6, 12])] if radius == 4 else []

    args = (8, 8), np.array([0., 1.]), d, mask, limits, peaks
    assert _next_step(*args)[0] is None
    target, _, pixels = _next_step(*args, bend=True)
    assert target == (6, 12)
    assert all(mask[p] for p in pixels)
    assert _next_step(*args, seen={target}, bend=True)[0] is None


def test_separate_caps_are_never_bridged():
    mask = np.zeros((48, 120), bool)
    mask[20:25, 5:52] = True
    mask[20:25, 55:114] = True
    paths, _, _ = trace_network(mask)
    assert len(paths) == 2
    assert all(mask[tuple(p.T)].all() for p in paths)
    assert all((p[:, 1] < 52).all() or (p[:, 1] >= 55).all() for p in paths)


def test_development_bend_connects_both_caps_in_one_trace():
    # Explicit development example, not an independent holdout.
    from audits.synthetic.phantoms import CASES, evaluate, generate
    case = "dim_curve"
    data = generate(2, case, np.random.default_rng([0, 2, CASES.index(case)]))
    result = evaluate(*data, binary=False, directional=True)
    assert result["predictions"] == result["paired"] == 1
    assert result["split"] == 0
