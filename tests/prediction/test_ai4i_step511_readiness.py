"""Reproducibility gate tests without test-set access, model fitting or writes."""
from scripts.check_ai4i_step511_readiness import preflight


def test_default_preflight_never_reads_local_data():
    result = preflight(full_audit=False)
    assert result["checks"]["original_local_data_read_only_audit"]["status"] == "PENDING_NOT_EXECUTED"
    assert result["checks"]["strict_baseline_fingerprint"]["status"] == "PENDING_RECONCILIATION"
    assert result["model_training_performed"] is False
    assert result["model_evaluation_performed"] is False
    assert result["step_5_1_2_training_authorized"] is False


def test_required_contract_and_report_evidence():
    result = preflight(full_audit=False)
    assert result["status"] == "PASS_PROTOCOL_ONLY_LOCAL_AUDIT_AND_FINGERPRINT_PENDING", {key: result["checks"].get(key) for key in result["failed_checks"]}
    assert len(result["feature_names"]) == 8
    for name in ("model_input_validation.json", "imbalance_strategy_report.json", "baseline_configuration_report.json"):
        assert result["checks"][f"historical_{name}"]["status"] == "PASS"


def test_deterministic_read_only_summary():
    first = preflight(full_audit=False)
    second = preflight(full_audit=False)
    assert first["status"] == second["status"]
    assert first["feature_names"] == second["feature_names"]
    assert first["expected_partition_counts"] == second["expected_partition_counts"]
