from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "infra-team" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import policy

CANDIDATE = b"Frozen synthetic architecture candidate. No real systems."
DIGEST = hashlib.sha256(CANDIDATE).hexdigest()


def passing_report(profile="default"):
    routing = policy.route("review", "standard", profile)
    checks = {**{key: False for key in policy.GATES}, "G03": True, "C01": False}
    checks.update({entry["id"]: entry["test"] for entry in policy.profile(profile)["checks"]})
    evidence = {}
    audit = {}
    for index, (check, requires_test) in enumerate(checks.items(), start=1):
        eid = f"E{index:02}"
        item = dict(
            source_type="test" if requires_test else "inspection", checks=[check],
            locator=f"synthetic-review-artifact#{eid}", scope="isolated synthetic environment",
            observation=f"synthetic observation for {check}", date="2026-12-07",
        )
        item["class"] = "VERIFIED"
        if requires_test:
            item["outcome"] = "PASS"
        evidence[eid] = item
        audit[check] = {"status": "PASS", "reason": "synthetic fixture", "evidence": [eid]}
    return dict(
        schema_version=1, profile=profile, mode="review", depth="standard", specialists=[],
        snapshot=DIGEST, persistent_data=True, critical_claims=["C01"], evidence=evidence,
        audit=dict(role=policy.AUDITOR, run_id="independent", snapshot=DIGEST, checks=audit),
        design_runs={role: str(i) for i, role in enumerate([routing["coordinator"], *routing["parallel"]])},
        risks={}, score=None, reported_decision="APPROVE",
    )


