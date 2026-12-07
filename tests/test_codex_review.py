from pathlib import Path
import sys
import unittest

from test_policy import DIGEST, passing_report

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from codex_review import collect_phase, policy, require_completed_turn, reviewed_input


class CodexReviewTests(unittest.TestCase):
    def test_completed_child_is_bound_to_specific_turn_and_output(self):
        events = self.events()
        result = collect_phase(events, "parent", "review")
        self.assertEqual(result, {"child": {"path": "/root/reviewer", "output": "actual findings"}})

    def test_missing_completion_or_wrong_turn_can_never_verify(self):
        events = self.events()
        with self.assertRaisesRegex(ValueError, "completion unverified"):
            collect_phase(events[:-1], "parent", "review")
        with self.assertRaisesRegex(ValueError, "completion unverified"):
            collect_phase(events, "parent", "different-turn")

    def test_missing_child_output_or_new_turn_can_never_verify(self):
        events = self.events()
        with self.assertRaisesRegex(ValueError, "output missing"):
            collect_phase(events[:1] + events[2:], "parent", "review")
        with self.assertRaisesRegex(ValueError, "more than one turn"):
            collect_phase(events + [events[2]], "parent", "review")

    def test_reviewer_omitting_frozen_input_cannot_verify(self):
        with self.assertRaisesRegex(ValueError, "complete input"):
            reviewed_input('{"reviewed_input":{"snapshot":"sha"}}',
                           {"snapshot": "sha", "evidence": {"E01": "required evidence"}})

    def test_failed_native_turn_reports_cause_and_cannot_verify(self):
        events = self.events()
        events[2]["params"]["turn"].update(status="failed", error={"message": "provider unavailable"})
        with self.assertRaisesRegex(ValueError, "Native reviewer turn ended with status failed: provider unavailable"):
            collect_phase(events, "parent", "review")
        with self.assertRaisesRegex(ValueError, "Codex review turn ended with status interrupted"):
            require_completed_turn({"status": "interrupted", "error": None}, "Codex review turn")

    @staticmethod
    def events():
        def event(method, thread, turn, value):
            return {"method": method, "params": {"threadId": thread, "turnId": turn, **value}}
        return [
            event("item/completed", "parent", "review", {"item": {
                "type": "subAgentActivity", "kind": "started", "agentThreadId": "child",
                "agentPath": "/root/reviewer"}}),
            event("item/completed", "child", "child-turn", {"item": {
                "type": "agentMessage", "text": "actual findings"}}),
            event("turn/completed", "child", "child-turn", {"turn": {
                "id": "child-turn", "status": "completed"}}),
            event("item/completed", "parent", "review", {"item": {
                "type": "subAgentActivity", "kind": "completed", "agentThreadId": "child",
                "agentPath": "/root/reviewer"}}),
        ]


