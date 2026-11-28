"""Kiểm tra ranh giới modular monolith: chỉ dùng API công khai, phụ thuộc đúng chiều, shared không phụ thuộc module."""
import ast
from pathlib import Path

from app.modules import DEPENDENCIES, ORDER

APP = Path(__file__).resolve().parents[1] / "app"
MODULES = APP / "modules"


def _imports(path: Path) -> list[tuple[str, list[str], int]]:
    """(module được import, các tên, dòng) cho mọi import tuyệt đối bắt đầu bằng app."""
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 and node.module.startswith("app"):
            out.append((node.module, [a.name for a in node.names], node.lineno))
        elif isinstance(node, ast.Import):
            out += [(a.name, [], node.lineno) for a in node.names if a.name.startswith("app")]
    return out


def _targets(mod: str, names: list[str]) -> list[tuple[str, bool]]:
    """Trả (module đích, có phải import file bên trong không)."""
    parts = mod.split(".")
    if parts[:2] != ["app", "modules"]:
        return []
    if len(parts) == 2:  # from app.modules import wallet, risk
        return [(n, False) for n in names if n in DEPENDENCIES]
    return [(parts[2], len(parts) > 3)]


def test_every_module_declared():
    found = {p.name for p in MODULES.iterdir() if p.is_dir() and (p / "__init__.py").exists()}
    assert found == set(DEPENDENCIES) == set(ORDER)


def test_modules_use_only_public_api_and_allowed_dependencies():
    bad = []
    for name in DEPENDENCIES:
        for f in (MODULES / name).rglob("*.py"):
            for mod, names, line in _imports(f):
                if mod == "app.main" or mod.startswith("app.main."):
                    bad.append(f"{f.relative_to(APP)}:{line} import app.main")
                for target, internal in _targets(mod, names):
                    if target == name:
                        continue
                    if internal:
                        bad.append(f"{f.relative_to(APP)}:{line} dùng file bên trong module '{target}' ({mod})")
                    if target not in DEPENDENCIES[name]:
                        bad.append(f"{f.relative_to(APP)}:{line} '{name}' không được phụ thuộc '{target}'")
    assert not bad, "\n".join(bad)


def test_shared_kernel_does_not_depend_on_modules():
    bad = [f"{f.relative_to(APP)}:{line}" for f in (APP / "shared").rglob("*.py")
           for mod, _, line in _imports(f) if mod.startswith("app.modules") or mod.startswith("app.main")]
    assert not bad, bad


def test_dependency_graph_is_acyclic_and_matches_load_order():
    pos = {m: i for i, m in enumerate(ORDER)}
    for m, deps in DEPENDENCIES.items():
        assert all(pos[d] < pos[m] for d in deps), f"{m} phụ thuộc module nạp sau nó"


def test_no_legacy_layout_left():
    for old in ("api", "services", "models", "db"):
        assert not (APP / old).exists(), f"còn thư mục cũ app/{old}"
