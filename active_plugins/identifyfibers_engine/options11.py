"""Optional measurements. Saved pipelines opt into each output separately."""

import numpy as np
from cellprofiler_core.constants.measurement import COLTYPE_FLOAT
from cellprofiler_core.image import Image
from cellprofiler_core.setting import Binary, ValidationError
from cellprofiler_core.setting.subscriber import ImageSubscriber
from cellprofiler_core.setting.text import Float, ImageName
from .probability11 import PROBABILITY

DEFAULTS = ("None", "0.5", "No", "No", "FiberReview", "No", "5.0")
STABILITY = ("StabilityScore", "LengthRange_px")


def create(m):
    m.probability_image = ImageSubscriber(
        "Select the foreground probability map", "None",
        doc="Supply a separate, aligned grayscale map in [0, 1] with high values on fibers. Select the original signal above. Match the grid, crop and voxel spacing. Inspect loaded values before tracing. A label image is not a probability map.",
    )
    m.probability_cutoff = Float(
        "Minimum foreground probability", 0.5, minval=0.0, maxval=1.0,
        doc="Retain values at or above the cutoff. Use a value above 0 and up to 1. Lower it if weak fibers break. Raise it if background joins neighbors. Check both effects on independent fields. The default is an example, not a calibrated operating point. In 2D, minimum area and minimum length still apply. Closing is disabled.",
    )
    m.measure_network = Binary(
        "Measure space between accepted fibers?", False,
        doc="Measure occupied fraction and the mean distance from eligible background samples to the nearest accepted region. Space near the image edge or an excluded area may be censored. Read the uncensored fraction alongside the distance. Units are pixels in 2D and micrometers in 3D. This is not a pore diameter.",
    )
    m.save_review = Binary(
        "Create a 2D tracing review image?", False,
        doc="Green marks accepted regions, cyan their centerlines, white shared centers, yellow short rejected traces and magenta uncovered skeleton. A dark gray trace is other unassigned foreground. Use the original signal to check whether a gap is real. Save the RGB image with SaveImages.",
    )
    m.review_name = ImageName(
        "Name the tracing review image", "FiberReview",
        doc="Choose a unique name. The image is a visual check only. Measure intensities on the original channel.",
    )
    m.audit_stability = Binary(
        "Test sensitivity to the 2D threshold?", False,
        doc="Repeat segmentation with a lower and higher threshold correction. This costs two additional analyses. Fiber_StabilityScore is the smaller of the two matched region Dice scores. Fiber_LengthRange_px reports length spread when both matches exist. An unchanged artifact also scores 1. Never use this measure as an accuracy cutoff.",
    )
    m.stability_percent = Float(
        "Relative threshold change (%)", 5.0, minval=0.0, maxval=100.0,
        doc="Choose a relative change above 0 and below 100 percent. At 5 percent a factor of 1 is tested at 0.95 and 1.05. Set the range before comparing groups. Very narrow bounds can clip both tests to the same threshold.",
    )


def settings(m):
    return [m.probability_image, m.probability_cutoff, m.measure_network,
            m.save_review, m.review_name, m.audit_stability, m.stability_percent]


def probability(m):
    s = m.vol_seg if m.workflow.value == m.VOLUME else m.threshold_method
    return s.value == PROBABILITY


def can_audit(m):
    return m.workflow.value != m.VOLUME and m.threshold_method.value in m._automatic_methods


def visible(m):
    advanced = m.show_advanced.value
    result = []
    if advanced or m.measure_network.value:
        result.append(m.measure_network)
    if m.workflow.value != m.VOLUME:
        if advanced or m.save_review.value:
            result.append(m.save_review)
        if m.save_review.value:
            result.append(m.review_name)
        if can_audit(m) and (advanced or m.audit_stability.value):
            result.append(m.audit_stability)
            if m.audit_stability.value:
                result.append(m.stability_percent)
    return result


def images(m):
    return [m.review_name] if m.workflow.value != m.VOLUME and m.save_review.value else []


def validate(m):
    if probability(m):
        if m.probability_image.value in ("None", "", m.input_image.value):
            raise ValidationError("Select a separate foreground probability map.", m.probability_image)
        if not 0 < m.probability_cutoff.value <= 1:
            raise ValidationError("Use a cutoff above 0 and at most 1.", m.probability_cutoff)
    if can_audit(m) and m.audit_stability.value and not 0 < m.stability_percent.value < 100:
        raise ValidationError("Use a percentage above 0 and below 100.", m.stability_percent)


