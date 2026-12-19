"""The package as a user installs it."""

import ast
import re
import sys
from importlib.metadata import packages_distributions, requires
from pathlib import Path

SOURCE = Path(__file__).parents[1] / "src" / "gestalt"


def imported_modules() -> set[str]:
    """The top-level modules gestalt's source imports, other than the standard library's and its
    own."""
    found = set()
    for path in SOURCE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module.split(".")[0])
    return found - set(sys.stdlib_module_names) - {"gestalt"}


def normalized(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def test_every_module_gestalt_imports_comes_from_a_dependency_it_declares() -> None:
    declared = {normalized(re.split(r"[ ;<>=!~\[]", req)[0]) for req in requires("gestalt") or []}
    providers = packages_distributions()

    undeclared = {
        module
        for module in imported_modules()
        if not {normalized(dist) for dist in providers.get(module, [module])} & declared
    }

    assert undeclared == set()
