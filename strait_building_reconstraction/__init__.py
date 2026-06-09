"""strait_building_reconstraction package

Package marker to allow importing sibling packages (e.g. `tools`) when
running from the workspace root using `python -m strait_building_reconstraction.strait_building`.
"""

__all__ = [
    "reconstraction_algorithm",
    "strait_building",
    "thick_strait_building",   # AmmarK: added thick-wall variant
]
