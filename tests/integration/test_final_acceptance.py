"""The verdict of the complete acceptance: it must never say COMPLETE for a gap. The records here are written by hand."""
import copy

import pytest

from scripts import final_acceptance as final


def test_nothing_runs_while_a_package_is_absent(monkeypatch, tmp_path, capsys):
    rows = [{"name": name, "status": "MISSING" if name == "scania_c1" else "VERIFIED", "detail": "x"} for name in final.NEEDED]
    monkeypatch.setattr(final.artifacts, "inventory", lambda **_: rows)
    monkeypatch.setattr(final, "FOLDER", tmp_path / "final")
    monkeypatch.setattr(final, "start", lambda *_: pytest.fail("A step started without the packages."))
    monkeypatch.setattr("sys.argv", ["final_acceptance"])
    with pytest.raises(SystemExit) as stopped:
        final.main()
    assert stopped.value.code == 2 and not (tmp_path / "final").exists()
    assert "EN ATTENTE" in capsys.readouterr().out


def test_existing_evidence_is_preserved(monkeypatch, tmp_path):
    rows = [{"name": name, "status": "VERIFIED", "detail": "x"} for name in final.NEEDED]
    monkeypatch.setattr(final.artifacts, "inventory", lambda **_: rows)
    monkeypatch.setattr(final, "start", lambda *_: pytest.fail("A step started with a reused evidence directory."))
    monkeypatch.setattr("sys.argv", ["final_acceptance", "--output", str(tmp_path)])
    evidence = tmp_path / "scenarios.json"
    evidence.write_text("previous evidence", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        final.main()
    assert stopped.value.code == 2
    assert evidence.read_text(encoding="utf-8") == "previous evidence"


@pytest.mark.parametrize("output, code, passed", [
    ("....\n12 passed in 3.1s", 0, True),
    ("SKIPPED [1] tests/a.py:3: needs Node.js to run the number parser of the page\n11 passed, 1 skipped in 3.1s", 0, True),
    ("SKIPPED [2] tests/a.py:3: ai4i_modes is not installed locally\n10 passed, 2 skipped in 3.1s", 0, False),
    ("FAILED tests/a.py::b\n1 failed, 11 passed in 3.1s", 1, False), ("", 0, False), ("no tests ran in 0.1s", 5, False)])
def test_a_suite_with_a_missing_model_is_not_a_pass(output, code, passed):
    assert final.suite(output, code)[0] is passed


def test_a_result_that_differs_from_the_first_computer_is_reported():
    reference = {"models": {"a": "1"}, "agreement_with_labels": {"exact": 3}, "scenarios": [{"id": "M1", "status": "PASSED"}, {"id": "M5", "status": "NOT_OBSERVED"}]}
    assert final.compare(reference, reference)[0]
    lost, other, weaker = (copy.deepcopy(reference) for _ in range(3))
    lost["scenarios"][0]["status"], other["models"]["a"], weaker["agreement_with_labels"]["exact"] = "NOT_OBSERVED", "2", 2
    assert final.compare(lost, reference) == (False, {"counts": {"PASSED": 0, "FAILED": 0, "NOT_OBSERVED": 2}, "changed": {"M1": ["PASSED", "NOT_OBSERVED"]},
                                                      "same_measured_agreement": True})
    assert not final.compare(other, reference)[0] and not final.compare(weaker, reference)[0]


def test_a_blocked_windows_check_is_a_gap_unless_the_scenarios_cover_it():
    def report(observed, failed=0):
        return {"counts": {"FAILED": failed}, "checks": [{"check": "x", "status": "BLOCKED", "observed": observed}]}
    assert final.windows(report("Paquet présent : à vérifier avec python -m scripts.final_acceptance"))[0]
    assert final.windows(report("Import MLflow non lancé")) == (False, {"counts": {"FAILED": 0}, "gaps": ["x"]})
    assert not final.windows(report("Paquet présent : x", failed=1))[0]
    assert final.verdict([{"status": "PASSED"}]) == "COMPLETE" and final.verdict([]) == final.verdict([{"status": "PASSED"}, {"status": "FAILED"}]) == "INCOMPLETE"
