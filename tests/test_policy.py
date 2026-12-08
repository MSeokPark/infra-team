from __future__ import annotations

import hashlib
import json
import os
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


def fail_check(report, check, reason=None):
    """Mark an audited check FAIL with a recorded counterexample (an open HIGH risk)."""
    report["risks"]["R-FAIL"] = {"severity": "HIGH", "status": "OPEN",
                                 "description": f"synthetic counterexample for {check}"}
    report["audit"]["checks"][check].update(status="FAIL", risks=["R-FAIL"])
    if reason is not None:
        report["audit"]["checks"][check]["reason"] = reason


class PolicyTests(unittest.TestCase):
    def validate(self, report, profile="default", digest=DIGEST):
        return policy.decision(report, profile, digest)

    def test_complete_report_approves_each_profile(self):
        for profile in policy.PROFILE_NAMES:
            with self.subTest(profile=profile):
                self.assertEqual(self.validate(passing_report(profile), profile)["structural_decision"], "APPROVE")

    def test_version_conflict_beats_perfect_score(self):
        report = passing_report()
        report["evidence"]["E01"].update({"class": "CONTRADICTED", "observation": "Unsupported Istio/K8s"})
        report["score"] = {key: dict(points=limit, reason="illustrative", evidence=["E02"])
                           for key, limit in policy.RUBRIC.items()}
        result = self.validate(report)
        self.assertEqual((result["structural_decision"], result["score"]), ("REJECT", 100))
        self.assertFalse(result["reported_decision_matches"])

    def test_change_direction_precedes_evidence_request(self):
        report = passing_report()
        report["evidence"]["E01"]["class"] = "CONTRADICTED"
        report["audit"]["checks"]["G03"]["evidence"] = []
        outcome = self.validate(report)
        self.assertEqual(outcome["structural_decision"], "REJECT")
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
        self.assertEqual(outcome["structural_decision"], "CONDITIONAL")
        self.assertEqual(actions["REVIEW"]["owner_role"], "infra-platform-architect")
        self.assertEqual(actions["AUDIT"]["owner_role"], "infra-design-auditor")
        self.assertIn("hash matches", actions["SNAPSHOT"]["acceptance"])

    def test_claim_failure_traces_its_evidence_through_g07(self):
        report = passing_report()
        report["evidence"]["E11"]["class"] = "CONTRADICTED"
        outcome = self.validate(report)
        action = next(item for item in outcome["next_actions"] if item["check"] == "G07")
        self.assertEqual((outcome["structural_decision"], action["priority"]), ("REJECT", "P0"))
        self.assertEqual(action["related_checks"], ["C01"])
        self.assertIn("E11", action["evidence"])

    def test_markdown_rendering_keeps_external_report_text_inert(self):
        report = passing_report()
        fail_check(report, "G01", "<script>test</script>\n# misleading heading")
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
                self.assertEqual(result["structural_decision"], "CONDITIONAL")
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
        self.assertEqual(self.validate(report)["structural_decision"], "REJECT")

    def test_offline_registry_and_unauthorized_change_block(self):
        for profile, check in (("air-gapped", "P-AIR-01"), ("default", "G08")):
            report = passing_report(profile)
            fail_check(report, check)
            self.assertEqual(self.validate(report, profile)["structural_decision"], "REJECT")

    def test_profile_cannot_be_downgraded(self):
        with self.assertRaisesRegex(ValueError, "profile"):
            self.validate(passing_report("default"), "financial")
        report = passing_report("financial")
        del report["audit"]["checks"]["P-FIN-04"]
        self.assertEqual(self.validate(report, "financial")["structural_decision"], "CONDITIONAL")

    def test_unverified_key_claim_blocks_g07(self):
        report = passing_report()
        del report["audit"]["checks"]["C01"]
        result = self.validate(report)
        self.assertEqual(result["checks"]["G07"], "UNKNOWN")
        self.assertEqual(result["structural_decision"], "CONDITIONAL")

    def test_audit_missing_stale_or_same_run(self):
        report = passing_report()
        report["audit"] = None
        self.assertEqual(self.validate(report)["structural_decision"], "CONDITIONAL")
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
        self.assertEqual(self.validate(report, digest=None)["structural_decision"], "CONDITIONAL")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.validate(report, digest="0" * 64)
        del report["design_runs"]["infra-platform-architect"]
        self.assertEqual(self.validate(report)["structural_decision"], "CONDITIONAL")

    def test_critical_risk_requires_verified_closure(self):
        report = passing_report()
        report["risks"]["R01"] = dict(severity="CRITICAL", status="OPEN", description="Risk")
        self.assertEqual(self.validate(report)["structural_decision"], "REJECT")
        report["risks"]["R01"].update(status="CLOSED", closure_evidence=["E02"])
        self.assertEqual(self.validate(report)["structural_decision"], "REJECT")
        report["risks"]["R01"]["closure_evidence"] = ["E10"]
        self.assertEqual(self.validate(report)["structural_decision"], "APPROVE")

    def test_routing_modes_profiles_and_optional_gpu(self):
        for mode in policy.MODES:
            for depth in ("quick", "standard", "deep"):
                plan = policy.route(mode, depth, "default")
                self.assertEqual(plan["after_candidate"], policy.AUDITOR)
                self.assertNotIn(policy.AUDITOR, plan["parallel"])
                self.assertNotIn("infra-gpu-architect", plan["parallel"])
                if depth == "deep":
                    self.assertEqual(len(plan["parallel"]), 4)
        secured = policy.route("plan", "standard", "kubernetes", ["security"])
        self.assertIn("infra-security-architect", secured["parallel"])
        self.assertNotIn("infra-security-architect", policy.route("plan", "standard", "kubernetes")["parallel"])
        with self.assertRaisesRegex(ValueError, "Unknown extra roles"):
            policy.route("plan", "standard", "default", ["principal"])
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

            # A perfect schema 1 report is capped: reporting APPROVE is a mismatch.
            self.assertEqual(run(json.dumps(report)).returncode, 1)
            report["reported_decision"] = "CONDITIONAL"
            self.assertEqual(run(json.dumps(report)).returncode, 2)
            report["audit"]["checks"]["G01"]["status"] = "UNKNOWN"
            report["reported_decision"] = "CONDITIONAL"
            self.assertEqual(run(json.dumps(report)).returncode, 2)
            fail_check(report, "G01")
            report["reported_decision"] = "REJECT"
            self.assertEqual(run(json.dumps(report)).returncode, 3)
            report["reported_decision"] = "APPROVE"
            self.assertEqual(run(json.dumps(report)).returncode, 1)
            self.assertEqual(run('{"profile":"default","profile":"financial"}').returncode, policy.EXIT_ERROR)
            candidate.write_bytes(b"changed candidate")
            self.assertEqual(run(json.dumps(report)).returncode, policy.EXIT_ERROR)

