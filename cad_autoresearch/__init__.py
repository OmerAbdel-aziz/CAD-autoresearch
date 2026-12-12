"""Deterministic parametric CAD foundation for CAD-autoresearch.

This package is intentionally independent of the existing airfoil
self-noise notebook.  Pure geometry modules use only the Python standard
library; FreeCAD is imported lazily by CAD construction and validation code.
"""

__version__ = "0.1.0"
PROJECT_NAME = "CAD-autoresearch"
GENERATOR_NAME = "cad_autoresearch"
# Legacy hash namespace: keeps B0's recorded geometry hash stable across the
# project rename from fan_autoresearch to CAD-autoresearch.
HASH_NAMESPACE = "fan_autoresearch"