class PolicyTests(unittest.TestCase):
    def validate(self, report, profile="default", digest=DIGEST):
        return policy.decision(report, profile, digest)

    def test_complete_report_approves_each_profile(self):
        for profile in policy.PROFILE_NAMES:
            with self.subTest(profile=profile):
                self.assertEqual(self.validate(passing_report(profile), profile)["decision"], "APPROVE")

    def test_version_conflict_beats_perfect_score(self):
        report = passing_report()
        report["evidence"]["E01"].update({"class": "CONTRADICTED", "observation": "Unsupported Istio/K8s"})
        report["score"] = {key: dict(points=limit, reason="illustrative", evidence=["E02"])
                           for key, limit in policy.RUBRIC.items()}
        result = self.validate(report)
        self.assertEqual((result["decision"], result["score"]), ("REJECT", 100))
        self.assertFalse(result["reported_decision_matches"])

    def test_change_direction_precedes_evidence_request(self):
        report = passing_report()
        report["evidence"]["E01"]["class"] = "CONTRADICTED"
        report["audit"]["checks"]["G03"]["evidence"] = []
        outcome = self.validate(report)
        self.assertEqual(outcome["decision"], "REJECT")
        actions = outcome["next_actions"]
        self.assertEqual([(item["check"], item["priority"], item["status"]) for item in actions],
                         [("G01", "P0", "FAIL"), ("G03", "P1", "UNKNOWN")])
        self.assertIn("supported", actions[0]["direction"])
        self.assertEqual(actions[0]["evidence"], ["E01"])
        self.assertIn("restore result", actions[1]["direction"])
        self.assertIn("RPO/RTO", actions[1]["acceptance"])
        self.assertEqual(self.validate(passing_report())["next_actions"], [])

    def test_reviewer_and_audit_blockers_have_next_actions(self):
        report = passing_report()
        del report["design_runs"]["infra-platform-architect"]
        report["audit"] = None
        outcome = self.validate(report, digest=None)
        actions = {item["check"]: item for item in outcome["next_actions"]}
        self.assertEqual(outcome["decision"], "CONDITIONAL")
        self.assertEqual(actions["REVIEW"]["owner_role"], "infra-platform-architect")
        self.assertEqual(actions["AUDIT"]["owner_role"], "infra-design-auditor")
        self.assertIn("hash matches", actions["SNAPSHOT"]["acceptance"])

    def test_claim_failure_traces_its_evidence_through_g07(self):
        report = passing_report()
        report["evidence"]["E11"]["class"] = "CONTRADICTED"
        outcome = self.validate(report)
        action = next(item for item in outcome["next_actions"] if item["check"] == "G07")
        self.assertEqual((outcome["decision"], action["priority"]), ("REJECT", "P0"))
        self.assertEqual(action["related_checks"], ["C01"])
        self.assertIn("E11", action["evidence"])

    def test_markdown_rendering_keeps_external_report_text_inert(self):
        report = passing_report()
        check = report["audit"]["checks"]["G01"]
        check.update(status="FAIL", reason="<script>test</script>\n# misleading heading")
        result = self.validate(report)
        rendered = policy.render_actions(result)
        self.assertTrue(rendered.startswith("## REJECT"))
        self.assertIn("P0 · G01 · FAIL", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("\n# misleading", rendered)

    def test_missing_or_insufficient_gate_evidence(self):
        for variant in ("missing", "empty", "inferred", "unknown", "unmatched"):
            with self.subTest(variant=variant):
                report = passing_report()
                if variant == "missing":
                    del report["audit"]["checks"]["G01"]
                elif variant == "empty":
                    report["audit"]["checks"]["G01"]["evidence"] = []
                elif variant in ("inferred", "unknown"):
                    record = {"inferred": ("INFERRED", "analysis"),
                              "unknown": ("UNKNOWN", "unavailable")}[variant]
                    report["evidence"]["E01"].update({"class": record[0], "source_type": record[1]})
                else:
                    report["audit"]["checks"]["G01"]["evidence"] = ["E02"]
                    with self.assertRaisesRegex(ValueError, "G01"):
                        self.validate(report)
                    continue
                result = self.validate(report)
                self.assertEqual(result["decision"], "CONDITIONAL")
                self.assertEqual(result["checks"]["G01"], "UNKNOWN")

    def test_backups_require_actual_restore_when_data_persists(self):
        report = passing_report()
        report["evidence"]["E03"].update(source_type="inspection", observation="backup exists")
        del report["evidence"]["E03"]["outcome"]
        self.assertEqual(self.validate(report)["checks"]["G03"], "UNKNOWN")
        report["persistent_data"] = False
        self.assertEqual(self.validate(report)["checks"]["G03"], "PASS")
        report["persistent_data"] = None
        self.assertEqual(self.validate(report)["checks"]["G03"], "UNKNOWN")

    def test_failed_test_cannot_be_verified_success(self):
        report = passing_report()
        report["evidence"]["E03"]["outcome"] = "FAIL"
        with self.assertRaisesRegex(ValueError, "CONTRADICTED"):
            self.validate(report)
        report["evidence"]["E03"]["class"] = "CONTRADICTED"
        self.assertEqual(self.validate(report)["decision"], "REJECT")

    def test_offline_registry_and_unauthorized_change_block(self):
        for profile, check in (("air-gapped", "P-AIR-01"), ("default", "G08")):
            report = passing_report(profile)
            report["audit"]["checks"][check]["status"] = "FAIL"
            self.assertEqual(self.validate(report, profile)["decision"], "REJECT")

    def test_profile_cannot_be_downgraded(self):
        with self.assertRaisesRegex(ValueError, "profile"):
            self.validate(passing_report("default"), "financial")
        report = passing_report("financial")
        del report["audit"]["checks"]["P-FIN-04"]
        self.assertEqual(self.validate(report, "financial")["decision"], "CONDITIONAL")

    def test_unverified_key_claim_blocks_g07(self):
        report = passing_report()
        del report["audit"]["checks"]["C01"]
        result = self.validate(report)
        self.assertEqual(result["checks"]["G07"], "UNKNOWN")
        self.assertEqual(result["decision"], "CONDITIONAL")

    def test_audit_missing_stale_or_same_run(self):
        report = passing_report()
        report["audit"] = None
        self.assertEqual(self.validate(report)["decision"], "CONDITIONAL")
        report = passing_report()
        report["audit"]["snapshot"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.validate(report)
        report = passing_report()
        report["audit"]["run_id"] = next(iter(report["design_runs"].values()))
        with self.assertRaisesRegex(ValueError, "independent"):
            self.validate(report)

    def test_no_candidate_or_required_reviewer_is_conditional(self):
        report = passing_report()
        self.assertEqual(self.validate(report, digest=None)["decision"], "CONDITIONAL")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.validate(report, digest="0" * 64)
        del report["design_runs"]["infra-platform-architect"]
        self.assertEqual(self.validate(report)["decision"], "CONDITIONAL")

    def test_critical_risk_requires_verified_closure(self):
        report = passing_report()
        report["risks"]["R01"] = dict(severity="CRITICAL", status="OPEN", description="Risk")
        self.assertEqual(self.validate(report)["decision"], "REJECT")
        report["risks"]["R01"].update(status="CLOSED", closure_evidence=["E02"])
        self.assertEqual(self.validate(report)["decision"], "REJECT")
        report["risks"]["R01"]["closure_evidence"] = ["E10"]
        self.assertEqual(self.validate(report)["decision"], "APPROVE")

    def test_routing_modes_profiles_and_optional_gpu(self):
        for mode in policy.MODES:
            for depth in ("quick", "standard", "deep"):
                plan = policy.route(mode, depth, "default")
                self.assertEqual(plan["after_candidate"], policy.AUDITOR)
                self.assertNotIn(policy.AUDITOR, plan["parallel"])
                self.assertNotIn("infra-gpu-architect", plan["parallel"])
                if depth == "deep":
                    self.assertEqual(len(plan["parallel"]), 4)
        for plan in (policy.route("review", "quick", "default", ["gpu"]),
                     policy.route("review", "quick", "ai-infrastructure")):
            self.assertIn("infra-gpu-architect", plan["parallel"])

    def test_cli_exit_codes_and_candidate_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate.md"
            candidate.write_bytes(CANDIDATE)
            command = [sys.executable, str(SCRIPTS / "policy.py"), "check", "-", "--legacy", "--profile",
                       "default", "--candidate", str(candidate)]
            report = passing_report()

            def run(data):
                return subprocess.run(command, input=data, text=True, capture_output=True, check=False)

            self.assertEqual(run(json.dumps(report)).returncode, 0)
            report["audit"]["checks"]["G01"]["status"] = "UNKNOWN"
            report["reported_decision"] = "CONDITIONAL"
            self.assertEqual(run(json.dumps(report)).returncode, 2)
            report["audit"]["checks"]["G01"]["status"] = "FAIL"
            report["reported_decision"] = "REJECT"
            self.assertEqual(run(json.dumps(report)).returncode, 3)
            report["reported_decision"] = "APPROVE"
            self.assertEqual(run(json.dumps(report)).returncode, 1)
            self.assertEqual(run('{"profile":"default","profile":"financial"}').returncode, 1)
            candidate.write_bytes(b"changed candidate")
            self.assertEqual(run(json.dumps(report)).returncode, 1)