class UnsupportedFailTests(unittest.TestCase):
    """FAIL needs a counterexample; missing or unverified evidence is UNKNOWN, not FAIL."""

    def test_fail_without_counterexample_becomes_unknown(self):
        report = passing_report()
        report["audit"]["checks"]["G03"]["status"] = "FAIL"
        result = policy.decision(report, "default", DIGEST)
        self.assertEqual(result["checks"]["G03"], "UNKNOWN")
        self.assertEqual(result["structural_decision"], "CONDITIONAL")
        self.assertIn("Unsupported FAIL downgraded to UNKNOWN: G03", result["blockers"])

    def test_closed_or_low_risk_does_not_support_a_fail(self):
        for severity, status in (("HIGH", "CLOSED"), ("MEDIUM", "OPEN")):
            report = passing_report()
            fail_check(report, "G03")
            report["risks"]["R-FAIL"].update(severity=severity, status=status)
            with self.subTest(severity=severity, status=status):
                self.assertEqual(policy.decision(report, "default", DIGEST)["checks"]["G03"], "UNKNOWN")

    def test_open_high_risk_or_contradiction_keeps_the_fail(self):
        report = passing_report()
        fail_check(report, "G03")
        self.assertEqual(policy.decision(report, "default", DIGEST)["structural_decision"], "REJECT")
        report = passing_report()
        report["audit"]["checks"]["G01"]["status"] = "FAIL"
        evidence_id = report["audit"]["checks"]["G01"]["evidence"][0]
        report["evidence"][evidence_id]["class"] = "CONTRADICTED"
        self.assertEqual(policy.decision(report, "default", DIGEST)["checks"]["G01"], "FAIL")

    def test_high_risk_on_inferred_evidence_alone_is_unknown(self):
        for evidence_class in ("INFERRED", "UNKNOWN"):
            report = passing_report()
            fail_check(report, "G03")
            source = "analysis" if evidence_class == "INFERRED" else "unavailable"
            for evidence_id in report["audit"]["checks"]["G03"]["evidence"]:
                report["evidence"][evidence_id].update({"class": evidence_class, "source_type": source})
                report["evidence"][evidence_id].pop("outcome", None)
            with self.subTest(evidence_class=evidence_class):
                result = policy.decision(report, "default", DIGEST)
                self.assertEqual(result["checks"]["G03"], "UNKNOWN")
                self.assertIn("Unsupported FAIL downgraded to UNKNOWN: G03", result["blockers"])

    def test_g10_fail_needs_a_critical_or_blocker_risk(self):
        report = passing_report()
        report["risks"]["R-HIGH"] = dict(severity="HIGH", status="OPEN", description="Unverified rollback")
        report["audit"]["checks"]["G10"].update(status="FAIL", risks=["R-HIGH"])
        self.assertEqual(policy.decision(report, "default", DIGEST)["checks"]["G10"], "UNKNOWN")
        report["risks"]["R-HIGH"]["severity"] = "CRITICAL"
        self.assertEqual(policy.decision(report, "default", DIGEST)["checks"]["G10"], "FAIL")

    def test_unknown_risk_reference_is_an_error(self):
        report = passing_report()
        report["audit"]["checks"]["G03"].update(status="FAIL", risks=["R-NONE"])
        with self.assertRaisesRegex(ValueError, "risk IDs"):
            policy.decision(report, "default", DIGEST)
        report = passing_report()
        report["audit"]["checks"]["G01"].update(status="FAIL", risks=["R-NONE"])
        report["evidence"][report["audit"]["checks"]["G01"]["evidence"][0]]["class"] = "CONTRADICTED"
        with self.assertRaisesRegex(ValueError, "risk IDs"):
            policy.decision(report, "default", DIGEST)


