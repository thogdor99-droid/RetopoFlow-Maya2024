"""RetopoFlow for Maya 2024."""

import importlib
import os
import sys
from pathlib import Path


APP_NAME = "RetopoFlow"
DEFAULT_BACKEND = Path.home() / "Downloads" / "zirail 0.97" / "2022-2024"
_window = None
_backend = None


def _close_panel():
    if _window is not None:
        _window.release_scene()


def _load_backend(cmds, root):
    scripts = root / "scripts"
    plugins = root / "plug-ins"
    binaries = [plugins / (name + "_2024.mll")
                for name in ("ziRail", "ziWireframeViewport")]
    if not (scripts / "zi_rail.py").is_file() or not all(p.is_file() for p in binaries):
        raise RuntimeError("Choose the RetopoFlow engine folder containing scripts and plug-ins.")
    for name in ("zi_rail", "zi_wireframe", "zi_Widget", "zi_UI"):
        module = sys.modules.get(name)
        if module and not Path(module.__file__).resolve().is_relative_to(scripts):
            raise RuntimeError("Restart Maya before switching to a different RetopoFlow engine folder.")
    for binary in binaries:
        # Registered plug-ins may already be in use by an open scene.
        try:
            loaded = cmds.pluginInfo(binary.stem, query=True, loaded=True)
        except RuntimeError:
            loaded = False
        if not loaded:
            cmds.loadPlugin(str(binary), quiet=True)
    scripts_path = str(scripts)
    if scripts_path not in sys.path:
        sys.path.insert(0, scripts_path)
    backend = importlib.import_module("zi_rail")
    if backend.__version__ != 0.97:
        raise RuntimeError("RetopoFlow requires a compatible engine (0.97).")
    return backend


def show(backend_root=None, *, zirail_root=None):
    """Open or restore the dockable RetopoFlow panel."""
    from maya import cmds
    from shiboken2 import isValid

    global _window, _backend
    if cmds.about(batch=True) or cmds.about(version=True) != "2024" or os.name != "nt":
        raise RuntimeError("RetopoFlow requires an interactive Maya 2024 session on Windows.")

    root = Path(backend_root or zirail_root or os.environ.get("RETOPOFLOW_ENGINE_ROOT")
                or os.environ.get("RETOPOFLOW_ZIRAIL_ROOT") or DEFAULT_BACKEND)
    control = "RetopoFlowWorkspaceControl"
    _backend = _load_backend(cmds, root.expanduser().resolve())
    if _window is not None and isValid(_window):
        if cmds.workspaceControl(control, exists=True):
            cmds.workspaceControl(control, edit=True, restore=True)
            _window.restore_scene_source()
            return _window

    legacy = getattr(_backend, "ziRailObj", None)
    if legacy is not None and isValid(legacy) and legacy is not _window:
        if legacy.isVisible():
            raise RuntimeError("Close the original engine panel before opening RetopoFlow.")
        legacy.hk.unset()

    if cmds.workspaceControl(control, exists=True):
        cmds.deleteUI(control, control=True)

    from retopoflow_panel import build_panel

    _window = build_panel(_backend)
    _backend.ziRailObj = _window
    _window.show(dockable=True, floating=True, retain=True, width=390, height=740,
                 closeCallback="import retopoflow; retopoflow._close_panel()")
    return _window
