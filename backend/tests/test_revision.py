from pathlib import Path

from overlay.data.cubicasa import CubiCasaSample, load_ground_truth
from overlay.revision import default_config, generate_revision
from overlay.revision.generator import ADDED, MODIFIED, REMOVED, OpSpec, RevisionConfig
from tests.synthetic import make_sample


def _base(tmp_path: Path):
    _, gt = load_ground_truth(CubiCasaSample(make_sample(tmp_path / "s")))
    return gt


def test_generate_is_deterministic(tmp_path: Path):
    base = _base(tmp_path)
    a = generate_revision(base, default_config(seed=7))
    b = generate_revision(base, default_config(seed=7))
    assert a.to_dict() == b.to_dict()


def test_changes_are_consistent_with_graphs(tmp_path: Path):
    base = _base(tmp_path)
    res = generate_revision(base, default_config(seed=3))

    # before is the pristine base (same node count).
    assert len(res.before) == len(base)

    n_removed = sum(c.kind == REMOVED for c in res.changes)
    n_added = sum(c.kind == ADDED for c in res.changes)
    # After count = before - removed + added.
    assert len(res.after) == len(res.before) - n_removed + n_added

    # Every change is well-formed.
    after_ids = {n.id for n in res.after.nodes}
    for c in res.changes:
        assert c.kind in (ADDED, REMOVED, MODIFIED)
        if c.kind == REMOVED:
            assert c.before is not None and c.after is None
        elif c.kind == ADDED:
            assert c.after is not None and c.before is None
            assert c.after["id"] in after_ids       # references a real after node
        else:
            assert c.before is not None and c.after is not None
            assert c.after["id"] in after_ids
            assert set(c.attributes) <= {"position", "size", "type"}


def test_move_exceeds_jitter(tmp_path: Path):
    base = _base(tmp_path)
    cfg = RevisionConfig(
        ops=[OpSpec("move", types=("door",), count=(1, 1), move_px=(20, 40))],
        jitter_std=1.5,
        seed=1,
    )
    res = generate_revision(base, cfg)
    moves = [c for c in res.changes if c.kind == MODIFIED and "position" in c.attributes]
    assert len(moves) == 1
    # The recorded displacement should be a real move, well above jitter.
    assert moves[0].detail["displacement_px"] >= 20
