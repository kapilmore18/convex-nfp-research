"""Lazy, isolated loading of the delivered 1.1 backend for explicit comparisons.

The snapshot files are unchanged. Ordinary NFP requests never import or execute
this module's reference engine. The server runs comparisons under its compute lock.
"""
from pathlib import Path
import importlib.util
import sys
import threading

_ROOT = Path(__file__).resolve().parent / 'reference_previous'
_lock = threading.Lock()
_loaded = None


def previous_service():
    global _loaded
    if _loaded is not None:
        return _loaded.NFPService
    with _lock:
        if _loaded is None:
            originals = {name: sys.modules.get(name) for name in ('geometry', 'backends')}
            try:
                for name in ('geometry', 'backends', 'nfp'):
                    alias = '_nfp_previous_11_' + name
                    spec = importlib.util.spec_from_file_location(alias, _ROOT / (name + '.py'))
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[alias] = module
                    spec.loader.exec_module(module)
                    if name != 'nfp':
                        sys.modules[name] = module
                _loaded = module
            finally:
                for name, original in originals.items():
                    if original is None:
                        sys.modules.pop(name, None)
                    else:
                        sys.modules[name] = original
    return _loaded.NFPService
