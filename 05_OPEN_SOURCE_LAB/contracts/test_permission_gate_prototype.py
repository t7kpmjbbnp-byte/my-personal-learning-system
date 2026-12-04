"""Synthetic-only tests for Permission Gate and Approval Verifier."""
import copy
import unittest

from permission_gate_prototype import (
    canonical_plan_hash,
    evaluate_policy,
    verify_approval,
)

NOW = "2026-12-04T15:00:00Z"
FRESH = "2026-12-06T00:00:00Z"


def fixtures():
    task = {
        "schemaVersion": 1, "taskId": "task_synthetic_001", "createdAt": NOW,
        "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
        "goal": "Check a synthetic fixture", "requestedCapabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "risk": "low",
    }
    plan = {
        "schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_synthetic_001",
        "createdAt": NOW,
        "steps": [{"stepId": "step_0001", "operation": "fixture.read",
                   "capability": "fixture.read", "resourceId": "fixture-001",
                   "inputDigest": "sha256:" + "a" * 64}],
    }
    plan["planHash"] = canonical_plan_hash(plan)
    registry = [{
        "capability": "fixture.read", "status": "active",
        "evidenceExpiresAt": FRESH, "allowedOperations": ["fixture.read"],
        "allowedScopes": ["metadata-read"],
    }]
    approval = {
        "schemaVersion": 1, "approvalId": "approval_001", "taskId": task["taskId"],
        "planHash": plan["planHash"], "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-human", "approvedAt": NOW,
        "expiresAt": "2026-12-05T15:00:00Z", "nonce": "synthetic-nonce-000001",
    }
    return task, plan, registry, approval



def synthetic_policy(task, plan, registry, now):
    return evaluate_policy(
        task, plan, registry, now,
        registry_verifier=lambda _: True,
    )


