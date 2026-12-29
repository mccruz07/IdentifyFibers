"""Measure traced allocations during a fixed binary volume, excluding the inputs.

Run in a separate process with PYTHONPATH pointing at the desired active_plugins.
This large benchmark is optional and is not collected by pytest.
"""
import json
import resource
import tracemalloc
import numpy as np
from identifyfibers_engine import __version__
from identifyfibers_engine.volume import analyze_volume

shape = (100, 1024, 1024)
binary = np.zeros(shape, bool)
binary[49:52, 510:513, 128:896] = True
image = binary.astype(np.float32)
tracemalloc.start()
result = analyze_volume(image, (0.8, 0.25, 0.25), binary=binary)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
assert len(result.fibers) == 1
assert np.array_equal(result.labels > 0, binary)
print(json.dumps(dict(
    version=__version__, shape=shape, count=len(result.fibers),
    path_um=result.fibers[0]["PathLength_um"],
    response_bytes=0 if result.enhanced is None else result.enhanced.nbytes,
    peak_traced_MiB=round(peak / 2**20, 3),
    peak_process_ru_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
)))
