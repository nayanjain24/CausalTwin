"""Baseline environment and package initialization tests for CausalTwin."""

import importlib
import sys


def test_python_version() -> None:
    """Verify runtime is Python 3.12."""
    assert sys.version_info.major == 3
    assert sys.version_info.minor == 12


def test_core_dependencies_importable() -> None:
    """Verify all required third-party packages can be imported."""
    packages = [
        "numpy",
        "pandas",
        "scipy",
        "networkx",
        "matplotlib",
        "pytest",
        "fastapi",
        "uvicorn",
        "pydantic",
    ]
    for pkg in packages:
        module = importlib.import_module(pkg)
        assert module is not None


def test_backend_packages_importable() -> None:
    """Verify CausalTwin backend subpackages are properly initialized."""
    subpackages = [
        "backend",
        "backend.causal",
        "backend.data",
        "backend.experiments",
        "backend.api",
    ]
    for subpkg in subpackages:
        module = importlib.import_module(subpkg)
        assert module is not None
