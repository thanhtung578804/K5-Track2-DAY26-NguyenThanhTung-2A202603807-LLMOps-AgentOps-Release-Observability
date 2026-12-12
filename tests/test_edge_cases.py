"""Unit tests bổ sung cho các trường hợp biên của CP2, CP3, CP4 và Bonus B2."""

import json
import pytest

from lab.bundle import compute_digest
from lab.drift import drift_level, psi
from lab.gate import QUALITY_CHECKS, decide
from lab.release import AUDIT_FIELDS, decide_and_record


# ---------- CP2: compute_digest edge cases ----------
def test_digest_key_order_independent_nested():
    b1 = {
        "name": "a",
        "model": "logix-mini",
        "params": {"temperature": 0.2, "max_tokens": 256},
        "prompt": "Xin chào",
        "tools": [{"name": "lookup_order", "parameters": {"order_id": "string", "verbose": "bool"}}],
    }
    b2 = {
        "commit_message": "khác",
        "tools": [{"parameters": {"verbose": "bool", "order_id": "string"}, "name": "lookup_order"}],
        "prompt": "Xin chào",
        "params": {"max_tokens": 256, "temperature": 0.2},
        "model": "logix-mini",
        "extra_field": 123,
    }
    assert compute_digest(b1) == compute_digest(b2)


def test_digest_changes_on_every_pinned_field():
    base = {
        "model": "logix-mini",
        "params": {"temperature": 0.2, "max_tokens": 256},
        "prompt": "hello",
        "tools": [{"name": "lookup_order", "parameters": {"order_id": "string"}}],
    }
    d0 = compute_digest(base)
    assert compute_digest({**base, "model": "logix-pro"}) != d0
    assert compute_digest({**base, "prompt": "hello!"}) != d0
    assert compute_digest({**base, "tools": []}) != d0


# ---------- CP3: gate edge cases ----------
def test_gate_inconclusive_takes_priority_over_fail(policy, metrics):
    # Candidate vừa tool_error_rate=0.5 (FAIL) vừa judge_coverage=0.5 (INCONCLUSIVE)
    g = decide(metrics(), metrics(tool_error_rate=0.5, judge_coverage=0.5), policy)
    assert g["decision"] == "INCONCLUSIVE"
    assert g["checks"] == []
    assert g["reasons"]


def test_gate_inconclusive_on_missing_or_none_metric(policy, metrics):
    cand = metrics()
    cand["score"] = None
    g = decide(metrics(), cand, policy)
    assert g["decision"] == "INCONCLUSIVE"

    base = metrics()
    del base["p95_latency_ms"]
    g2 = decide(base, metrics(), policy)
    assert g2["decision"] == "INCONCLUSIVE"


