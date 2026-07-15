"""Overlay: automated change detection between diagram revisions.

The pipeline is deliberately split into a domain-agnostic core and a
domain-specific adapter layer so the same matching/diffing engine can be
pointed at floor plans today and circuit or piping diagrams later:

    overlay.graph      typed element graph (domain-agnostic)
    overlay.diff       Hungarian matching + change classification (agnostic)
    overlay.detection  image -> element graph (pluggable detectors)
    overlay.adapters   domain config: element types, colors, adjacency rules
    overlay.data       dataset loaders (CubiCasa5k)
"""

__version__ = "0.1.0"
