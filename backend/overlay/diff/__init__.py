"""Domain-agnostic diff: match two element graphs and classify changes.

This package knows nothing about floor plans. It takes two
:class:`~overlay.graph.model.ElementGraph` objects and a :class:`DiffConfig`
(tolerances, supplied by a domain adapter) and returns typed changes
(added / removed / modified). The optimal one-to-one matching uses the
Hungarian algorithm rather than greedy nearest-neighbour, which avoids the
cascading mis-assignments greedy matching produces under detection jitter.
"""

from overlay.diff.config import DiffConfig, TypeTolerance
from overlay.diff.matcher import Match, MatchResult, match_graphs
from overlay.diff.differ import DiffChange, DiffResult, diff_graphs

__all__ = [
    "DiffConfig",
    "TypeTolerance",
    "Match",
    "MatchResult",
    "match_graphs",
    "DiffChange",
    "DiffResult",
    "diff_graphs",
]
