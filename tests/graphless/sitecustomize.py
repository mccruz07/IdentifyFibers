"""Test-only startup hook for Python distributions missing skimage.graph."""
import sys


class _MissingGraph:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "skimage.graph" or fullname.startswith("skimage.graph."):
            raise ModuleNotFoundError("skimage.graph blocked by compatibility test", name=fullname)


sys.meta_path.insert(0, _MissingGraph())
