"""Vendored TouchTerrain triangulation engine.

Source: TouchTerrain_for_CAGEO (https://github.com/ChHarding/TouchTerrain_for_CAGEO)
License: GPL v3 — see LICENSE file in this directory.
"""
from .grid_tesselate import grid, get_normal

__all__ = ["grid", "get_normal"]