class ReceiptTests(unittest.TestCase):
    def setup_report(self):
        self.report = passing_report()
        self.report["schema_version"] = 2
        self.report["score"] = {key: {"points": limit, "reason": "Synthetic evidence", "evidence": ["E01"]}
                                for key, limit in policy.RUBRIC.items()}
        # The auditor confirms every class and owns the score that the threshold uses.
        self.report["audit"]["evidence_classes"] = {eid: item["class"]
                                                    for eid, item in self.report["evidence"].items()}
        self.report["audit"]["score"] = self.report["score"]
        ids = [f"00000000-0000-4000-8000-{i:012}" for i in range(1, 10)]
        self.report["design_runs"] = dict(zip(self.report["design_runs"], ids[4:]))
        self.report["audit"]["run_id"] = ids[3]
        self.receipt = dict(source="codex-app-server", snapshot=DIGEST, parent_thread=ids[0],
                            design_turn=ids[1], audit_turn=ids[2], audit_run=ids[3],
                            report_sha256=policy.report_digest(self.report),
                            design_runs=dict(self.report["design_runs"]))

    def test_schema_two_cannot_approve_without_native_receipt(self):
        self.setup_report()
        result = policy.decision(self.report, "default", DIGEST)
        self.assertEqual(result["decision"], "CONDITIONAL")
        self.assertEqual(result["run_provenance"], "unverified")

    def test_legacy_downgrade_does_not_allow_implicit_approval(self):
        legacy = passing_report()
        result = policy.decision(legacy, "default", DIGEST, permit_legacy=False)
        self.assertIn("Legacy schema approval not enabled", result["blockers"])
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_matching_receipt_allows_approval(self):
        self.setup_report()
        result = policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)
        self.assertEqual(result["decision"], "APPROVE")
        self.assertEqual(result["run_provenance"], "runtime_receipt")

    def test_unsigned_receipt_replay_never_grants_approval(self):
        self.setup_report()
        result = policy.decision(self.report, "default", DIGEST, self.receipt)
        self.assertEqual(result["decision"], "CONDITIONAL")
        self.assertEqual(result["run_provenance"], "receipt_replayed")

    def test_report_with_unsupported_check_cannot_approve_even_with_receipt(self):
        self.setup_report()
        self.report["audit"]["checks"]["model-added-check"] = {
            "status": "PASS", "reason": "Synthetic unexpected key", "evidence": [],
        }
        self.receipt["report_sha256"] = policy.report_digest(self.report)
        with self.assertRaisesRegex(ValueError, "Unknown audit check"):
            policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)

    def test_stale_mismatched_or_non_independent_receipt_is_rejected(self):
        self.setup_report()
        invalid = ({"snapshot": "0" * 64}, {"audit_run": self.receipt["parent_thread"]},
                   {"design_runs": {}}, {"audit_turn": self.receipt["design_turn"]},
                   {"audit_turn": "/root/auditor"})
        for fields in invalid:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                policy.decision(self.report, "default", DIGEST, {**self.receipt, **fields})

    def test_missing_receipt_cannot_hide_a_failure(self):
        self.setup_report()
        self.report["audit"]["checks"]["G01"]["status"] = "FAIL"
        self.assertEqual(policy.decision(self.report, "default", DIGEST)["decision"], "REJECT")

    def test_same_candidate_and_ids_do_not_allow_evidence_or_audit_replay(self):
        self.setup_report()
        self.report["evidence"]["E01"]["observation"] = "Replaced evidence"
        with self.assertRaisesRegex(ValueError, "report digest mismatch"):
            policy.decision(self.report, "default", DIGEST, self.receipt)
        self.setup_report()
        self.report["audit"]["checks"]["G01"]["reason"] = "Replaced audit judgement"
        with self.assertRaisesRegex(ValueError, "report digest mismatch"):
            policy.decision(self.report, "default", DIGEST, self.receipt)

    def test_score_boundaries_never_override_gates(self):
        for score, outcome in [(74, "REJECT"), (75, "CONDITIONAL"),
                               (89, "CONDITIONAL"), (90, "APPROVE")]:
            with self.subTest(score=score):
                self.setup_report()
                self.report["score"]["feasibility"]["points"] -= min(20, 100 - score)
                self.report["score"]["security"]["points"] -= max(0, 80 - score)
                self.receipt["report_sha256"] = policy.report_digest(self.report)
                result = policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)
                self.assertEqual((result["score"], result["decision"]), (score, outcome))

    def test_unknown_or_inferred_evidence_earns_no_schema_two_points(self):
        self.setup_report()
        self.report["evidence"]["E01"].update({"class": "INFERRED", "source_type": "analysis"})
        self.receipt["report_sha256"] = policy.report_digest(self.report)
        outcome = policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)
        self.assertTrue(any(b.startswith("Auditor score invalid") for b in outcome["blockers"]))
        self.assertIsNone(outcome["score"])
        self.assertNotEqual(outcome["decision"], "APPROVE")

    def test_receipted_audit_without_score_cannot_approve(self):
        self.setup_report()
        self.report["audit"]["score"] = None
        self.receipt["report_sha256"] = policy.report_digest(self.report)
        outcome = policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)
        self.assertIn("Evidence-backed score incomplete", outcome["blockers"])
        self.assertEqual(outcome["decision"], "CONDITIONAL")


