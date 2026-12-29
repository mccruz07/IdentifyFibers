"""Algorithmic core for two-dimensional fiber extraction.

The implementation is independent of CellProfiler. It accepts a grayscale
image and, optionally, a label image defining parent objects. Every non-zero
label is analyzed independently, so fibers are clipped at object boundaries.

This is an original Python implementation inspired by the scientific problem
addressed by CT-FIRE. It is not a port and is not expected to reproduce
CT-FIRE fiber identities numerically.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Optional
from math import sqrt

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from .geometry import partition_competition, coverage_diagnostic
from .path_identity import _prepare_signal, resolve_shared_tails, resolve_shared_segments
from .testcache11 import reuse_sato
from .thresholds import threshold_otsu
from skimage import exposure, feature, filters, morphology, segmentation, measure


@dataclass(frozen=True)
class FiberSettings:
    """Settings controlling enhancement, segmentation and path filtering."""

    tracing_method: str = "skeleton"
    min_width: float = 1.0
    max_width: float = 8.0
    num_scales: int = 4
    threshold_method: str = "otsu"
    threshold_value: float = 0.15
    threshold_percentile: float = 75.0
    threshold_correction: float = 1.0
    threshold_lower: float = 0.0
    threshold_upper: float = 1.0
    minimum_length: float = 15.0
    minimum_area: int = 10
    closing_radius: int = 1
    reconstruct_crossings: bool = True
    crossing_search_radius: int = 4
    crossing_max_angle: float = 35.0
    tangent_points: int = 5
    pixel_size: float = 1.0
    polarity: str = "bright"  # bright or dark
    boundary_direction_weight: float = 1.0
    refine_junctions: bool = False
    bridge_gaps: bool = False
    protect_valleys: bool = False

    def validate(self) -> None:
        if not np.isfinite([self.min_width, self.max_width, self.minimum_length,
                            self.pixel_size, self.threshold_correction]).all():
            raise ValueError("Width, length, pixel size and threshold correction must be finite.")
        if not np.isfinite(self.boundary_direction_weight) or self.boundary_direction_weight < 0:
            raise ValueError("Object boundary direction guidance must be finite and nonnegative")
        if self.tracing_method not in {"skeleton", "distance_guided", "fire2d"}:
            raise ValueError("Unknown tracing method")
        if self.min_width <= 0 or self.max_width < self.min_width:
            raise ValueError("Fiber widths must satisfy 0 < min_width <= max_width")
        if self.num_scales < 1:
            raise ValueError("num_scales must be at least 1")
        if self.threshold_method not in {"otsu", "li", "percentile", "manual", "directional hysteresis", "ridge hysteresis", "ridge + contact check", "ridge + transverse support", "coherence hysteresis", "oriented tracks"}:
            raise ValueError("Unknown threshold method")
        if self.threshold_correction <= 0 or not 0 <= self.threshold_lower <= self.threshold_upper <= 1:
            raise ValueError("Threshold correction must be positive and bounds must satisfy 0 <= lower <= upper <= 1")
        if not 0 <= self.threshold_value <= 1:
            raise ValueError("threshold_value must be in [0, 1]")
        if not 0 <= self.threshold_percentile <= 100:
            raise ValueError("threshold_percentile must be in [0, 100]")
        if self.minimum_length < 0 or self.pixel_size <= 0:
            raise ValueError("minimum_length must be nonnegative and pixel_size positive")
        if self.polarity not in {"bright", "dark"}:
            raise ValueError("polarity must be bright or dark")
        if self.crossing_search_radius < 1 or self.tangent_points < 2:
            raise ValueError("crossing_search_radius must be >= 1 and tangent_points >= 2")
        if not 0 <= self.crossing_max_angle <= 90:
            raise ValueError("crossing_max_angle must be in [0, 90]")


@dataclass
class Fiber:
    """One extracted centerline and its measurements."""

    number: int
    parent_object: int
    coordinates: np.ndarray
    length: float
    centerline_length: float
    end_to_end_length: float
    straightness: float
    tortuosity: float
    orientation: float
    width_mean: float
    width_median: float
    width_maximum: float
    curvature_mean: float
    curvature_maximum: float
    intensity_mean: float
    intensity_maximum: float
    intensity_integrated: float
    center_y: float
    center_x: float
    start_y: float
    start_x: float
    end_y: float
    end_x: float
    nearest_distance: float = float("nan")
    neighbor_alignment: float = float("nan")
    isolated: int = 0
    component_path_count: int = 1
    touches_analysis_edge: int = 0
    ridge_pair_warning: int = 0
    contact_refined: int = 0
    shared_centerline_fraction: float = 0.
    flank_support_fraction: float = float("nan")
    # Optional QC fields are absent from serialized legacy observations.
    junction_refined: int = field(default=0, init=False)
    valley_refined: int = field(default=0, init=False)
    assigned_width_mean: float = field(default=float("nan"), init=False)
    inferred_length: float = field(default=0., init=False)
    observed_length: float = field(default=float("nan"), init=False)


def measure_neighbors(fibers, radius):
    """Centroid distance and axial alignment within radius, per parent region."""
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("Neighborhood radius must be positive")
    groups = {}
    for fiber in fibers:
        groups.setdefault(fiber.parent_object, []).append(fiber)
    for group in groups.values():
        xy = np.array([(f.center_y, f.center_x) for f in group], dtype=float)
        tree = cKDTree(xy)
        distances, _ = tree.query(xy, k=2) if len(group) > 1 else (None, None)
        for index, fiber in enumerate(group):
            fiber.nearest_distance = float(distances[index, 1]) if distances is not None else float("nan")
            neighbors = [j for j in tree.query_ball_point(xy[index], radius) if j != index]
            fiber.isolated = int(not neighbors)
            fiber.neighbor_alignment = float("nan")
            if neighbors and np.isfinite(fiber.orientation):
                angles = np.array([group[j].orientation for j in neighbors], dtype=float)
                angles = angles[np.isfinite(angles)]
                if angles.size:
                    fiber.neighbor_alignment = float(np.mean((1 + np.cos(np.deg2rad(2 * (angles - fiber.orientation)))) / 2))


@dataclass
class FiberAnalysisResult:
    fibers: list[Fiber] = field(default_factory=list)
    enhanced: np.ndarray | None = None
    binary_mask: np.ndarray | None = None
    skeleton: np.ndarray | None = None
    label_image: np.ndarray | None = None
    rejected_short: np.ndarray | None = None
    uncovered_skeleton: np.ndarray | None = None
    coverage_percent: float = float("nan")
    reference_skeleton_pixels: int = 0
    resolved_shared_tails: int = 0
    resolved_shared_segments: int = 0
    assigned_contrast_percent: float = float("nan")
    crowded_track_groups: int = 0


_NEIGHBORS = tuple(
    (dy, dx)
    for dy in (-1, 0, 1)
    for dx in (-1, 0, 1)
    if not (dy == 0 and dx == 0)
)


def centerline_labels(fibers, shape):
    """Label accepted centerline pixels for visual quality control.

    At shared pixels the last fiber wins; such crossings are therefore not
    represented as distinct overlapping labels. This never changes objects.
    """
    labels = np.zeros(shape, dtype=np.int32)
    for fiber in fibers:
        coords = np.asarray(fiber.coordinates, dtype=int)
        if coords.size:
            labels[coords[:, 0], coords[:, 1]] = fiber.number
    return labels


def _normalize(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    values = image[mask & np.isfinite(image)]
    if values.size == 0:
        return np.zeros(image.shape, dtype=np.float32)
    low, high = np.percentile(values, (1.0, 99.5))
    if high <= low:
        # A rare fiber can occupy less than the upper percentile's tail.
        low, high = values.min(), values.max()
        if high <= low:
            return np.zeros(image.shape, dtype=np.float32)
    result = exposure.rescale_intensity(image, in_range=(low, high), out_range=(0.0, 1.0))
    result = np.asarray(result, dtype=np.float32)
    result[~mask] = 0
    result[~np.isfinite(result)] = 0
    return result


_TILE_SIDE = 1024


def _sato_margin(sigma):
    # Include both Gaussian derivative supports as well as the finite
    # difference stencil used by the CellProfiler 4.2 scikit-image build.
    return max(16, int(np.ceil(8 * sigma)) + 3)


def _sato_tile(normalized, sigmas):
    """Stream 2D Sato scales using the CellProfiler 4.2.8 discretization.

    Invert before smoothing with zero padding. Take finite differences in
    column, row order (including the mixed derivative). Newer versions of
    skimage.filters.sato use different derivatives, so delegating to the
    installed default can change which weak paths survive a threshold.
    """
    image = 1 - normalized
    response = np.zeros(image.shape, dtype=float)
    for sigma in sigmas:
        dy, dx = np.gradient(ndi.gaussian_filter(image, sigma, mode="constant"))
        hessian = (np.gradient(dx, axis=1), np.gradient(dx, axis=0),
                   np.gradient(dy, axis=0))
        del dx, dy
        # CP 4.2.8 scales the derivatives in their original precision.
        # In NumPy 2 an np.float64 scale would promote even a float32
        # in-place product before rounding it back to the destination.
        factor = hessian[0].dtype.type(sigma ** 2)
        for element in hessian:
            element *= factor
        large, small = feature.hessian_matrix_eigvals(hessian)
        np.maximum(large, small, out=large)
        np.fmax(large, response, out=response)
        del hessian, element, large, small
    return response


def _sato_response(normalized, sigmas):
    """Bound the multiscale filter workspace without splitting any traces."""
    height, width = normalized.shape
    if min(height, width)<2:  # A cross-section needs two sampled dimensions.
        return np.zeros_like(normalized, dtype=np.float32)
    step = _TILE_SIDE
    if max(height, width) <= step:
        return _sato_tile(normalized, sigmas)
    margin = _sato_margin(max(sigmas))
    result = np.empty_like(normalized, dtype=np.float32)
    for y in range(0, height, step):
        for x in range(0, width, step):
            lo, left = max(0, y - margin), max(0, x - margin)
            bottom, right = min(height, y + step), min(width, x + step)
            patch = normalized[lo:bottom + margin, left:right + margin]
            response = _sato_tile(patch, sigmas)
            result[y:bottom, x:right] = response[y-lo:bottom-lo, x-left:right-left]
            del response
    return result


def _contrast_image(image, mask, settings):
    # The percentiles are asymmetric. Reverse dark contrast before
    # normalization so dim fibers are clipped at the same end of the
    # distribution as bright fibers. Promote unsigned input first.
    if settings.polarity == "dark":
        image = np.negative(image, dtype=np.float64)
    return _normalize(image, mask)


def _enhance(image: np.ndarray, mask: np.ndarray, settings: FiberSettings, signal=None) -> np.ndarray:
    normalized = _contrast_image(image, mask, settings) if signal is None else signal
    # A constant ROI carries no ridge signal. Inverting a zero image before
    # zero-padded Gaussian smoothing would create a false acquisition edge
    # and could report thresholds even on a blank field.
    if not np.any(normalized):
        return normalized
    if settings.threshold_method == "ridge hysteresis":
        # A square-root transform stabilizes count-dependent variance.
        # It is for ridge detection only. Keep measurements in input units.
        normalized = np.sqrt(normalized)
    sigmas = np.linspace(
        max(0.5, settings.min_width / 2.0),
        max(0.5, settings.max_width / 2.0),
        settings.num_scales,
    )
    response = _sato_response(normalized, sigmas)
    response = _normalize(np.asarray(response, dtype=np.float32), mask)
    response[~mask] = 0
    return response


def _segment(enhanced: np.ndarray, region: np.ndarray, settings: FiberSettings, source=None, evidence=None, signal=None, cut_log=None) -> np.ndarray:
    if settings.threshold_method in ("directional hysteresis", "ridge hysteresis"):
        from .directional import hysteresis, foreground_support, _ridge_support
        if source is None:
            raise ValueError("Directional hysteresis requires the original grayscale image")
        domain = region
        if settings.threshold_method == "ridge hysteresis":
            if signal is None:
                signal = _contrast_image(source, region, settings)
            foreground = foreground_support(signal, region)
            domain = foreground & _ridge_support(signal, region, settings, evidence)
            if evidence is not None:
                background = signal[region & ~foreground]
                if background.size:
                    evidence.update(signal=signal, foreground=foreground, bg=background.mean(), noise=background.std())
                del background
            del foreground
        # Closing cannot introduce a bridge through an observed dark valley.
        return _clean_mask(hysteresis(enhanced, region, settings, source, domain, evidence, cut_log), domain, settings)
    values = enhanced[region]
    values = values[np.isfinite(values)]
    if values.size == 0 or np.max(values) <= 0:
        return np.zeros(region.shape, dtype=bool)
    if settings.threshold_method == "otsu":
        positive = values[values > 0]
        threshold = threshold_otsu(positive) if positive.size else 1.0
    elif settings.threshold_method == "li":
        positive = values[values > 0]
        threshold = filters.threshold_li(positive) if positive.size and np.ptp(positive) > 0 else (float(positive[0]) if positive.size else 1.0)
    elif settings.threshold_method == "percentile":
        threshold = np.percentile(values, settings.threshold_percentile)
    else:
        threshold = settings.threshold_value
    threshold = float(np.clip(threshold * settings.threshold_correction, settings.threshold_lower, settings.threshold_upper))
    if cut_log is not None:
        cut_log.append((float(threshold), float(threshold)))
    binary = region & (enhanced >= threshold) & (enhanced > 0)
    return _clean_mask(binary, region, settings)


def _clean_mask(binary, region, settings):
    """Apply closing and the tracing network's eight-connected area criterion."""
    if settings.closing_radius > 0:
        binary = morphology.closing(binary, morphology.disk(settings.closing_radius)) & region
    components, _ = ndi.label(binary, structure=np.ones((3, 3), dtype=bool))
    # Threshold once per component before broadcasting to individual pixels.
    keep = np.bincount(components.ravel()) >= settings.minimum_area
    keep[:1] = False
    return keep[components]