class PluginNamespaceTests(unittest.TestCase):
    """Plugin installs prefix agent names with infra-team:; reports may record either form."""

    def test_namespaced_roles_match_the_route(self):
        report = passing_report()
        report["design_runs"] = {f"infra-team:{role}": run for role, run in report["design_runs"].items()}
        report["audit"]["role"] = f"infra-team:{policy.AUDITOR}"
        result = policy.decision(report, "default", DIGEST)
        self.assertEqual(result["structural_decision"], "APPROVE")

    def test_duplicate_role_under_both_names_is_rejected(self):
        report = passing_report()
        role, run = next(iter(report["design_runs"].items()))
        report["design_runs"][f"infra-team:{role}"] = run + "-other"
        with self.assertRaisesRegex(ValueError, "Duplicate reviewer role"):
            policy.decision(report, "default", DIGEST)


class SelfAttestedCapTests(unittest.TestCase):
    """A schema 1 report is written by the session it judges, so it must never approve."""

    def test_forged_perfect_legacy_report_cannot_approve(self):
        report = passing_report()
        report["audit"]["run_id"] = "anything-different"
        result = policy.decision(report, "default", DIGEST, permit_legacy=True)
        self.assertEqual(result["structural_decision"], "APPROVE")
        self.assertEqual(result["decision"], "CONDITIONAL")
        self.assertEqual(result["run_provenance"], "self_attested")
        self.assertFalse(result["approval_eligible"])
        self.assertIn(policy.SELF_ATTESTED_BLOCKER, result["blockers"])

    def test_legacy_reject_is_not_softened(self):
        report = passing_report()
        fail_check(report, "G01")
        self.assertEqual(policy.decision(report, "default", DIGEST)["decision"], "REJECT")

    def test_markdown_states_provenance(self):
        result = policy.decision(passing_report(), "default", DIGEST)
        self.assertIn("self-attested", policy.render_actions(result))

    def test_cli_handles_korean_output_without_utf8_mode(self):
        import os
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        report = passing_report()
        report["reported_decision"] = "CONDITIONAL"
        report["audit"]["checks"]["G01"]["status"] = "UNKNOWN"
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "policy.py"), "check", "-", "--legacy",
                                 "--profile", "default", "--format", "markdown"],
                                input=json.dumps(report, ensure_ascii=False).encode("utf-8"),
                                capture_output=True, env=env, check=False)
        self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", "replace"))
        self.assertIn("CONDITIONAL", result.stdout.decode("utf-8"))