class PermissionGatePrototypeTests(unittest.TestCase):
    def test_declared_fresh_low_risk_read_is_allowed(self):
        task, plan, registry, _ = fixtures()
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "allow")
        self.assertEqual(result["allowedCapabilities"], ["fixture.read"])

    def test_unknown_capability_is_denied_by_default(self):
        task, plan, registry, _ = fixtures()
        registry.clear()
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("UNKNOWN_OR_INACTIVE_CAPABILITY", result["reasonCodes"])

    def test_capability_not_requested_is_denied(self):
        task, plan, registry, _ = fixtures()
        plan["steps"][0]["capability"] = "fixture.write"
        plan["planHash"] = canonical_plan_hash(plan)
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("CAPABILITY_NOT_REQUESTED", result["reasonCodes"])

    def test_resource_out_of_scope_is_denied(self):
        task, plan, registry, _ = fixtures()
        plan["steps"][0]["resourceId"] = "other-resource"
        plan["planHash"] = canonical_plan_hash(plan)
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("RESOURCE_OUT_OF_SCOPE", result["reasonCodes"])

    def test_stale_registry_evidence_is_denied(self):
        task, plan, registry, _ = fixtures()
        registry[0]["evidenceExpiresAt"] = "2020-01-01T00:00:00Z"
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("STALE_REGISTRY_EVIDENCE", result["reasonCodes"])

    def test_non_allowlisted_operation_is_denied(self):
        task, plan, registry, _ = fixtures()
        plan["steps"][0]["operation"] = "fixture.delete"
        plan["planHash"] = canonical_plan_hash(plan)
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("OPERATION_NOT_ALLOWLISTED", result["reasonCodes"])

    def test_high_risk_task_requires_review(self):
        task, plan, registry, _ = fixtures()
        task["risk"] = "high"
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "needs-review")
        self.assertEqual(result["allowedCapabilities"], [])

    def test_plan_hash_mutation_is_denied(self):
        task, plan, registry, _ = fixtures()
        plan["steps"][0]["inputDigest"] = "sha256:" + "b" * 64
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("PLAN_HASH_MISMATCH", result["reasonCodes"])

    def test_missing_identity_adapter_fails_closed(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
        )
        self.assertEqual(result["reasonCode"], "IDENTITY_VERIFIER_UNAVAILABLE")

    def test_missing_atomic_nonce_adapter_fails_closed(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "NONCE_RESERVATION_UNAVAILABLE")

    def test_exact_synthetic_approval_can_pass_with_test_adapters(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        used = set()
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda approver, approval_id, nonce: (
                approver == "synthetic-human" and approval_id == "approval_001"
            ),
            reserve_nonce=lambda approval_id, nonce: (
                False if nonce in used else not used.add(nonce)
            ),
        )
        self.assertTrue(result["valid"])

    def test_approval_plan_mismatch_is_rejected_before_adapters(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        changed = copy.deepcopy(approval)
        changed["planHash"] = "sha256:" + "c" * 64
        result = verify_approval(
            changed, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "APPROVAL_PLAN_MISMATCH")

    def test_approval_resource_expansion_is_rejected(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        approval["resources"].append(
            {"resourceId": "extra-resource", "scope": "workspace-write"}
        )
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "APPROVAL_RESOURCE_MISMATCH")

    def test_expired_approval_is_rejected(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        approval["expiresAt"] = "2000-01-01T00:00:00Z"
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "APPROVAL_EXPIRED")

    def test_replayed_nonce_is_rejected_by_atomic_test_adapter(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        used = set()

        def reserve_once(approval_id, nonce):
            if nonce in used:
                return False
            used.add(nonce)
            return True

        kwargs = {
            "policy_decision_verifier": lambda _: True,
            "identity_verifier": lambda *_: True,
            "reserve_nonce": reserve_once,
        }
        first = verify_approval(approval, task, plan, policy, NOW, **kwargs)
        second = verify_approval(approval, task, plan, policy, NOW, **kwargs)
        self.assertTrue(first["valid"])
        self.assertEqual(second["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")

    def test_policy_deny_cannot_be_overridden_by_approval(self):
        task, plan, registry, approval = fixtures()
        registry.clear()
        policy = synthetic_policy(task, plan, registry, NOW)
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "POLICY_NOT_ALLOW")


    def test_malformed_plan_step_fails_closed_without_crashing(self):
        task, plan, registry, _ = fixtures()
        plan["steps"][0]["capability"] = []
        plan["planHash"] = canonical_plan_hash(plan)
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("INVALID_PLAN_CONTRACT", result["reasonCodes"])

    def test_malformed_registry_fails_closed(self):
        task, plan, _, _ = fixtures()
        result = synthetic_policy(task, plan, None, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("INVALID_REGISTRY", result["reasonCodes"])

    def test_invalid_clock_fails_closed_with_schema_valid_decision(self):
        task, plan, registry, _ = fixtures()
        result = synthetic_policy(task, plan, registry, "not-a-time")
        self.assertEqual(result["decision"], "deny")
        self.assertEqual(result["evaluatedAt"], "1970-01-01T00:00:00Z")
        from jsonschema import Draft202012Validator, FormatChecker
        import json
        from pathlib import Path
        schema = json.loads(Path(__file__).with_name("agent-contracts.v1.schema.json").read_text(encoding="utf-8"))
        validator = Draft202012Validator(
            {"$schema": schema["$schema"], "$ref": "#/$defs/PolicyDecision", "$defs": schema["$defs"]},
            format_checker=FormatChecker(),
        )
        validator.validate(result)


    def test_resource_scope_not_allowlisted_is_denied(self):
        task, plan, registry, _ = fixtures()
        registry[0]["allowedScopes"] = ["content-read"]
        result = synthetic_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("RESOURCE_SCOPE_NOT_ALLOWLISTED", result["reasonCodes"])


    def test_missing_registry_verifier_fails_closed(self):
        task, plan, registry, _ = fixtures()
        result = evaluate_policy(task, plan, registry, NOW)
        self.assertEqual(result["decision"], "deny")
        self.assertIn("REGISTRY_VERIFIER_UNAVAILABLE", result["reasonCodes"])

    def test_untrusted_registry_evidence_fails_closed(self):
        task, plan, registry, _ = fixtures()
        result = evaluate_policy(
            task, plan, registry, NOW,
            registry_verifier=lambda _: False,
        )
        self.assertEqual(result["decision"], "deny")
        self.assertIn("REGISTRY_EVIDENCE_NOT_AUTHENTIC", result["reasonCodes"])

    def test_missing_policy_decision_verifier_fails_closed(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        result = verify_approval(
            approval, task, plan, policy, NOW,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "POLICY_DECISION_VERIFIER_UNAVAILABLE")

    def test_untrusted_policy_decision_is_rejected(self):
        task, plan, registry, approval = fixtures()
        policy = synthetic_policy(task, plan, registry, NOW)
        result = verify_approval(
            approval, task, plan, policy, NOW,
            policy_decision_verifier=lambda _: False,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda *_: True,
        )
        self.assertEqual(result["reasonCode"], "POLICY_DECISION_NOT_AUTHENTIC")


if __name__ == "__main__":
    unittest.main(verbosity=2)
