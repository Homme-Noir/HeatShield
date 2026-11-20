"""Slice rules, checked by test, so teammates can build slices in parallel without tangling them.

1. A slice may import itself, `shared`, and other slices only through their package
   (`from heatshield_api.features.centres import Centre`), never their inner modules.
2. `shared` never imports a slice or the app.
3. Only `routes.py`, `app.py` and `shared/` import Flask, so services stay testable without HTTP.
"""

import ast
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1] / "heatshield_api"
FEATURES = "heatshield_api.features"
SLICES = sorted(p.name for p in (PKG / "features").iterdir() if p.is_dir() and not p.name.startswith("_"))


def imports_of(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def allowed(slice_name: str, module: str) -> bool:
    if not module.startswith(FEATURES + "."):
        return not module.startswith("heatshield_api.app")
    parts = module.split(".")
    return parts[2] == slice_name or len(parts) == 3


def test_expected_slices_exist():
    assert {"centres", "support_requests", "bookings", "suggestions", "audit"} <= set(SLICES)


@pytest.mark.parametrize("slice_name", SLICES)
def test_slices_only_use_other_slices_public_package(slice_name):
    bad = [
        f"{p.name} imports {m}"
        for p in (PKG / "features" / slice_name).glob("*.py")
        for m in imports_of(p)
        if not allowed(slice_name, m)
    ]
    assert not bad


def test_shared_never_imports_features_or_app():
    bad = [
        f"{p.name} imports {m}"
        for p in (PKG / "shared").glob("*.py")
        for m in imports_of(p)
        if m.startswith((FEATURES, "heatshield_api.app"))
    ]
    assert not bad


def test_flask_only_in_routes_app_and_shared():
    bad = []
    for p in PKG.rglob("*.py"):
        rel = p.relative_to(PKG).as_posix()
        if p.name == "routes.py" or rel == "app.py" or rel.startswith("shared/"):
            continue
        bad += [f"{rel} imports {m}" for m in imports_of(p) if m == "flask" or m.startswith("flask.")]
    assert not bad


def test_rule_checker_itself():
    assert allowed("bookings", "heatshield_api.features.centres")
    assert not allowed("bookings", "heatshield_api.features.centres.models")
    assert allowed("bookings", "heatshield_api.features.bookings.models")
    assert allowed("bookings", "heatshield_api.shared.db")
    assert not allowed("bookings", "heatshield_api.app")