class AuditorClassificationTests(unittest.TestCase):
    """The auditor, not the author, fixes the final evidence class and the approval score."""

    setup_report = ReceiptTests.setup_report

    def decide(self):
        self.receipt["report_sha256"] = policy.report_digest(self.report)
        return policy.decision(self.report, "default", DIGEST, self.receipt, live_capture=True)

    def g03_evidence(self):
        return next(eid for eid, item in self.report["evidence"].items() if item["checks"] == ["G03"])

    def test_auditor_downgrade_blocks_a_verified_only_gate(self):
        self.setup_report()
        self.report["audit"]["evidence_classes"][self.g03_evidence()] = "INFERRED"
        result = self.decide()
        self.assertEqual(result["checks"]["G03"], "UNKNOWN")
        self.assertEqual(result["decision"], "CONDITIONAL")
        self.assertEqual(result["class_attestation"], "auditor")

    def test_auditor_cannot_raise_an_author_class(self):
        self.setup_report()
        eid = self.g03_evidence()
        self.report["evidence"][eid].update({"class": "INFERRED", "source_type": "analysis"})
        self.report["evidence"][eid].pop("outcome", None)
        self.report["audit"]["evidence_classes"][eid] = "VERIFIED"
        result = self.decide()
        self.assertEqual(result["checks"]["G03"], "UNKNOWN")
        self.assertNotEqual(result["decision"], "APPROVE")

    def test_unclassified_evidence_counts_as_unknown(self):
        self.setup_report()
        del self.report["audit"]["evidence_classes"][self.g03_evidence()]
        self.assertEqual(self.decide()["checks"]["G03"], "UNKNOWN")

    def test_auditor_contradiction_rejects(self):
        self.setup_report()
        self.report["audit"]["evidence_classes"]["E02"] = "CONTRADICTED"
        result = self.decide()
        self.assertEqual(result["checks"]["G02"], "FAIL")
        self.assertEqual(result["decision"], "REJECT")

    def test_missing_classification_blocks_approval(self):
        self.setup_report()
        del self.report["audit"]["evidence_classes"]
        result = self.decide()
        self.assertIn("Auditor did not classify the evidence", result["blockers"])
        self.assertEqual(result["class_attestation"], "author")
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_author_score_alone_cannot_pass_threshold(self):
        self.setup_report()
        self.report["audit"]["score"] = None
        result = self.decide()
        self.assertEqual(result["claimed_score"], 100)
        self.assertIsNone(result["score"])
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_classes_for_unknown_evidence_are_rejected(self):
        self.setup_report()
        self.report["audit"]["evidence_classes"]["E99"] = "VERIFIED"
        result = self.decide()
        self.assertTrue(any(b.startswith("Auditor classification invalid") for b in result["blockers"]))
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_partial_auditor_score_cannot_ride_on_claimed_score(self):
        self.setup_report()
        self.report["audit"]["score"] = {k: dict(v) for k, v in self.report["score"].items()}
        self.report["audit"]["score"]["feasibility"]["points"] = 0  # auditor: 80, author: 100
        result = self.decide()
        self.assertEqual((result["claimed_score"], result["score"]), (100, 80))
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_score_citing_contradicted_evidence_blocks_instead_of_crashing(self):
        self.setup_report()
        self.report["audit"]["evidence_classes"]["E01"] = "CONTRADICTED"
        result = self.decide()
        self.assertEqual(result["decision"], "REJECT")
        self.assertTrue(any(b.startswith("Auditor score invalid") for b in result["blockers"]))

    def test_unclassified_ids_are_reported(self):
        self.setup_report()
        del self.report["audit"]["evidence_classes"]["E02"]
        self.assertIn("Auditor left evidence unclassified", self.decide()["blockers"])

    def test_inferred_closure_cannot_close_a_critical_risk(self):
        self.setup_report()
        eid = next(e for e, item in self.report["evidence"].items() if item["checks"] == ["G10"])
        self.report["risks"] = {"R01": {"severity": "CRITICAL", "description": "Synthetic risk",
                                        "status": "CLOSED", "closure_evidence": [eid]}}
        self.report["audit"]["evidence_classes"][eid] = "INFERRED"
        result = self.decide()
        self.assertEqual(result["checks"]["G10"], "FAIL")
        self.assertEqual(result["decision"], "REJECT")

