"""Reuse only Sato responses during interactive CellProfiler Test Mode runs."""

from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from threading import RLock
import weakref

import numpy as np


# Share the storage budget across all IdentifyFibers instances. Each entry is
# private to one instance. Never put arrays in a serializable module or pipeline.
_MAX_BYTES = 64 * 1024 * 1024
_MAX_ENTRIES = 64
_entries = OrderedDict()
_lock = RLock()
_active = ContextVar("identifyfibers_sato_owner", default=None)


def _discard(owner):
    """Release a module's arrays on normal execution or weakref finalization."""
    with _lock:
        for key, (ref, _) in list(_entries.items()):
            if ref is owner or ref() is owner:
                del _entries[key]


@contextmanager
def test_mode_cache(module, workspace):
    """Scope reuse to this call, including nested runs and exceptional exits."""
    owner = None
    if getattr(getattr(workspace, "pipeline", None), "test_mode", False) is True:
        owner = weakref.ref(module, _discard)
    elif _entries:
        _discard(module)
    token = _active.set(owner)
    try:
        yield
    finally:
        _active.reset(token)


def _fingerprint(array):
    """Read actual samples, even for in-place edits and noncontiguous crops."""
    digest = hashlib.sha256()
    if array.flags.c_contiguous:
        digest.update(array)
    else:
        # Avoid making an entire second image just to hash a strided ROI.
        for chunk in np.nditer(array, order="C", buffersize=65536,
                               flags=["external_loop", "buffered", "zerosize_ok"],
                               op_flags=["readonly", "contig"]):
            digest.update(chunk)
    return array.shape, array.dtype.str, array.strides, digest.digest()


def reuse_sato(compute, image, valid, parameters, *args):
    """Cache a private float32 response. Always give callers writable arrays."""
    owner = _active.get()
    module = owner() if owner is not None else None
    if module is None or image.size * 4 > _MAX_BYTES:
        return compute(image, valid, *args)

    key = (id(module), parameters, _fingerprint(image), _fingerprint(valid))
    with _lock:
        entry = _entries.get(key)
        if entry is not None and entry[0]() is module:
            _entries.move_to_end(key)
            return entry[1].copy(order="K")

    # Keep filtering outside the lock. Store a snapshot before coherence,
    # segmentation or CellProfiler can change the public output.
    response = compute(image, valid, *args)
    if response.nbytes <= _MAX_BYTES:
        with _lock:
            _entries.pop(key, None)
            size = response.nbytes + sum(a.nbytes for _, a in _entries.values())
            while len(_entries) >= _MAX_ENTRIES or size > _MAX_BYTES:
                size -= _entries.popitem(last=False)[1][1].nbytes
            saved = response.copy(order="K")
            saved.setflags(write=False)
            _entries[key] = (owner, saved)
    return response
