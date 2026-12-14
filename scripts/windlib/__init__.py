"""Jiujiang library street-wind study: pre-processing library (PREPARE_ONLY).

Pure standard library so it runs under any Python >= 3.8. numpy/matplotlib are
only used by scripts/build.py for preview figures.
"""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def path(*parts):
    """Absolute path inside the project from project-relative parts."""
    return os.path.join(ROOT, *parts)