def test_gate_inconclusive_on_nonpositive_baseline_denom(policy, metrics):
    assert decide(metrics(p95_latency_ms=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(cost_per_item_usd=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_gate_inconclusive_on_baseline_too_few_samples(policy, metrics):
    assert decide(metrics(n=10), metrics(n=20), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(judge_coverage=0.8), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_gate_boundary_values_pass(policy, metrics):
    base = metrics(n=15, judge_coverage=0.9, score=0.85, p95_latency_ms=1000.0, cost_per_item_usd=0.0001)
    cand = metrics(
        n=15,
        judge_coverage=0.9,
        json_valid_rate=0.95,
        tool_error_rate=0.05,
        score=0.83,  # drop = 0.02 == score_drop_max
        p95_latency_ms=1300.0,  # ratio = 1.3 == p95_latency_ratio_max
        cost_per_item_usd=0.0002,  # ratio = 2.0 == cost_ratio_max
    )
    g = decide(base, cand, policy)
    assert g["decision"] == "PASS"
    assert len(g["checks"]) == 5
    assert all(c["ok"] for c in g["checks"])


def test_gate_computes_all_5_checks_on_multi_fail(policy, metrics):
    base = metrics(score=0.90, p95_latency_ms=500.0, cost_per_item_usd=0.0001)
    cand = metrics(
        json_valid_rate=0.80,
        tool_error_rate=0.30,
        score=0.85,  # drop = 0.05 > 0.02
        p95_latency_ms=1000.0,  # ratio = 2.0 > 1.3
        cost_per_item_usd=0.0005,  # ratio = 5.0 > 2.0
    )
    g = decide(base, cand, policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    assert all(not c["ok"] for c in g["checks"])
    assert len(g["reasons"]) == 5


# ---------- CP4: release edge cases ----------
class _FakeReg:
    def __init__(self):
        self.labels = {"production": 1}
        self.versions = {1: {"version": 1, "digest": "sha256:1111"}}

    def register(self, bundle):
        for e in self.versions.values():
            if e["digest"] == bundle.digest:
                return e
        v = max(self.versions) + 1
        self.versions[v] = {"version": v, "digest": bundle.digest}
        return self.versions[v]

    def set_label(self, version, label="production", reason=""):
        self.labels[label] = version
        return self.versions[version]

    def by_label(self, label="production"):
        return self.versions[self.labels[label]]


class _FakeBundle:
    digest = "sha256:2222"
    data = {}
    path = None


def test_release_inconclusive_pauses_and_records_all_audit_fields(tmp_path, policy):
    reg = _FakeReg()
    audit_path = tmp_path / "audit.jsonl"
    rec = decide_and_record(
        release_id="rel-inc",
        gate_result={"decision": "INCONCLUSIVE"},
        candidate=_FakeBundle(),
        baseline_entry=reg.by_label(),
        registry=reg,
        audit_path=audit_path,
        policy=policy,
        dataset_version="ds-1",
        evidence={"gate": "g.json"},
        actor="student-test",
    )
    assert rec["action"] == "paused"
    assert reg.labels["production"] == 1
    assert set(AUDIT_FIELDS).issubset(rec.keys())
    saved = json.loads(audit_path.read_text(encoding="utf-8").strip())
    assert saved["action"] == "paused" and saved["production_version_after"] == 1


def test_release_valid_override_promotes(tmp_path, policy):
    reg = _FakeReg()
    audit_path = tmp_path / "audit.jsonl"
    ov = {"name": "emergency-promotion-v1", "reason": "Sales urgent", "ticket": "INC-999"}
    rec = decide_and_record(
        release_id="rel-ov",
        gate_result={"decision": "FAIL"},
        candidate=_FakeBundle(),
        baseline_entry=reg.by_label(),
        registry=reg,
        audit_path=audit_path,
        policy=policy,
        dataset_version="ds-1",
        evidence={},
        actor="student-test",
        override=ov,
    )
    assert rec["action"] == "override-promoted"
    assert reg.labels["production"] == 2
    assert rec["override"] == ov


def test_release_invalid_override_does_not_write_audit_or_promote(tmp_path, policy):
    reg = _FakeReg()
    audit_path = tmp_path / "audit.jsonl"
    for bad_ov in (
        {"name": "unknown-override", "reason": "r", "ticket": "INC-1"},
        {"name": "emergency-promotion-v1", "reason": "   ", "ticket": "INC-1"},
        {"name": "emergency-promotion-v1", "reason": "r", "ticket": ""},
    ):
        with pytest.raises(ValueError):
            decide_and_record(
                release_id="rel-bad",
                gate_result={"decision": "FAIL"},
                candidate=_FakeBundle(),
                baseline_entry=reg.by_label(),
                registry=reg,
                audit_path=audit_path,
                policy=policy,
                dataset_version="ds-1",
                evidence={},
                actor="student-test",
                override=bad_ov,
            )
    assert reg.labels["production"] == 1
    assert not audit_path.exists()


# ---------- Bonus B2: drift psi ----------
def test_psi_identical_is_zero_and_missing_keys():
    d = {"giao_tre": 0.4, "hang_hong": 0.3, "sai_dia_chi": 0.2, "hoan_tien": 0.1}
    assert psi(d, d) == pytest.approx(0.0, abs=1e-12)
    assert drift_level(psi(d, d)) == "stable"

    shifted = {"giao_tre": 0.8, "hang_hong": 0.1, "khac": 0.1}
    val = psi(d, shifted)
    assert val > 0.2
    assert drift_level(val) == "drift"
    assert val == pytest.approx(psi(shifted, d), rel=1e-9)