class LeanFlowTests(unittest.TestCase):
    """assemble builds, saves and checks a report from the reviewer's and two auditors' own files."""

    def test_lean_references_match_policy_and_cover_routes(self):
        references = ROOT / "skills" / "infra-team" / "references"
        reviewer = (references / "lean-reviewer.md").read_text(encoding="utf-8")
        auditor = (references / "lean-auditor.md").read_text(encoding="utf-8")
        challenger = (references / "lean-challenger.md").read_text(encoding="utf-8")
        self.assertEqual(reviewer, policy.lean_reviewer_text())
        self.assertEqual(auditor, policy.lean_auditor_text())
        self.assertEqual(challenger, policy.lean_challenger_text())
        for name in (*policy.MODES, *policy.PROFILE_NAMES, *policy.ROLE_LENS):
            self.assertIn(f"| {name} |" if name not in policy.ROLE_LENS else f"- {name}:", reviewer)
        for gate in [f"G{i:02d}" for i in range(1, 11)]:
            self.assertIn(f"- {gate}:", auditor)
            self.assertIn(f"- {gate}:", challenger)
        for text in (auditor, challenger):
            self.assertIn(policy.ABSENCE_RULE, text)

    def test_skill_flow_needs_no_brief_call_or_shell_variables(self):
        skill = (ROOT / "skills" / "infra-team" / "SKILL.md").read_text(encoding="utf-8")
        for reference in ("lean-reviewer.md", "lean-auditor.md", "lean-challenger.md"):
            self.assertIn(f"references/{reference}", skill)
        self.assertIn("no shell variables", skill)
        self.assertIn("run in parallel", skill)
        self.assertIn("--audit <scratch>/audit.json --audit-b <scratch>/audit-b.json", skill)
        self.assertNotIn("cross-audit", skill)

    def files(self, report):
        """The reviewer's and both auditors' files for a report whose evidence the auditors gathered themselves.

        Auditor B agrees with auditor A on every gate and profile check, with its own B-prefixed records.
        """
        report = json.loads(json.dumps(report))
        classes = report["audit"].get("evidence_classes") or {}
        evidence = {i: {**item, "class": classes.get(i, item["class"])} for i, item in report["evidence"].items()}
        review = {"findings": "Lens findings.", "persistent_data": report["persistent_data"], "evidence": {},
                  "risks": {}}
        audit = {"persistent_data": report["persistent_data"], "critical_claims": report["critical_claims"],
                 "evidence": evidence, "risks": report.get("risks", {}),
                 "checks": report["audit"]["checks"], "score": report["audit"].get("score")}
        claims = set(report["critical_claims"])
        challenge = {
            "persistent_data": report["persistent_data"],
            "evidence": {f"B{i}": {**item, "checks": [c for c in item["checks"] if c not in claims]}
                         for i, item in evidence.items() if set(item["checks"]) - claims},
            "risks": {f"B{i}": dict(item) for i, item in report.get("risks", {}).items()},
            "checks": {c: {**entry, "evidence": [f"B{i}" for i in entry.get("evidence", [])],
                           "risks": [f"B{i}" for i in entry.get("risks", [])]}
                       for c, entry in report["audit"]["checks"].items() if c not in claims},
        }
        return review, audit, challenge

    def run_assemble(self, directory, review, audit, challenge, mode="review", **files):
        return policy.assemble(review, audit, challenge, mode, "quick", "default", [], ("rev-1", "aud-1", "aud-2"),
                               Path(directory) / "report.json", **files)

    def candidate(self, directory):
        path = Path(directory) / "candidate.md"
        path.write_bytes(CANDIDATE)
        return path

    def test_assemble_saves_a_checked_lens_report(self):
        report = passing_report()
        with tempfile.TemporaryDirectory() as directory:
            result, saved, _ = self.run_assemble(directory, *self.files(report), mode=report["mode"],
                                                 candidate=self.candidate(directory))
            written = json.loads(saved.read_text(encoding="utf-8"))
        self.assertEqual(written["coverage"], "lenses")
        self.assertEqual(written["design_runs"], {"infra-principal-architect": "rev-1"})
        self.assertEqual(written["second_audit"]["run_id"], "aud-2")
        self.assertEqual(written["reported_decision"], result["decision"])
        self.assertEqual(policy.decision(written, "default", DIGEST)["decision"], result["decision"])
        self.assertEqual(written["review"]["findings"], "Lens findings.")
        self.assertEqual(result["checks"]["G01"], "PASS")
        self.assertEqual(written["agreement"]["single_attested_pass"], ["C01"])

    def test_a_pass_needs_both_auditors(self):
        review, audit, challenge = self.files(passing_report())
        challenge["checks"]["G01"]["status"] = "UNKNOWN"
        challenge["checks"]["G02"]["evidence"] = []
        challenge["checks"].pop("G04")
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.run_assemble(directory, review, audit, challenge, candidate=self.candidate(directory))
        self.assertEqual([result["checks"][c] for c in ("G01", "G02", "G04", "G05")],
                         ["UNKNOWN", "UNKNOWN", "UNKNOWN", "PASS"])
        self.assertTrue(any(n.startswith("G01: auditors disagree") for n in result["normalized"]))

    def test_a_risk_only_fail_or_counterevidence_needs_a_second_witness(self):
        review, audit, challenge = self.files(passing_report())
        audit["risks"]["AR01"] = {"severity": "HIGH", "status": "OPEN", "description": "Shown failure path."}
        audit["checks"]["G05"].update(status="FAIL", risks=["AR01"])
        with tempfile.TemporaryDirectory() as directory:
            candidate = self.candidate(directory)
            run = lambda *files: policy.assemble(*json.loads(json.dumps(files)), "review", "quick", "default", [],
                                                 ("r", "a", "b"), None, candidate=candidate)
            one, _, _ = run(review, audit, challenge)
            challenge["risks"]["BR01"] = {"severity": "HIGH", "status": "OPEN", "description": "Same path."}
            challenge["checks"]["G05"].update(status="FAIL", risks=["BR01"])
            both, _, _ = run(review, audit, challenge)
            review, audit, challenge = self.files(passing_report())
            challenge["evidence"]["BE05"]["class"] = "CONTRADICTED"
            challenge["checks"]["G05"]["status"] = "FAIL"
            single, report, _ = run(review, audit, challenge)
            review["risks"]["R90"] = {"severity": "CRITICAL", "status": "OPEN", "description": "x", "checks": ["G05"]}
            witnessed, _, _ = run(review, audit, challenge)
        self.assertEqual(one["checks"]["G05"], "UNKNOWN")
        self.assertEqual(both["checks"]["G05"], "FAIL")
        self.assertEqual(single["checks"]["G05"], "UNKNOWN")
        held = report["evidence"]["BE05-held"]
        self.assertEqual((held["class"], held["auditor_class"], held["checks"]), ("UNKNOWN", "CONTRADICTED", ["G05"]))
        self.assertNotIn("BE05", report["evidence"])
        self.assertEqual(policy.decision(report, "default", DIGEST)["checks"]["G05"], "UNKNOWN")
        self.assertEqual(witnessed["checks"]["G05"], "FAIL")

    def test_a_critical_risk_needs_another_agent_on_the_same_check(self):
        severe = {"severity": "CRITICAL", "status": "OPEN", "description": "Shown data loss.", "checks": ["G03"]}
        cases = {
            "alone": {},
            "same check": {"BR01": dict(severe, severity="BLOCKER")},
            "other check": {"BR01": dict(severe, checks=["G02"])},
        }
        results = {}
        with tempfile.TemporaryDirectory() as directory:
            candidate = self.candidate(directory)
            for name, extra in cases.items():
                review, audit, challenge = self.files(passing_report())
                review["risks"]["R90"] = dict(severe)
                challenge["risks"].update(extra)
                results[name], report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default",
                                                           [], ("r", "a", "b"), None, candidate=candidate)
            review, audit, challenge = self.files(passing_report())
            review["risks"]["R90"] = dict(severe)
            audit["risks"]["AR01"] = {"severity": "HIGH", "status": "OPEN", "description": "Shown."}
            audit["checks"]["G03"].update(status="FAIL", risks=["AR01"])
            failed, report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                                ("r", "a", "b"), None, candidate=candidate)
        self.assertNotEqual(results["alone"]["checks"]["G10"], "FAIL")
        self.assertIn("R90: the CRITICAL risk of the reviewer was reached by no other agent, counted as HIGH",
                      results["alone"]["normalized"])
        self.assertEqual(results["same check"]["checks"]["G10"], "FAIL")
        self.assertNotEqual(results["other check"]["checks"]["G10"], "FAIL")
        self.assertEqual(failed["checks"]["G10"], "FAIL")
        self.assertEqual(report["agreement"]["severe_risks"], ["R90"])

    def test_a_severe_risk_needs_a_specific_known_check(self):
        severe = {"severity": "CRITICAL", "status": "OPEN", "description": "Shown outage."}
        with tempfile.TemporaryDirectory() as directory:
            candidate = self.candidate(directory)
            for checks in ([], ["G10"], ["bogus"], [["G03"]]):
                with self.subTest(checks=checks):
                    review, audit, challenge = self.files(passing_report())
                    review["risks"]["R90"] = dict(severe, checks=checks)
                    challenge["risks"]["BR01"] = dict(severe, checks=checks)
                    result, report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                                        ("r", "a", "b"), None, candidate=candidate)
                    self.assertNotEqual(result["checks"]["G10"], "FAIL")
                    self.assertEqual(report["agreement"]["severe_risks"], [])

    def test_the_reviewers_own_evidence_and_rulings_never_corroborate(self):
        review, audit, challenge = self.files(passing_report())
        review["evidence"] = {"X": {"class": "CONTRADICTED", "checks": ["G03"]}}
        review["checks"] = {"G03": {"status": "FAIL"}}
        challenge["risks"]["BR09"] = {"severity": "CRITICAL", "status": "OPEN", "description": "x", "checks": ["G03"]}
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                           ("r", "a", "b"), None, candidate=self.candidate(directory))
        self.assertNotEqual(result["checks"]["G10"], "FAIL")

    def test_containers_that_are_not_objects_are_noted(self):
        review, audit, challenge = self.files(passing_report())
        audit["evidence"], challenge["risks"] = [1], [1]
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                           ("r", "a", "b"), None, candidate=self.candidate(directory))
        self.assertIn("auditor A: evidence is not an object, ignored", result["normalized"])
        self.assertIn("auditor B: risks is not an object, ignored", result["normalized"])

    def test_renamed_ids_never_overwrite_another_record(self):
        review, audit, challenge = self.files(passing_report())
        first = challenge["evidence"].pop("BE01")
        challenge["evidence"]["E01"] = first
        challenge["evidence"]["BE01"] = {**first, "observation": "B's own record"}
        challenge["checks"]["G01"]["evidence"] = ["E01", "BE01"]
        review["risks"] = {"R1": {"severity": "LOW", "status": "OPEN", "description": "d"},
                           "BR1": {"severity": "LOW", "status": "OPEN", "description": "e"}}
        challenge["risks"] = {"R1": {"severity": "LOW", "status": "OPEN", "description": "f"}}
        with tempfile.TemporaryDirectory() as directory:
            _, report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                           ("r", "a", "b"), None, candidate=self.candidate(directory))
        self.assertEqual(report["evidence"]["BE01"]["observation"], "B's own record")
        self.assertIn("BBE01", report["evidence"])
        self.assertEqual(sorted(report["second_audit"]["checks"]["G01"]["evidence"]), ["BBE01", "BE01"])
        self.assertEqual({i: r["description"] for i, r in report["risks"].items()},
                         {"R1": "d", "BR1": "e", "BBR1": "f"})

    def test_assemble_leaves_its_inputs_unchanged_and_reports_disagreement(self):
        review, audit, challenge = self.files(passing_report())
        review["risks"]["R90"] = {"severity": "CRITICAL", "status": "OPEN", "description": "x", "checks": ["G03"]}
        challenge["checks"]["G01"]["status"] = "FAIL"
        challenge["evidence"]["BE05"]["class"] = "CONTRADICTED"
        audit["persistent_data"] = challenge["persistent_data"] = review["persistent_data"] = 1
        before = json.dumps([review, audit, challenge], sort_keys=True)
        with tempfile.TemporaryDirectory() as directory:
            _, report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                           ("r", "a", "b"), None, candidate=self.candidate(directory))
        self.assertEqual(json.dumps([review, audit, challenge], sort_keys=True), before)
        self.assertEqual(report["agreement"]["disagreements"], ["G01"])
        self.assertEqual(report["agreement"]["held_counterevidence"], ["G05"])
        self.assertIsNone(report["persistent_data"])

    def test_run_ids_must_differ(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "three distinct"):
            policy.assemble(*self.files(passing_report()), "review", "quick", "default", [], ("r", "a", "a"),
                            None, candidate=self.candidate(directory))

    def test_colliding_auditor_b_ids_are_renamed(self):
        review, audit, challenge = self.files(passing_report())
        challenge["evidence"] = {"E01": challenge["evidence"].pop("BE01")}
        challenge["checks"]["G01"]["evidence"] = ["E01"]
        with tempfile.TemporaryDirectory() as directory:
            result, report, _ = policy.assemble(review, audit, challenge, "review", "quick", "default", [],
                                                ("r", "a", "b"), None, candidate=self.candidate(directory))
        self.assertIn("BE01", report["evidence"])
        self.assertEqual(result["checks"]["G01"], "PASS")

    def test_overlapping_reviewer_and_auditor_risk_ids_are_an_error(self):
        review, audit, challenge = self.files(passing_report())
        audit["risks"] = {"R01": {"severity": "LOW", "status": "OPEN", "description": "a"}}
        review["risks"] = {"R01": {"severity": "LOW", "status": "OPEN", "description": "b"}}
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "overlap"):
            self.run_assemble(directory, review, audit, challenge, candidate=self.candidate(directory))

    def test_written_design_is_copied_hashed_and_never_overwritten(self):
        review, audit, challenge = self.files(passing_report())
        copy = lambda: json.loads(json.dumps([review, audit, challenge]))
        with tempfile.TemporaryDirectory() as directory:
            save = Path(directory) / "docs" / "infra" / "report.json"
            args = ("plan", "quick", "default", [], ("rev-1", "aud-1", "aud-2"), save)
            _, saved, candidate = policy.assemble(*copy(), *args, design=b"# Draft\n")
            self.assertEqual(candidate, save.parent / "report-candidate.md")
            written = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(written["snapshot"], policy.file_digest(candidate))
            policy.assemble(*copy(), *args, design=b"# Draft\n")
            with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
                policy.assemble(*copy(), *args, design=b"# Another draft\n")
            self.assertEqual(candidate.read_text(encoding="utf-8"), "# Draft\n")

    def test_candidate_and_design_are_exclusive(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "exactly one"):
            self.run_assemble(directory, *self.files(passing_report()))

    def test_assemble_repairs_single_source_type(self):
        _, audit, _ = self.files(passing_report())
        record = next(iter(audit["evidence"].values()))
        record.update({"class": "UNKNOWN", "source_type": "inspection"})
        record.pop("outcome", None)
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertEqual(record["source_type"], "unavailable")
        self.assertTrue(any("source_type set to unavailable" in note for note in notes))

    def test_missing_lens_blocks_and_deep_needs_role_runs(self):
        report = passing_report()
        report.update(coverage="lenses", lenses=["principal"],
                      design_runs={"infra-principal-architect": "rev-1"})
        result = policy.decision(report, "default", DIGEST)
        self.assertTrue(any(b.startswith("Incomplete lens coverage") for b in result["blockers"]))
        report["depth"] = "deep"
        with self.assertRaisesRegex(ValueError, "deep review"):
            policy.decision(report, "default", DIGEST)

    def test_empty_files_are_conditional_and_bad_shapes_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            result, saved, _ = self.run_assemble(directory, {}, {"evidence": {}}, {},
                                                 candidate=self.candidate(directory))
            self.assertEqual(result["decision"], "CONDITIONAL")
            self.assertTrue(saved.is_file())
            with self.assertRaises(ValueError):
                self.run_assemble(directory, [], {}, {}, candidate=self.candidate(directory))

    def test_assemble_repairs_citation_bookkeeping(self):
        _, audit, _ = self.files(passing_report())
        first = next(iter(audit["evidence"]))
        audit["evidence"][first]["checks"] = []
        audit["checks"]["G01"]["evidence"] = [first, "E99", first]
        audit["score"] = {"feasibility": {"points": 0, "reason": "r", "evidence": []}}
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertIn(f"{first}: linked to G01", notes)
        self.assertIn("G01: dropped unknown evidence ['E99']", notes)
        self.assertEqual(audit["checks"]["G01"]["evidence"], [first])
        self.assertEqual(audit["score"]["cost"]["points"], 0)

    def test_duplicate_citation_alone_leaves_no_note(self):
        _, audit, _ = self.files(passing_report())
        first = audit["checks"]["G01"]["evidence"][0]
        audit["checks"]["G01"]["evidence"] = [first, first]
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertFalse(any("dropped" in note for note in notes))

    def test_invalid_evidence_check_ids_are_dropped_not_fatal(self):
        # 1.5.5: one record listing an unknown check stopped assemble and cost the main session 8 turns.
        review, audit, challenge = self.files(passing_report())
        cited = audit["checks"]["G01"]["evidence"][0]
        audit["evidence"][cited]["checks"] = ["G01", "network-segmentation"]
        audit["evidence"]["A99"] = {**audit["evidence"][cited], "checks": ["not-a-check"]}
        audit["checks"]["G99"] = {"status": "PASS", "reason": "r", "evidence": []}
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.run_assemble(directory, review, audit, challenge, candidate=self.candidate(directory))
        self.assertEqual(result["checks"]["G01"], "PASS")
        self.assertIn(f"{cited}: dropped unknown checks ['network-segmentation']", result["normalized"])
        self.assertIn("A99: dropped, it applies to no known check", result["normalized"])
        self.assertIn("auditor A: dropped ruling on unknown check G99", result["normalized"])

    def test_unruled_claims_are_kept_without_a_checks_object(self):
        _, audit, _ = self.files(passing_report())
        audit.pop("checks")
        audit["critical_claims"] = ["C05"]
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertEqual(audit["checks"]["C05"]["status"], "UNKNOWN")
        self.assertIn("C05: not ruled, recorded as UNKNOWN", notes)

    def test_save_none_checks_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            result, report, copy = policy.assemble(*self.files(passing_report()), "plan", "quick", "default", [],
                                                   ("r", "a", "b"), None, design=b"# Draft\n")
            self.assertEqual(os.listdir(directory), [])
        self.assertIsNone(copy)
        self.assertEqual(report["snapshot"], hashlib.sha256(b"# Draft\n").hexdigest())

    def test_normalize_accepts_a_string_citation(self):
        _, audit, _ = self.files(passing_report())
        first = next(iter(audit["evidence"]))
        audit["checks"]["G01"]["evidence"] = first
        policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertEqual(audit["checks"]["G01"]["evidence"], [first])

    def test_validation_error_lists_allowed_values(self):
        report = passing_report()
        report["evidence"]["E01"]["checks"] = ["G99"]
        with self.assertRaisesRegex(ValueError, r"E01: checks must be .*G01.*got \['G99'\]"):
            policy.decision(report, "default", DIGEST)

    def test_cli_files_and_bundle_with_crlf_design(self):
        review, audit, challenge = self.files(passing_report())
        script = ROOT / "skills" / "infra-team" / "scripts" / "policy.py"
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            candidate = self.candidate(directory)
            for name, item in (("review", review), ("audit", audit), ("audit-b", challenge)):
                (folder / f"{name}.json").write_text(json.dumps(item), encoding="utf-8")
            base = [sys.executable, "-B", str(script), "assemble", "review", "--depth", "quick",
                    "--reviewer-run", "r", "--audit-run", "a", "--audit-b-run", "b"]
            first = subprocess.run(base + ["--candidate", str(candidate), "--review", str(folder / "review.json"),
                                           "--audit", str(folder / "audit.json"),
                                           "--audit-b", str(folder / "audit-b.json"),
                                           "--save", str(folder / "report.json")],
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(first.returncode, policy.EXIT_CODES["CONDITIONAL"], first.stderr)
            self.assertIn("Claims passed by auditor A alone: C01", first.stdout)
            self.assertNotIn("Auditors disagree", first.stdout)
            bundle = {"review": review, "audit": audit, "audit_b": challenge, "design_text": "# Draft\r\nline\r\n"}
            second = subprocess.run(base + ["--bundle", "-", "--save", "-"], input=json.dumps(bundle),
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(second.returncode, policy.EXIT_CODES["CONDITIONAL"], second.stderr)
            printed = json.loads(second.stdout.strip().splitlines()[-1])
            self.assertEqual(printed["snapshot"], hashlib.sha256(b"# Draft\nline\n").hexdigest())
            bad = dict(bundle, audit_b=[])
            third = subprocess.run(base + ["--bundle", "-", "--save", "-"], input=json.dumps(bad),
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(third.returncode, policy.EXIT_ERROR)
            self.assertIn("do not read policy.py", third.stderr)
            self.assertEqual(sorted(os.listdir(directory)),
                             ["audit-b.json", "audit.json", "candidate.md", "report.json", "review.json"])
