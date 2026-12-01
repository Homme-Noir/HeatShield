"""Finds the UI feature apps, so adding one never means editing a shared file (ADR-013).

A feature app is any folder in ``ui/`` with a ``urls.py``, except ``core`` and ``heatshield_ui``.
``INSTALLED_APPS``, the URL routes, the nav bar and the architecture test all use
``FEATURE_APPS``; coverage measures the whole ``ui`` folder. Two branches that each add an app
therefore change no file in common.

Each app's ``urls.py`` declares where its pages live and, optionally, its nav link::

    app_name = "bookings"
    url_prefix = "bookings/"
    nav = NavLink("Bookings", "bookings:list", staff_only=True)  # from core.navigation; optional
"""

from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Final

UI_DIR: Final = Path(__file__).resolve().parent.parent
NOT_FEATURES: Final = frozenset({"core", "heatshield_ui"})


def find_feature_apps(ui_dir: Path = UI_DIR) -> tuple[str, ...]:
    """Every folder in ``ui_dir`` holding a ``urls.py``, minus :data:`NOT_FEATURES`, alphabetically."""
    return tuple(sorted(p.parent.name for p in ui_dir.glob("*/urls.py") if p.parent.name not in NOT_FEATURES))


FEATURE_APPS: Final = find_feature_apps()


def urls_module(app: str) -> ModuleType:
    """The app's ``urls`` module (Python caches it after the first import)."""
    return import_module(f"{app}.urls")