def _neighbors(point: tuple[int, int], pixels: set[tuple[int, int]]) -> list[tuple[int, int]]:
    y, x = point
    # Do not add a diagonal shortcut when an orthogonal connection exists.
    # Such triangles turn ordinary pixel-scale bends into false junctions.
    return sorted((y + dy, x + dx) for dy, dx in _NEIGHBORS
                  if (y + dy, x + dx) in pixels
                  and not (dy and dx and ((y + dy, x) in pixels or (y, x + dx) in pixels)))


def _edge_key(a: tuple[int, int], b: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
    return (a, b) if a <= b else (b, a)


def _trace_paths(skeleton: np.ndarray) -> list[np.ndarray]:
    """Split a skeleton into ordered paths between endpoints and junctions."""

    pixels = {tuple(p) for p in np.argwhere(skeleton)}
    if not pixels:
        return []
    adjacency = {p: _neighbors(p, pixels) for p in pixels}
    nodes = {p for p, ns in adjacency.items() if len(ns) != 2}
    visited: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    paths: list[np.ndarray] = []

    for start in sorted(nodes):
        for nxt in adjacency[start]:
            edge = _edge_key(start, nxt)
            if edge in visited:
                continue
            visited.add(edge)
            path = [start, nxt]
            previous, current = start, nxt
            while current not in nodes:
                candidates = [p for p in adjacency[current] if p != previous]
                if not candidates:
                    break
                following = candidates[0]
                visited.add(_edge_key(current, following))
                path.append(following)
                previous, current = current, following
            paths.append(np.asarray(path, dtype=np.int32))

    # Components that contain no endpoints or junctions are closed loops.
    for start in sorted(pixels):
        remaining = [n for n in adjacency[start] if _edge_key(start, n) not in visited]
        if not remaining:
            continue
        path = [start]
        previous = None
        current = start
        while True:
            candidates = [
                n for n in adjacency[current]
                if n != previous and _edge_key(current, n) not in visited
            ]
            if not candidates:
                break
            following = candidates[0]
            visited.add(_edge_key(current, following))
            path.append(following)
            previous, current = current, following
            if current == start:
                break
        if len(path) > 1:
            paths.append(np.asarray(path, dtype=np.int32))
    return paths


def _endpoint_tangent(path: np.ndarray, endpoint: int, points: int) -> np.ndarray | None:
    """Return the unit vector pointing from a junction into a branch."""

    if len(path) < 2:
        return None
    step = min(points - 1, len(path) - 1)
    if endpoint == 0:
        vector = path[step].astype(float) - path[0].astype(float)
    else:
        vector = path[-step - 1].astype(float) - path[-1].astype(float)
    norm = np.linalg.norm(vector)
    return vector / norm if norm > 0 else None


def _junction_regions(skeleton: np.ndarray, radius: int) -> np.ndarray:
    pixels = {tuple(p) for p in np.argwhere(skeleton)}
    junctions = np.zeros_like(skeleton, dtype=bool)
    for point in pixels:
        if len(_neighbors(point, pixels)) > 2:
            junctions[point] = True
    if not np.any(junctions):
        return np.zeros(skeleton.shape, dtype=np.int32)
    expanded = morphology.dilation(junctions, morphology.disk(radius))
    return ndi.label(expanded)[0].astype(np.int32)


def _skeleton_connector(a, b, skeleton, radius):
    """Shortest local route in skeleton steps, with no interpolation across background."""
    from collections import deque
    start, target = tuple(map(int, a)), tuple(map(int, b))
    if start == target:
        return np.asarray([start], dtype=np.int32)
    margin = radius + 1
    lo = np.maximum(np.minimum(a, b) - margin, 0).astype(int)
    hi = np.minimum(np.maximum(a, b) + margin + 1, skeleton.shape).astype(int)
    pixels = {tuple(p + lo) for p in np.argwhere(skeleton[lo[0]:hi[0], lo[1]:hi[1]])}
    queue, previous = deque([start]), {start: None}
    while queue:
        point = queue.popleft()
        if point == target:
            route = []
            while point is not None:
                route.append(point)
                point = previous[point]
            route = np.asarray(route[::-1], dtype=np.int32)
            return route if _path_length(route, 1) <= 2 * radius + 2 else None
        for neighbor in _neighbors(point, pixels):
            if neighbor not in previous:
                previous[neighbor] = point
                queue.append(neighbor)
    return None


def _merge_paths_at_crossings(
    paths: list[np.ndarray], skeleton: np.ndarray, settings: FiberSettings
) -> list[np.ndarray]:
    """Reconnect branches through junctions using local directional continuity.

    Each branch endpoint can be paired only once. Candidate pairs must terminate
    in the same dilated junction region and their outward tangent vectors must
    form a nearly straight continuation. Connectors must follow a short local
    skeleton route without doubling back through branch interiors.
    Greedy selection is deterministic and
    begins with the smallest angular deflection.
    """

    if not settings.reconstruct_crossings or len(paths) < 2:
        return paths
    regions = _junction_regions(skeleton, settings.crossing_search_radius)
    if regions.max() == 0:
        return paths

    endpoint_region: dict[tuple[int, int], int] = {}
    tangents: dict[tuple[int, int], np.ndarray] = {}
    for index, path in enumerate(paths):
        if len(path) < 2:
            continue
        for endpoint, coordinate in ((0, path[0]), (1, path[-1])):
            y, x = map(int, coordinate)
            region = int(regions[y, x])
            tangent = _endpoint_tangent(path, endpoint, settings.tangent_points)
            if region > 0 and tangent is not None:
                token = (index, endpoint)
                endpoint_region[token] = region
                tangents[token] = tangent

    candidates: list[tuple[float, float, tuple[int, int], tuple[int, int]]] = []
    tokens = sorted(endpoint_region)
    for position, first in enumerate(tokens):
        for second in tokens[position + 1 :]:
            if first[0] == second[0] or endpoint_region[first] != endpoint_region[second]:
                continue
            p1 = paths[first[0]][0 if first[1] == 0 else -1]
            p2 = paths[second[0]][0 if second[1] == 0 else -1]
            distance = float(np.linalg.norm(p1.astype(float) - p2.astype(float)))
            if distance > 2 * settings.crossing_search_radius + 1:
                continue
            dot = float(np.clip(np.dot(tangents[first], tangents[second]), -1.0, 1.0))
            deflection = float(np.degrees(np.arccos(-dot)))
            if deflection <= settings.crossing_max_angle:
                candidates.append((deflection, distance, first, second))

    links: dict[tuple[int, int], tuple[int, int]] = {}
    connectors = {}
    for _, _, first, second in sorted(candidates):
        if first not in links and second not in links:
            p1 = paths[first[0]][0 if first[1] == 0 else -1]
            p2 = paths[second[0]][0 if second[1] == 0 else -1]
            connector = _skeleton_connector(p1, p2, skeleton, settings.crossing_search_radius)
            if connector is None:
                continue
            # A connection must not double back through either branch interior.
            interior = set(map(tuple, connector[1:-1]))
            branch_interior = set(map(tuple, paths[first[0]][1:-1])) | set(map(tuple, paths[second[0]][1:-1]))
            if interior & branch_interior:
                continue
            links[first] = second
            links[second] = first
            connectors[first] = connector
            connectors[second] = connector[::-1]

    merged: list[np.ndarray] = []
    visited: set[int] = set()
    # Start with chain ends; otherwise starting in the middle consumes only
    # one direction and incorrectly fragments a continuous reconstructed fiber.
    order = sorted(range(len(paths)), key=lambda i: (
        0 if any((i, end) not in links for end in (0, 1)) else 1, i
    ))
    for initial in order:
        if initial in visited:
            continue
        unlinked = [end for end in (0, 1) if (initial, end) not in links]
        entry = unlinked[0] if unlinked else 0
        current, current_entry = initial, entry
        assembled: np.ndarray | None = None
        while current not in visited:
            visited.add(current)
            oriented = paths[current] if current_entry == 0 else paths[current][::-1]
            if assembled is None:
                assembled = oriented.copy()
            else:
                connector = connectors[(current, current_entry)][::-1]
                assembled = np.vstack((assembled, connector[1:], oriented[1:]))
            exit_token = (current, 1 - current_entry)
            next_token = links.get(exit_token)
            if next_token is None or next_token[0] in visited:
                break
            current, current_entry = next_token
        if assembled is not None:
            keep = np.ones(len(assembled), dtype=bool)
            keep[1:] = np.any(assembled[1:] != assembled[:-1], axis=1)
            merged.append(assembled[keep])
    return merged


def _trace_distance_guided(skeleton, distance, settings):
    """Experimental 2D distance-guided graph tracker, inspired by FIRE.

    Traverses skeleton edges from endpoints then remaining junctions; direction
    continuity and distance-to-background guide local branch selection. This is
    not a translation of FIRE and has no curvelet preprocessing.
    """
    pixels = {tuple(p) for p in np.argwhere(skeleton)}
    adjacency = {p: _neighbors(p, pixels) for p in pixels}
    edges = {_edge_key(p, q) for p in pixels for q in adjacency[p]}
    remaining = set(edges)
    paths = []
    # Endpoints make useful starting positions; then consume unused cycles or branches.
    order = sorted(pixels, key=lambda p: (len(adjacency[p]) != 1, -distance[p], p))
    for start in order:
        while any(_edge_key(start, n) in remaining for n in adjacency[start]):
            path = [start]
            while True:
                current = path[-1]
                candidates = [n for n in adjacency[current] if _edge_key(current, n) in remaining]
                if not candidates:
                    break
                if len(path) > 1:
                    origin = np.asarray(path[max(0, len(path)-settings.tangent_points)], float)
                    forward = np.asarray(current, float) - origin
                    norm = np.linalg.norm(forward)
                    scored = []
                    for n in candidates:
                        direction = np.asarray(n, float) - current
                        cosine = float(np.dot(forward, direction) / (norm * np.linalg.norm(direction))) if norm else 1.0
                        angle = float(np.degrees(np.arccos(np.clip(cosine, -1, 1))))
                        if len(adjacency[current]) <= 2 or angle <= settings.crossing_max_angle:
                            medial = distance[n] / (distance[current] + distance[n] + 1e-12)
                            scored.append((-(cosine + 0.15 * medial), n))
                    if not scored:
                        break
                    nxt = min(scored)[1]
                else:
                    nxt = min(candidates, key=lambda n: (-distance[n], n))
                remaining.remove(_edge_key(current, nxt))
                path.append(nxt)
                if nxt == start:
                    break
            if len(path) >= 2:
                paths.append(np.asarray(path, dtype=np.int32))
    return paths


def _inside_distance(mask):
    """Exact 2D distance to background, including a background frame.

    In thin networks most points have an adjacent background pixel. Test
    squared Euclidean distances in ascending order for the remaining points.
    An untested site at radius r is at least ceil(r)-1 pixels from every
    image edge, so one padded sample suffices for every integer offset.
    A broad region goes to SciPy rather than paying for a long shell scan.
    """
    mask = np.asarray(mask, dtype=bool)
    padded = np.ascontiguousarray(np.pad(mask, 1))
    if mask.size < 4096:
        return ndi.distance_transform_edt(padded)[1:-1, 1:-1]
    interior = mask & padded[1:-1, 2:] & padded[1:-1, :-2]
    interior &= padded[2:, 1:-1] & padded[:-2, 1:-1]
    if np.count_nonzero(interior) > mask.size // 3:
        return ndi.distance_transform_edt(padded)[1:-1, 1:-1]
    result = padded.astype(float)
    inner = interior & padded[:-2, :-2] & padded[2:, 2:]
    inner &= padded[2:, :-2] & padded[:-2, 2:]
    result[1:-1, 1:-1][interior] = sqrt(2.)
    y, x = np.nonzero(inner)
    at = (y + 1) * padded.shape[1] + x + 1
    del y, x, interior, inner
    source, dst = padded.ravel(), result.ravel()
    # This cutoff only bounds work. Never truncate a distance at the cap.
    shells = {}
    for dy in range(-12, 13):
        for dx in range(-12, 13):
            d2 = dy*dy + dx*dx
            if 4 <= d2 <= 12*12:
                shells.setdefault(d2, []).append(dy*padded.shape[1] + dx)
    for d2 in sorted(shells):
        if not at.size:
            break
        if d2 >= 9 and at.size > mask.size // 32:
            break
        offsets = shells[d2]
        keep = source[at + offsets[0]]
        for offset in offsets[1:]:
            keep &= source[at + offset]
        dst[at[~keep]] = sqrt(d2)
        at = at[keep]
    if at.size:
        del result, dst, at
        return ndi.distance_transform_edt(padded)[1:-1, 1:-1]
    return result[1:-1, 1:-1]


def _region_statistics(labels, image, origin, fibers, first, touches, sums, size, assigned_width=False):
    """Compute the same 2D moments and axes as regionprops, in label order.

    The path is measured independently. In particular, only the assigned
    pixels of an object contribute to its intensity and inertia tensor.
    Integer coordinate sums give the centroid without a second moment pass.
    Keep order 3 for the central moments to preserve BLAS reduction order.
    """
    boxes = ndi.find_objects(labels)
    tensors = np.empty((len(boxes), 2, 2), dtype=float)
    for i, box in enumerate(boxes):
        label = i + 1
        fiber = fibers[first + i]
        mask = labels[box] == label
        rows, cols = np.nonzero(mask)
        count = len(rows)
        sy, sx = int(rows.sum(dtype=np.int64)), int(cols.sum(dtype=np.int64))
        center = (sy/count, sx/count)
        mu = measure.moments_central(mask.astype(np.uint8), center=center, order=3)
        # Same subtract-after-sum and off-diagonal sign as inertia_tensor.
        trace = mu[2, 0] + mu[0, 2]
        tensors[i, 0, 0] = (trace - mu[2, 0])/mu[0, 0]
        tensors[i, 1, 1] = (trace - mu[0, 2])/mu[0, 0]
        tensors[i, 0, 1] = tensors[i, 1, 0] = -mu[1, 1]/mu[0, 0]
        values = image[box][rows, cols]
        if assigned_width:
            # A union EDT measures a bundle at contact. Provide a second
            # estimate inside the exclusive object, without silently changing
            # the established width definition or borrowing a neighbor's area.
            y, x = fiber.coordinates.T
            own = labels[y, x] == label
            if own.any():
                y, x = y[own] - box[0].start, x[own] - box[1].start
                fiber.assigned_width_mean = float(2 * size * _inside_distance(mask)[y, x].mean())
        fiber.touches_analysis_edge = int(touches[label])
        fiber.intensity_mean = float(values.mean())
        fiber.intensity_maximum = float(values.max())
        fiber.intensity_integrated = float(sums[label])
        fiber.center_y = (sy + count * (box[0].start + origin[0])) / count
        fiber.center_x = (sx + count * (box[1].start + origin[1])) / count
        if origin != (0, 0):
            fiber.coordinates = fiber.coordinates + np.asarray(origin, dtype=fiber.coordinates.dtype)
    axes = np.linalg.eigvalsh(tensors)[:, 1]
    for i, value in enumerate(axes):
        fibers[first + i].length = float(4 * sqrt(max(0., value)) * size)


def _path_length(coords: np.ndarray, pixel_size: float) -> float:
    if len(coords) < 2:
        return 0.0
    steps = np.subtract(coords[1:], coords[:-1], dtype=float)
    return float(np.sqrt(steps[:, 0]**2 + steps[:, 1]**2).sum() * pixel_size)


def _curvature(coords: np.ndarray, pixel_size: float) -> tuple[float, float]:
    if len(coords) < 3:
        return 0.0, 0.0
    points = coords.astype(float) * pixel_size
    steps = points[1:] - points[:-1]
    dy, dx = steps.T
    sizes = np.sqrt(dy*dy + dx*dx)
    n1, n2 = sizes[:-1], sizes[1:]
    dot = dy[:-1]*dy[1:] + dx[:-1]*dx[1:]
    if not sizes.all():
        valid = (n1 > 0) & (n2 > 0)
        if not valid.any():
            return 0.0, 0.0
        dot, n1, n2 = dot[valid], n1[valid], n2[valid]
    cosine = dot / (n1 * n2)
    angle = np.arccos(np.clip(cosine, -1.0, 1.0))
    values = angle / np.maximum((n1 + n2) / 2., np.finfo(float).eps)
    return float(values.mean()), float(values.max())


def _orientation(coords: np.ndarray) -> float:
    if len(coords) < 2:
        return float("nan")
    if np.array_equal(coords[0], coords[-1]):
        coords = coords[:-1]
    xy = coords[:, ::-1].astype(float)
    centered = xy - xy.mean(axis=0)
    covariance = centered.T @ centered
    values, vectors = np.linalg.eigh(covariance)
    if values[-1] <= 0 or values[-1] - values[-2] <= 1e-6 * values[-1]:
        return float("nan")
    vx, vy = vectors[:, -1]
    return float(np.degrees(np.arctan2(vy, vx)) % 180.0)


def _measure_path(
    number: int,
    parent: int,
    coords: np.ndarray,
    image: np.ndarray,
    distance: np.ndarray,
    settings: FiberSettings,
    origin=(0, 0),
    length=None,
) -> Fiber:
    local = coords
    y, x = local[:, 0], local[:, 1]
    # Use global positions for PCA and geometry even while sampling a crop.
    # Subtracting different means can otherwise perturb axial angles by ulps.
    if origin != (0, 0):
        coords = local + np.asarray(origin, dtype=local.dtype)
    if length is None:
        length = _path_length(coords, settings.pixel_size)
    end_to_end = float(np.linalg.norm((coords[-1] - coords[0]).astype(float)) * settings.pixel_size)
    straightness = end_to_end / length if length > 0 else float("nan")
    widths = 2.0 * distance[y, x] * settings.pixel_size
    if settings.bridge_gaps:
        # A gap is a hypothesis about identity. It contributes no width
        # observations and is never painted into the measured foreground.
        widths = widths[widths > 0]
    curvature_mean, curvature_maximum = _curvature(coords, settings.pixel_size)
    # Only the assigned region defines the object's centroid and intensity.
    # _region_statistics fills both once all pixels have a unique owner.
    pending = float("nan")
    return Fiber(
        number=number,
        parent_object=parent,
        coordinates=local,
        length=length,
        centerline_length=length,
        end_to_end_length=end_to_end,
        straightness=straightness,
        tortuosity=(length / end_to_end if end_to_end > 0 else float("nan")),
        orientation=_orientation(coords),
        width_mean=float(widths.mean()),
        width_median=float(np.median(widths)),
        width_maximum=float(widths.max()),
        curvature_mean=curvature_mean,
        curvature_maximum=curvature_maximum,
        intensity_mean=pending, intensity_maximum=pending,
        intensity_integrated=pending, center_y=pending, center_x=pending,
        start_y=float(coords[0, 0]), start_x=float(coords[0, 1]),
        end_y=float(coords[-1, 0]), end_x=float(coords[-1, 1]),
    )


def _parent_boxes(labels, margin=0):
    """Visit parent IDs in numeric order, including all islands of each ID.

    Compact sparse IDs before calling find_objects, which would otherwise
    allocate one entry per integer through the largest label.
    """
    if not labels.size:
        return
    maximum = int(labels.max())
    if maximum <= min(labels.size, 65536):
        dense = labels.astype(np.int32, copy=False)
        ids = range(1, maximum + 1)
    else:
        ids = np.unique(labels[labels > 0])
        dense = np.zeros_like(labels, dtype=np.int32)
        positive = labels > 0
        dense[positive] = np.searchsorted(ids, labels[positive]) + 1
    for parent, box in zip(ids, ndi.find_objects(dense)):
        if box is not None:
            yield int(parent), tuple(
                slice(max(0, axis.start - margin), min(size, axis.stop + margin))
                for axis, size in zip(box, labels.shape)
            )


def analyze_fibers(
    image: np.ndarray,
    labels: Optional[np.ndarray] = None,
    mask: Optional[np.ndarray] = None,
    settings: Optional[FiberSettings] = None,
    segmentation_mask: Optional[np.ndarray] = None,
    cut_log=None,
) -> FiberAnalysisResult:
    """Identify and measure fibers in a whole image or within labeled objects.

    When ``labels`` is supplied, every positive label is processed separately.
    Fibers crossing a parent boundary are clipped at that boundary. If labels
    is omitted, the valid mask is treated as one parent region with identifier 0.
    A supplied cut_log list receives the actual (low, high) normalized
    response cutoffs in each region where thresholds are computed.
    """

    settings = settings or FiberSettings()
    settings.validate()
    oriented = settings.threshold_method == "oriented tracks"
    if oriented and (segmentation_mask is not None or settings.refine_junctions or settings.protect_valleys or settings.bridge_gaps):
        raise ValueError("Oriented tracks requires grayscale input and its own path assembly.")
    if settings.refine_junctions or settings.bridge_gaps or settings.protect_valleys:
        if segmentation_mask is not None or settings.tracing_method != "fire2d":
            raise ValueError("Additional identity checks require grayscale FIRE tracing.")
        if settings.protect_valleys and settings.threshold_method not in (
                "ridge hysteresis", "ridge + contact check"):
            raise ValueError("Valley separation requires Ridge hysteresis or Ridge + contact check.")
    # Both optional methods start with Ridge. Transverse support can
    # change the mask. The contact check alone changes only traced paths.
    transverse = settings.threshold_method == "ridge + transverse support"
    contacts = transverse or settings.threshold_method == "ridge + contact check"
    check_contacts = contacts and segmentation_mask is None
    if contacts:
        settings = replace(settings, threshold_method="ridge hysteresis")
    image = np.asarray(image)
    if image.ndim != 2:
        raise ValueError("IdentifyFibers currently supports two-dimensional grayscale images")
    if mask is not None and np.shape(mask) != image.shape:
        raise ValueError("mask and image must have the same shape")
    valid = np.isfinite(image)
    if mask is not None:
        valid &= np.asarray(mask, dtype=bool)
    if segmentation_mask is not None:
        segmentation_mask = np.asarray(segmentation_mask, dtype=bool)
        if segmentation_mask.shape != image.shape:
            raise ValueError("segmentation mask and image must have the same shape")
    if labels is not None:
        labels = np.asarray(labels)
        if labels.shape != image.shape or labels.ndim != 2:
            raise ValueError("labels and image must be two-dimensional and have the same shape")
        if not np.issubdtype(labels.dtype, np.integer) and labels.dtype != bool:
            if not np.issubdtype(labels.dtype, np.floating) or not np.isfinite(labels).all() or np.any(labels != np.floor(labels)):
                raise ValueError("Parent labels must be nonnegative integers.")
        if np.any(labels < 0):
            raise ValueError("Parent labels must be nonnegative integers.")
        # Keep a halo around each masked field for finite Gaussian support,
        # derivative stencils, morphology, peak selection and tensor smoothing.
        # Clipping at the acquisition edge preserves real boundary conditions.
        sigma = max(0.5, settings.max_width / 2)
        margin = max(_sato_margin(sigma), 2 * settings.closing_radius + 1)
        if segmentation_mask is None and settings.threshold_method == "coherence hysteresis":
            from . import coherence
            # Prevent the reflected border of a crop from acting as a
            # second copy of the same parent during background estimation.
            margin = max(margin, coherence.support_margin(settings))
        regions = _parent_boxes(labels, margin)
    else:
        regions = [(0, tuple(slice(0, n) for n in image.shape))]

    combined_enhanced = np.zeros(image.shape, dtype=np.float32)
    combined_binary = np.zeros(image.shape, dtype=bool)
    combined_skeleton = np.zeros(image.shape, dtype=bool)
    output_labels = np.zeros(image.shape, dtype=np.int32)
    rejected_short = np.zeros(image.shape, dtype=bool)
    uncovered_skeleton = np.zeros(image.shape, dtype=bool)
    reference_count = 0
    total_contrast = assigned_contrast = 0.
    resolved_shared_tails = 0
    resolved_shared_segments = 0
    crowded = 0
    fibers: list[Fiber] = []

    source = image
    for parent, box in regions:
        image = source[box]
        origin = (box[0].start, box[1].start)
        region = valid if labels is None else (valid[box] & (labels[box] == parent))
        if not np.any(region):
            continue
        # QC before segmentation. Include also regions where no trajectory
        # survives, so a missed fiber cannot disappear from the denominator.
        # One median per parent keeps unrelated backgrounds separate.
        sample = image[region]
        baseline = float(np.median(sample, overwrite_input=True))
        polarity_sign = 1. if settings.polarity == "bright" else -1.
        excess = np.subtract(sample, baseline, dtype=np.float64)
        excess *= polarity_sign
        np.maximum(excess, 0., out=excess)
        total_contrast += float(excess.sum())
        del sample, excess
        # Share the original normalized signal across enhancement and
        # ridge support. The square root belongs only to enhancement.
        signal = (_contrast_image(image, region, settings)
                  if segmentation_mask is None and settings.threshold_method == "ridge hysteresis"
                  else None)
        coherent = segmentation_mask is None and settings.threshold_method == "coherence hysteresis"
        if coherent:
            from . import coherence
            signal = _contrast_image(image, region, settings)
        # The shared signal, when present, is derived from this crop, ROI
        # and polarity. Oriented tracks normalizes its own signal.
        if oriented:
            from .tracks12 import trace
            enhanced, binary, paths, skipped = trace(
                _contrast_image(image, region, settings), region, settings, cut_log=cut_log
            )
            crowded += skipped
            evidence = None
        else:
            enhanced = reuse_sato(
                _enhance, image, region,
                (settings.min_width, settings.max_width, settings.num_scales,
                 settings.polarity, settings.threshold_method == "ridge hysteresis"),
                settings, signal,
            )
            evidence = None
            if coherent:
                enhanced = coherence.response(signal, enhanced, region, settings)
                binary = _clean_mask(coherence.hysteresis(enhanced, region, settings, cut_log=cut_log), region, settings)
                contrast_input = signal
                noise = coherence.fluctuation(signal, region) if binary.any() else 0.
            elif segmentation_mask is None:
                if transverse or (settings.tracing_method == "fire2d" and settings.reconstruct_crossings
                                  and settings.threshold_method == "ridge hysteresis"):
                    evidence = {}
                binary = _segment(enhanced, region, settings, image, evidence, signal, cut_log)
                if transverse:
                    from .planar_transverse import refine as transverse_support
                    binary = transverse_support(binary, enhanced, region, settings, evidence)
                elif evidence is not None:
                    from .planar_neighbors import refine
                    refine(binary, enhanced, region, settings, evidence)
            else:
                binary = _clean_mask(segmentation_mask[box] & region, region, settings)
        del signal
        if labels is None:
            combined_enhanced, combined_binary = enhanced, binary
        else:
            np.maximum(combined_enhanced[box], enhanced, out=combined_enhanced[box])
            combined_binary[box] |= binary
        if not binary.any():
            if coherent:
                del contrast_input
            continue
        distance = _inside_distance(binary)
        if not oriented and settings.tracing_method != "fire2d":
            skeleton = morphology.skeletonize(binary) & region
            combined_skeleton[box] |= skeleton
        markers = np.zeros(image.shape, dtype=np.int32)
        first_fiber_index = len(fibers)
        # Prepare contrast once per region so the tracer and the later
        # shared-segment repair use the same evidence at every boundary.
        if oriented:
            pair_warnings, revised = set(), set()
            signal, resolved = None, 0
            components = None
        else:
            signal = _prepare_signal(image, binary, region, dark=settings.polarity == "dark")
            components = None
            if settings.tracing_method == "fire2d":
                from .fire2d import trace_network
                # Every FIRE arm and connector is supported by one 8-connected
                # component. Reuse the labeling for seeds, identity and recovery.
                components, count = ndi.label(binary, structure=np.ones((3, 3)))
                paths, _, seeds = trace_network(
                    binary, settings.crossing_max_angle, settings.tangent_points, 4,
                    distance, signal, origin, (components, count)
                )
            elif settings.tracing_method == "distance_guided":
                paths = _trace_distance_guided(skeleton, distance, settings)
            else:
                paths = _merge_paths_at_crossings(_trace_paths(skeleton), skeleton, settings)
            paths, resolved = resolve_shared_tails(
                paths, distance, binary, settings.minimum_length/settings.pixel_size, components=components)
            resolved_shared_tails += resolved
            paths, resolved = resolve_shared_segments(
                paths, distance, binary, settings.minimum_length / settings.pixel_size,
                signal=signal, components=components,
            )
            pair_warnings = set()
            revised = set()
            if settings.tracing_method == "fire2d" and settings.reconstruct_crossings and paths:
                from .acute import recover
                # Crossings require independent intensity evidence. Leave a
                # user-supplied segmentation out of the photometric check.
                ridges = None if evidence is None else image
                paths = recover(paths, components, signal, settings, ridge_signal=ridges)
                del ridges
                if evidence is not None:
                    from .planar_ridges import recover as restore
                    paths, changed = restore(paths, binary, enhanced, region, settings, evidence,
                                             image, warnings=pair_warnings)
                    if changed:
                        components = None
                        combined_binary[box] |= binary
                        distance = _inside_distance(binary)
                    if check_contacts and len(paths) >= 2:
                        from .planar_contact import refine_contacts
                        if components is None:
                            components, count = ndi.label(binary, structure=np.ones((3, 3)))
                        # Keep old arrays alive until all path indices are
                        # remapped. Replacements always have new array objects.
                        previous = paths
                        originals = {id(p) for p in previous}
                        warned = {id(previous[i]) for i in pair_warnings}
                        paths = refine_contacts(previous, components, image, region, settings)
                        revised = {i for i, p in enumerate(paths) if id(p) not in originals}
                        pair_warnings = {i for i, p in enumerate(paths) if id(p) in warned}
                        del previous, originals, warned
        links = {}
        if paths and (settings.refine_junctions or settings.bridge_gaps or settings.protect_valleys):
            from .planar_checks import review
            if components is None:
                components, count = ndi.label(binary, structure=np.ones((3, 3)))
            flags = {"warnings": pair_warnings, "contact": revised, "junction": set(), "valley": set()}
            paths, links = review(paths, binary, region, image, settings, components,
                                  evidence, flags, _path_length)
            pair_warnings, revised = flags["warnings"], flags["contact"]
        del evidence, signal
        resolved_shared_segments += resolved
        if oriented or settings.tracing_method == "fire2d":
            for path in paths:
                combined_skeleton[box][path[:, 0], path[:, 1]] = True
        for path_index, coords in enumerate(paths):
            length = _path_length(coords, settings.pixel_size)
            # A hypothetical connector must not promote a short observation.
            measured, inferred = links[path_index] if links and path_index in links else (length, 0.)
            if measured < settings.minimum_length:
                rejected_short[box][coords[:, 0], coords[:, 1]] = True
                continue
            if coherent:
                accepted, support_fraction = coherence.contrast_support(
                    coords, contrast_input, region, noise, settings
                )
                if not accepted:
                    continue
            # Marker pixels must remain inside the segmented parent region.
            inside = binary[coords[:, 0], coords[:, 1]] & region[coords[:, 0], coords[:, 1]]
            points = coords[inside]
            available = markers[points[:, 0], points[:, 1]] == 0
            if not np.any(available):
                continue
            number = len(fibers) + 1
            fiber = _measure_path(number, parent, coords, image, distance, settings, origin, length)
            if coherent:
                fiber.flank_support_fraction = support_fraction
            fiber.ridge_pair_warning = int(path_index in pair_warnings)
            fiber.contact_refined = int(path_index in revised)
            if settings.refine_junctions:
                fiber.junction_refined = int(path_index in flags["junction"])
            if settings.protect_valleys:
                fiber.valley_refined = int(path_index in flags["valley"])
            if settings.bridge_gaps:
                fiber.inferred_length = inferred
                fiber.observed_length = measured
            fibers.append(fiber)
            markers[points[available, 0], points[available, 1]] = number - first_fiber_index

        if coherent:
            del contrast_input
        reference = morphology.skeletonize(binary) & region if (oriented or settings.tracing_method == "fire2d") else skeleton
        seed_mask = markers > 0
        _, uncovered = coverage_diagnostic(reference, seed_mask)
        uncovered_skeleton[box] |= uncovered
        reference_count += int(reference.sum())

        # Restrict propagation to components containing an accepted fiber. This
        # prevents discarded isolated fragments from becoming fiber objects.
        if len(fibers) > first_fiber_index:
            if components is None:
                components, count = ndi.label(binary, structure=np.ones((3, 3)))
            if check_contacts:
                from .planar_contact import shared_fractions
                local_fibers = fibers[first_fiber_index:]
                fractions = shared_fractions([f.coordinates for f in local_fibers], binary.shape)
                for f, fraction in zip(local_fibers, fractions):
                    f.shared_centerline_fraction = float(fraction)
            seeded = components[seed_mask]
            owners = markers[seed_mask]
            # Count distinct accepted paths per connected mask. This is a
            # review aid, independent of exclusive pixel ownership.
            lookup = np.zeros(count + 1, np.int32)
            lookup[seeded] = owners
            if np.all(lookup[seeded] == owners):
                # No competition anywhere. Components without a marker stay 0.
                grown = lookup[components]
            else:
                # Some legacy skeleton paths can supply markers to more
                # than one component. Record the largest group they touch.
                base = len(fibers) - first_fiber_index + 1
                pairs = np.unique(seeded.astype(np.int64)*base + owners)
                group_sizes = np.bincount(pairs//base, minlength=count+1)
                sizes = np.zeros(base, dtype=int)
                np.maximum.at(sizes, pairs%base, group_sizes[pairs//base])
                for i, fiber in enumerate(fibers[first_fiber_index:], 1):
                    fiber.component_path_count = int(sizes[i])
                grown = partition_competition(
                    components, lookup, group_sizes, fibers[first_fiber_index:],
                    markers, image, settings.boundary_direction_weight,
                )
            if labels is None:
                output_labels = grown
            else:
                assigned = grown > 0
                output_labels[box][assigned] = grown[assigned] + first_fiber_index
            excess = np.subtract(image[grown > 0], baseline, dtype=np.float64)
            excess *= polarity_sign
            np.maximum(excess, 0., out=excess)
            assigned_contrast += float(excess.sum())
            del excess
            sums = np.bincount(grown.ravel(), weights=np.where(region, image, 0).ravel())
            # A truncated object can look like a short fiber. Flag contact
            # with the analysis domain, not the segmentation boundary.
            if region.all():
                border_ids = np.concatenate((grown[0],grown[-1],grown[:,0],grown[:,-1]))
            else:
                border_ids = grown[region & ~ndi.binary_erosion(region)]
            touches = np.zeros(len(fibers)-first_fiber_index+1, dtype=bool)
            touches[border_ids] = True
            _region_statistics(grown, image, origin, fibers, first_fiber_index,
                               touches, sums, settings.pixel_size, settings.protect_valleys)

    return FiberAnalysisResult(
        fibers=fibers,
        resolved_shared_tails=resolved_shared_tails,
        resolved_shared_segments=resolved_shared_segments,
        crowded_track_groups=crowded,
        enhanced=combined_enhanced,
        binary_mask=combined_binary,
        skeleton=combined_skeleton,
        label_image=output_labels,
        rejected_short=rejected_short & (output_labels == 0),
        uncovered_skeleton=uncovered_skeleton,
        reference_skeleton_pixels=reference_count,
        assigned_contrast_percent=(min(100., 100.*assigned_contrast/total_contrast)
                                   if total_contrast else float("nan")),
        coverage_percent=(100.*(reference_count-int(uncovered_skeleton.sum()))/reference_count
                          if reference_count else float("nan")),
    )

