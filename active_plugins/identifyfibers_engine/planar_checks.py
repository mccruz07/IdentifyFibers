"""Compose optional post-trace checks without losing provenance of existing IDs."""

def _remap(old, new, labels, flags):
    """Give repaired paths all pre-existing review flags of their component."""
    if old is new:
        return set()
    old_ids = {id(p): i for i, p in enumerate(old)}
    changed = {i for i, p in enumerate(new) if id(p) not in old_ids}
    for name, indices in flags.items():
        flagged = {labels[tuple(old[i][0])] for i in indices}
        flags[name] = {i for i, p in enumerate(new)
                       if old_ids.get(id(p)) in indices or
                       (i in changed and labels[tuple(p[0])] in flagged)}
    return changed


def review(paths, binary, region, image, settings, components, evidence, flags, path_length):
    """Revise within components before testing links across components.

    Contact warnings refer to the current paths, not their previous positions.
    Keep the original arrays alive until every replacement has been identified.
    """
    if settings.protect_valleys:
        from .valleys10 import refine
        new = refine(paths, binary, region, image, settings, components=components,
                     evidence=evidence)
        flags["valley"] = _remap(paths, new, components, flags)
        paths = new
    if settings.refine_junctions and len(paths) >= 2:
        from .identity10 import refine
        new = refine(paths, binary, region, image, settings, components=components)
        flags["junction"] = _remap(paths, new, components, flags)
        paths = new
    links = {}
    if settings.bridge_gaps and len(paths) >= 2:
        from .gaps10 import join
        proposals = join(paths, binary, region, image, settings, components=components)
        # Add observed arcs directly. Subtracting a computed connector from
        # the full path can reject an observation exactly at the length limit.
        for i, (_, parents, length) in enumerate(proposals):
            if length > 0:
                observed = sum(path_length(paths[j], settings.pixel_size) for j in parents)
                links[i] = (observed, length * settings.pixel_size)
        paths = [p for p, _, _ in proposals]
        for name, indices in flags.items():
            flags[name] = {i for i, (_, parents, _) in enumerate(proposals)
                           if indices.intersection(parents)}
    return paths, links
