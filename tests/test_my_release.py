import json
import math
from types import SimpleNamespace

import pytest

from lab.bundle import compute_digest
from lab.drift import psi
from lab.gate import QUALITY_CHECKS, REQUIRED_METRICS, decide
from lab.registry import LocalRegistry
from lab.release import AUDIT_FIELDS, decide_and_record


def test_digest_ignores_key_order_but_preserves_tool_details():
    data = {"prompt": "Đơn hàng", "model": "mini", "tools": [{"name": "lookup", "parameters": {"id": 1, "x": 2}}]}
    other = {"name": "new", "model": "mini", "prompt": "Đơn hàng",
             "tools": [{"parameters": {"x": 2, "id": 1}, "name": "lookup"}]}
    assert compute_digest(data) == compute_digest(other)
    other["tools"][0]["parameters"]["id"] = 2
    assert compute_digest(data) != compute_digest(other)
    assert compute_digest(data) != compute_digest({**data, "params": {}})


@pytest.mark.parametrize("key", REQUIRED_METRICS)
@pytest.mark.parametrize("side", ["baseline", "candidate"])
def test_gate_missing_evidence_precedes_bad_quality(policy, metrics, key, side):
    reports = {"baseline": metrics(), "candidate": metrics(json_valid_rate=0.1)}
    for value in (None, float("nan")):
        reports[side][key] = value
        result = decide(**reports, policy=policy)
        assert result["decision"] == "INCONCLUSIVE"
        assert any(side in r and key in r for r in result["reasons"])
    del reports[side][key]
    assert decide(**reports, policy=policy)["decision"] == "INCONCLUSIVE"


def test_gate_collects_all_evidence_gaps(policy, metrics):
    baseline = metrics(p95_latency_ms=0, cost_per_item_usd=-1, n=14)
    verdict = decide(baseline, metrics(judge_coverage=0.89, score=0), policy)
    assert verdict["decision"] == "INCONCLUSIVE"
    assert len(verdict["reasons"]) == 4
    assert not verdict["checks"]


def test_gate_boundaries_and_high_absolute_score(policy, metrics):
    base = metrics(score=0.98)
    cand = metrics(score=0.96, n=15, judge_coverage=0.9, p95_latency_ms=1300,
                   cost_per_item_usd=0.0002, json_valid_rate=0.95, tool_error_rate=0.05)
    assert decide(base, cand, policy)["decision"] == "PASS"
    cand["score"] = 0.95
    result = decide(base, cand, policy)
    assert result["decision"] == "FAIL"
    assert [c["name"] for c in result["checks"] if not c["ok"]] == ["score_drop"]


def test_gate_reports_all_five_failures(policy, metrics):
    bad = metrics(json_valid_rate=0.9, tool_error_rate=0.2, score=0.7, p95_latency_ms=1500,
                  cost_per_item_usd=0.00025)
    result = decide(metrics(), bad, policy)
    assert result["decision"] == "FAIL"
    assert [c["name"] for c in result["checks"] if not c["ok"]] == list(QUALITY_CHECKS)
    assert len(result["reasons"]) == 5


@pytest.fixture
def release_inputs(tmp_path, policy):
    def bundle(name):
        return SimpleNamespace(digest=compute_digest({"prompt": name}), path=tmp_path / name, model="mini", data={})

    reg = LocalRegistry(tmp_path / "registry.json")
    base = reg.register(bundle("v1"))
    reg.set_label(1)
    return dict(candidate=bundle("v2"), baseline_entry=base, registry=reg, audit_path=tmp_path / "audit.jsonl",
                policy=policy, dataset_version="ds-test", evidence={"gate": "test.json"}, actor="tester")


@pytest.mark.parametrize("decision", ["FAIL", "INCONCLUSIVE"])
def test_release_reuses_version_and_preserves_history(release_inputs, decision):
    args = release_inputs
    result = {"decision": decision}
    first = decide_and_record(**args, release_id="r1", gate_result=result)
    assert first["action"] == ("paused" if decision == "INCONCLUSIVE" else "blocked")
    assert first["production_version_after"] == 1
    override = {"name": "emergency-promotion-v1", "reason": "Khôi phục dịch vụ", "ticket": "INC-123"}
    second = decide_and_record(**args, release_id="r2", gate_result=result, override=override)
    assert second["action"] == "override-promoted"
    assert second["override"] == override
    assert second["production_version_after"] == first["candidate_version"] == second["candidate_version"] == 2
    assert len(args["registry"].state["label_history"]) == 2
    rows = [json.loads(line) for line in args["audit_path"].read_text(encoding="utf8").splitlines()]
    assert rows == [first, second]
    assert all(set(r) == set(AUDIT_FIELDS) for r in rows)


@pytest.mark.parametrize("invalid", [{"reason": "  "}, {"ticket": 7}, {"name": "other"}, {"ticket": None}])
def test_release_invalid_override_never_changes_label(release_inputs, invalid):
    override = {"name": "emergency-promotion-v1", "reason": "gấp", "ticket": "INC-1", **invalid}
    with pytest.raises(ValueError):
        decide_and_record(**release_inputs, release_id="r", gate_result={"decision": "FAIL"}, override=override)
    assert release_inputs["registry"].by_label()["version"] == 1
    assert not release_inputs["audit_path"].exists()


def test_psi_uses_missing_categories_and_custom_floor():
    assert psi({"a": 0, "b": 1}, {"b": 1}) == 0
    assert psi({"a": 1}, {"b": 1}, eps=0.01) == pytest.approx(2 * 0.99 * math.log(100))
    assert psi({}, {}) == 0
