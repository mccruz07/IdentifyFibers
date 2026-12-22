"""Conservative component separation for external binary Z stacks."""

from itertools import product

import numpy as np
from scipy import ndimage as ndi

from .volume_geometry import assign

# Unique oriented edge and corner steps, excluding the three face steps.
_DIAGONALS = tuple(d for d in product((-1, 0, 1), repeat=3)
                   if d > (0, 0, 0) and sum(map(abs, d)) > 1)


def _interior(piece, spacing, cfg):
    """Return foreground voxels at least one shaft width from both ends."""
    if min(piece.shape) < 3:
        return None
    # A digital chain or a one-plane strip has no interior in all 3 axes.
    core = ndi.binary_erosion(piece)
    if not core.any():
        return None
    coords = np.argwhere(piece)
    xyz = coords * spacing
    xyz -= xyz.mean(axis=0)
    eig, basis = np.linalg.eigh(xyz.T @ xyz)
    # Use the same elongation criterion as the axis fallback in traces().
    if eig[-1] < 4 * eig[-2]:
        return None
    t = xyz @ basis[:, -1]
    length = np.ptp(t)
    # Diameter of the equal-volume cylinder spanning the principal axis.
    # Bending shortens the projected span and makes the end guard stricter.
    diameter = np.sqrt(4 * len(t) * spacing.prod() / (np.pi * length))
    width = max(diameter, cfg.width_min)
    if length < cfg.min_length or np.ptp(t[core[piece]]) < width:
        return None
    return (t > t.min() + width) & (t < t.max() - width)


def _separate(mask, spacing, cfg):
    """Accept a face partition only if every contact has interior support."""
    faces, count = ndi.label(mask)
    if count < 2:
        return None
    inside = np.zeros_like(mask)
    for i, box in enumerate(ndi.find_objects(faces), 1):
        piece = faces[box] == i
        support = _interior(piece, spacing, cfg)
        if support is None or not support.any():
            return None
        inside[box][piece] = support

    # Adjacent foreground voxels of different face components only meet
    # along voxel edges or corners. Require each touching pair to meet
    # within the interior of both shafts. Keep the original 26-connected
    # component if any pair could be a sampled end-to-end continuation.
    touched, supported = set(), set()
    points = np.argwhere(mask)
    shape = np.array(mask.shape)
    owner = faces[mask]
    trunk = inside[mask]
    for d in _DIAGONALS:
        q = points + d
        ok = np.all((q >= 0) & (q < shape), axis=1)
        ip = np.flatnonzero(ok)
        target = tuple(q[ok].T)
        dst = faces[target]
        valid = (dst > 0) & (dst != owner[ip])
        if not valid.any():
            continue
        i, j = owner[ip[valid]], dst[valid]
        pairs = np.minimum(i, j).astype(np.int64) * (count + 1) + np.maximum(i, j)
        reliable = trunk[ip[valid]] & inside[target][valid]
        touched.update(np.unique(pairs))
        supported.update(np.unique(pairs[reliable]))
    if touched and touched == supported:
        return faces, count
    return None


def resolve_diagonals(components, n, spacing, cfg):
    """Refine 26-connected IDs in place without removing foreground voxels."""
    boxes = ndi.find_objects(components, max_label=n)
    for number, box in enumerate(boxes, 1):
        part = components[box]
        if min(part.shape) < 3:
            continue
        result = _separate(part == number, spacing, cfg)
        if result is None:
            continue
        faces, count = result
        extra = faces > 1
        part[extra] = n + faces[extra] - 1
        n += count - 1
    if n != len(boxes):
        boxes = ndi.find_objects(components, max_label=n)
    for number, box in enumerate(boxes, 1):
        part = components[box]
        if min(part.shape) < 3:
            continue
        owners = _surface_pair(part == number, spacing, cfg)
        if owners is not None:
            n += 1
            part[owners == 2] = n
    if n == len(boxes):
        return boxes
    return ndi.find_objects(components, max_label=n)


def _surface_pair(mask, spacing, cfg):
    """Recover two separate shaft cores connected only at their surfaces.

    This check is only for one face-connected external object. A one-layer
    erosion is diagnostic. All foreground voxels are assigned to one of the
    cores by the original calibrated geodesic, using no image intensities.
    """
    core = ndi.binary_erosion(mask)
    branches, count = ndi.label(core)
    if count < 2:
        return None
    # A single occupied voxel cannot establish a longitudinal direction.
    sizes = np.bincount(branches[core])
    selected = np.flatnonzero(sizes > 1)
    if len(selected) != 2 or ndi.label(mask)[1] != 1:
        return None
    seeds = [np.argwhere(branches == i) for i in selected]
    for coords in seeds:
        if np.linalg.norm(np.ptp(coords, axis=0) * spacing) < cfg.width_min:
            return None
    grown = assign(mask, seeds, mask, spacing)
    if not np.array_equal(grown > 0, mask):
        return None
    shells = []
    all_neighbors = np.ones((3, 3, 3), bool)
    cross = ndi.generate_binary_structure(3, 1)
    cross[1, 1, 1] = False
    for owner, label in enumerate(selected, 1):
        piece = grown == owner
        if ndi.label(piece)[1] != 1:
            return None
        support = _interior(piece, spacing, cfg)
        if support is None:
            return None
        other = mask & ~piece
        contact = piece & ndi.binary_dilation(other)
        # Reject terminal junctions, separate contacts around a loop, or
        # a neck beyond a one-cell surface layer of either core.
        if not support[contact[piece]].all() or ndi.label(contact, all_neighbors)[1] != 1:
            return None
        center = branches == label
        thin = piece & ~ndi.binary_dilation(center, structure=all_neighbors)
        if (contact & thin).any():
            return None
        # Long protrusions outside the core envelope suggest a branch.
        for box in ndi.find_objects(ndi.label(thin, structure=all_neighbors)[0]):
            extent = np.array([s.stop - s.start - 1 for s in box]) * spacing
            if np.linalg.norm(extent) >= cfg.width_min:
                return None
        # A thin connector may abut both eroded cores. Require facing
        # surface voxels with more than a single inward face neighbor
        # each. Neighbors on the interface itself give no such support.
        neighbors = ndi.correlate(
            piece & ~contact, cross, output=np.uint8, mode="constant"
        )
        shells.append(contact & ~core & ndi.binary_dilation(center) & (neighbors > 1))
    if not np.any(shells[0] & ndi.binary_dilation(shells[1])):
        return None
    return grown
