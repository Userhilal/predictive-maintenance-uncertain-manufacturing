import numpy as np
import pytest

from scripts.scania_train_only_comparison import approved_manifest, losses, weights_and_labels
from src.prediction.scania.survival import kaplan_meier


def test_software_fixture_unknown_censoring_is_not_a_negative():
    curve = kaplan_meier([2, 9, 48, 100], [0, 1, 0, 0])
    labels, weights, info = weights_and_labels(np.array([2, 9, 48, 100]), np.array([0, 1, 0, 0]), curve,
                                              {"g_floor": .1, "effective_fraction_floor": .25})
    assert labels.tolist() == [-1, 1, -1, 0]
    assert weights[[0, 2]].tolist() == [0, 0]
    assert info["unknown"] == 2
    assert losses(np.array([0, 1]), np.array([.1, .9]))[:, 1] == pytest.approx([.01, .01])


def test_support_and_approval_fail_closed(tmp_path):
    curve = kaplan_meier([1, 48, 100], [1, 1, 0])
    with pytest.raises(ValueError, match="positivity"):
        weights_and_labels(np.array([2, 70]), np.array([1, 0]), curve,
                           {"g_floor": .8, "effective_fraction_floor": .2})
    path = tmp_path / "untrusted.json"
    path.write_text("{}")
    with pytest.raises(PermissionError, match="trusted fingerprint"):
        approved_manifest(path, "0" * 64)
    with pytest.raises(PermissionError, match="Independent scientific approval"):
        approved_manifest(None, None)
