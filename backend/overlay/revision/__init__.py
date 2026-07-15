"""Synthetic revision generation: turn one graph into a before/after pair.

CubiCasa5k has no paired "before/after" revisions, so we synthesize them: take
a base graph (a real annotation or a detection), apply randomized edits, and
emit both the modified graph *and* the ground-truth list of changes. That
ground truth is what lets Phase 3 measure diff precision/recall instead of
eyeballing it.
"""

from overlay.revision.generator import (
    Change,
    OpSpec,
    RevisionConfig,
    RevisionResult,
    generate_revision,
    default_config,
)

__all__ = [
    "Change",
    "OpSpec",
    "RevisionConfig",
    "RevisionResult",
    "generate_revision",
    "default_config",
]