def network_keys(volume):
    return ("OccupiedFraction", "UncensoredVoidFraction", "MeanVoidClearance_" + ("um" if volume else "px"))


def schema(m, pipeline):
    vol = m.workflow.value == m.VOLUME
    suffix = m._volume_suffix(pipeline) if vol else m._instance_suffix(pipeline)
    rows = []
    if not vol and m.threshold_method.value == "Oriented tracks":
        rows.append(("Image", "FiberEvidence", "CrowdedGroups" + suffix, COLTYPE_FLOAT))
        rows.append((m.output_objects.value, "Fiber", "SharedCenterPixels", COLTYPE_FLOAT))
    if probability(m):
        rows.append(("Image", "FiberEvidence", "ProbabilityCutoff" + suffix, COLTYPE_FLOAT))
    if m.measure_network.value:
        rows.extend(("Image", "FiberNetwork", k + suffix, COLTYPE_FLOAT) for k in network_keys(vol))
    if can_audit(m) and m.audit_stability.value:
        rows.extend((m.output_objects.value, "Fiber", k, COLTYPE_FLOAT) for k in STABILITY)
        rows.append(("Image", "FiberEvidence", "ThresholdChangePct" + suffix, COLTYPE_FLOAT))
    from . import setup20
    return rows + setup20.schema(m, vol, suffix)


def review_image(result):
    """Only measured states are displayed. Accepted lines take precedence at contacts."""
    lab = result.label_image
    rgb = np.zeros(lab.shape + (3,), dtype=np.float32)
    rgb[result.binary_mask] = (.25, .25, .25)
    rgb[lab > 0] = (0., .55, .25)
    rgb[result.uncovered_skeleton] = (1., .1, .8)
    rgb[result.rejected_short] = (1., .82, 0.)
    seen = np.zeros(lab.shape, dtype=bool)
    for f in result.fibers:
        where = tuple(f.coordinates.T)
        shared = seen[where]
        rgb[where] = (0., .85, 1.)
        if shared.any():
            rgb[tuple(f.coordinates[shared].T)] = 1.
        seen[where] = True
    return rgb


def record(m, workspace, result, domain, parents, spacing, settings=None, signal=None):
    vol = m.workflow.value == m.VOLUME
    store = workspace.measurements
    suffix = m._volume_suffix(workspace.pipeline) if vol else m._instance_suffix(workspace.pipeline)
    if not vol and m.threshold_method.value == "Oriented tracks":
        overlap = np.zeros(result.label_image.shape, dtype=np.int32)
        for fiber in result.fibers:
            overlap[tuple(fiber.coordinates.T)] += 1
        shared = np.asarray([np.count_nonzero(overlap.ravel()[np.unique(
            np.ravel_multi_index(tuple(f.coordinates.T), overlap.shape))] > 1)
                             for f in result.fibers], dtype=float)
        store.add_image_measurement("FiberEvidence_CrowdedGroups" + suffix, float(result.crowded_track_groups))
        store.add_measurement(m.output_objects.value, "Fiber_SharedCenterPixels", shared)
    if probability(m):
        store.add_image_measurement("FiberEvidence_ProbabilityCutoff" + suffix, m.probability_cutoff.value)
    if m.measure_network.value:
        from .network11 import network_metrics
        labels = result.labels if vol else result.label_image
        valid = np.isfinite(signal)
        if domain is not None:
            valid &= domain
        occupied, eligible, mean = network_metrics(labels, valid, parents, spacing)
        for key, value in zip(network_keys(vol), (occupied, eligible, mean)):
            store.add_image_measurement("FiberNetwork_" + key + suffix, value)
    if images(m):
        parent = workspace.image_set.get_image(m.input_image.value, must_be_grayscale=True)
        opts = {"mask": domain} if domain is not None else {}
        workspace.image_set.add(m.review_name.value, Image(review_image(result), parent_image=parent, **opts))
    if can_audit(m) and m.audit_stability.value:
        from .stability11 import audit
        scores, spreads = audit(result, signal, parents, domain, settings, m.stability_percent.value)
        for key, value in zip(STABILITY, (scores, spreads)):
            store.add_measurement(m.output_objects.value, "Fiber_" + key, value)
        store.add_image_measurement("FiberEvidence_ThresholdChangePct" + suffix, m.stability_percent.value)
