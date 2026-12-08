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
    """assemble builds, saves and checks a report from the reviewer's and the auditor's own files."""

    def test_lean_references_match_policy_and_cover_routes(self):
        references = ROOT / "skills" / "infra-team" / "references"
        texts = {name: (references / f"lean-{name}.md").read_text(encoding="utf-8")
                 for name in ("principal", "persona", "auditor")}
        self.assertEqual(texts["principal"], policy.lean_principal_text())
        self.assertEqual(texts["persona"], policy.lean_persona_text())
        self.assertEqual(texts["auditor"], policy.lean_auditor_text())
        for gone in ("challenger", "designer", "reviewer", "single"):
            self.assertFalse((references / f"lean-{gone}.md").exists())
        for role in policy.ROLE_LENS:
            if role != "principal":
                self.assertIn(f"| {role} |", texts["persona"])
        for role, checks in policy.PERSONA_CHECKS.items():
            self.assertTrue(set(checks) <= set(policy.GATES))
            self.assertIn(f"| {', '.join(checks)} |", texts["persona"])
        for gate in policy.GATES:
            for name in texts:
                self.assertIn(f"- {gate} (", texts[name])
        for rule in (policy.DESIGN_PASS_RULE, policy.IMPLEMENTATION_RULE, policy.ABSENCE_RULE, policy.DATA_RULE):
            self.assertIn(rule, texts["auditor"])
        for name in ("principal", "persona"):
            for rule in (policy.SELF_PASS_RULE, policy.SELF_FAIL_RULE, policy.SELF_LATER_RULE, policy.DATA_RULE):
                self.assertIn(rule, texts[name])
        self.assertIn(policy.PERSONA_REPLY, texts["persona"])
        self.assertIn("write nothing", texts["persona"])
        self.assertIn('"personas"', texts["principal"])
        self.assertEqual(set(policy.DESIGN_GATES) | set(policy.IMPLEMENTATION_GATES), set(policy.GATES))

    def test_skill_flow_runs_routed_personas_in_parallel_with_an_optional_audit(self):
        skill = (ROOT / "skills" / "infra-team" / "SKILL.md").read_text(encoding="utf-8")
        for reference in ("lean-principal.md", "lean-persona.md", "lean-auditor.md"):
            self.assertIn(f"references/{reference}", skill)
        self.assertIn("no shell variables", skill)
        self.assertIn("one persona agent per routed lens", skill)
        self.assertIn("Never send a persona another persona's reply", skill)
        self.assertIn("selfcheck <mode>", skill)
        self.assertIn("--review <scratch>/review.json --audit <scratch>/audit.json", skill)
        self.assertIn("design-revised.md", skill)
        self.assertIn("[--audit]", skill)
        for mode, (quick, standard, _) in policy.MODES.items():
            self.assertIn(f"| {mode} | {', '.join(quick) or '-'} | {', '.join(standard) or '-'} |", skill)
        for name in policy.PROFILE_NAMES:
            self.assertIn(f"| {name} | {', '.join(policy.profile(name)['reviewers']) or '-'} |", skill)
        for gone in ("audit-b", "cross-audit", "lean-challenger", "lean-designer", "lean-reviewer", "lean-single"):
            self.assertNotIn(gone, skill)

    def files(self, report):
        """The reviewer's and the auditor's files for a report whose evidence the auditor gathered itself."""
        report = json.loads(json.dumps(report))
        classes = report["audit"].get("evidence_classes") or {}
        evidence = {i: {**item, "class": classes.get(i, item["class"])} for i, item in report["evidence"].items()}
        review = {"findings": "Lens findings.", "persistent_data": report["persistent_data"], "evidence": {},
                  "risks": {}}
        audit = {"persistent_data": report["persistent_data"], "critical_claims": report["critical_claims"],
                 "evidence": evidence, "risks": report.get("risks", {}),
                 "checks": report["audit"]["checks"], "score": report["audit"].get("score")}
        return review, audit

    def assemble(self, review, audit, directory=None, save=None, mode="review", **files):
        if directory is not None and "candidate" not in files and "design" not in files:
            files["candidate"] = self.candidate(directory)
        return policy.assemble(review, audit, mode, "quick", "default", [], ("rev-1", "aud-1"), save, **files)

    def candidate(self, directory):
        path = Path(directory) / "candidate.md"
        path.write_bytes(CANDIDATE)
        return path

    def test_assemble_saves_a_checked_lens_report_with_stages(self):
        report = passing_report()
        with tempfile.TemporaryDirectory() as directory:
            result, saved, _ = self.assemble(*self.files(report), directory, Path(directory) / "report.json")
            written = json.loads(saved.read_text(encoding="utf-8"))
        self.assertEqual(written["coverage"], "lenses")
        self.assertEqual(written["design_runs"], {"infra-principal-architect": "rev-1"})
        self.assertEqual(written["reported_decision"], result["decision"])
        self.assertEqual(policy.decision(written, "default", DIGEST)["decision"], result["decision"])
        self.assertEqual(written["review"]["findings"], "Lens findings.")
        self.assertEqual(written["stages"]["design"][:6], list(policy.DESIGN_GATES))
        self.assertIn("C01", written["stages"]["implementation"])
        self.assertIn("G03", written["stages"]["implementation"])
        self.assertEqual(result["checks"]["G02"], "PASS")

    def test_reviewer_severe_risk_counts_only_when_the_auditor_reaches_its_check(self):
        severe = {"severity": "CRITICAL", "status": "OPEN", "description": "Shown data loss.", "checks": ["G03"]}
        results = {}
        with tempfile.TemporaryDirectory() as directory:
            for name, change in {
                "alone": lambda review, audit: None,
                "auditor risk": lambda review, audit: audit["risks"].update(
                    AR01=dict(severe, severity="BLOCKER")),
                "auditor fail": lambda review, audit: (audit["risks"].update(
                    AR01={"severity": "HIGH", "status": "OPEN", "description": "Shown."}),
                    audit["checks"]["G03"].update(status="FAIL", risks=["AR01"])),
                "other check": lambda review, audit: audit["risks"].update(AR01=dict(severe, checks=["G02"])),
            }.items():
                review, audit = self.files(passing_report())
                review["risks"]["R90"] = dict(severe)
                change(review, audit)
                results[name] = self.assemble(review, audit, directory)
        self.assertNotEqual(results["alone"][0]["checks"]["G10"], "FAIL")
        self.assertIn("R90: the CRITICAL risk of the reviewer was not reached by the auditor, counted as HIGH",
                      results["alone"][0]["normalized"])
        for name in ("auditor risk", "auditor fail"):
            self.assertEqual(results[name][0]["checks"]["G10"], "FAIL", name)
            self.assertEqual(results[name][1]["cross_check"]["reviewer_severe_confirmed"], ["R90"])
        self.assertEqual(results["other check"][0]["checks"]["G10"], "FAIL")  # the auditor's own G02 risk stands
        self.assertEqual(results["other check"][1]["cross_check"]["reviewer_severe_confirmed"], [])

    def test_a_severe_risk_needs_a_specific_known_check(self):
        severe = {"severity": "CRITICAL", "status": "OPEN", "description": "Shown outage."}
        with tempfile.TemporaryDirectory() as directory:
            for checks in ([], ["G10"], ["bogus"], [["G03"]]):
                with self.subTest(checks=checks):
                    review, audit = self.files(passing_report())
                    review["risks"]["R90"] = dict(severe, checks=checks)
                    audit["risks"]["AR90"] = dict(severe, checks=checks)
                    result, report, _ = self.assemble(review, audit, directory)
                    self.assertNotEqual(result["checks"]["G10"], "FAIL")
                    self.assertEqual(report["risks"]["AR90"]["downgraded_from"], "CRITICAL")

    def test_the_auditors_counterevidence_fails_the_check(self):
        review, audit = self.files(passing_report())
        audit["evidence"]["E05"]["class"] = "CONTRADICTED"
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.assemble(review, audit, directory)
        self.assertEqual(result["checks"]["G05"], "FAIL")
        self.assertEqual(result["decision"], "REJECT")

    def test_the_reviewers_own_evidence_and_rulings_never_decide(self):
        review, audit = self.files(passing_report())
        review["evidence"] = {"X": {"class": "CONTRADICTED", "checks": ["G03"]}}
        review["checks"] = {"G03": {"status": "FAIL"}}
        review["risks"]["R09"] = {"severity": "CRITICAL", "status": "OPEN", "description": "x", "checks": ["G03"]}
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.assemble(review, audit, directory)
        self.assertNotEqual(result["checks"]["G03"], "FAIL")
        self.assertNotEqual(result["checks"]["G10"], "FAIL")

    def test_run_ids_must_differ(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "distinct run IDs"):
            policy.assemble(*self.files(passing_report()), "plan", "quick", "default", [], ("r", "a"), None,
                            design=b"# Draft\n", designer_run="r")

    def test_overlapping_reviewer_and_auditor_risk_ids_are_an_error(self):
        review, audit = self.files(passing_report())
        audit["risks"] = {"R01": {"severity": "LOW", "status": "OPEN", "description": "a"}}
        review["risks"] = {"R01": {"severity": "LOW", "status": "OPEN", "description": "b"}}
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "overlap"):
            self.assemble(review, audit, directory)

    def test_written_design_is_copied_hashed_and_never_overwritten(self):
        review, audit = self.files(passing_report())
        with tempfile.TemporaryDirectory() as directory:
            save = Path(directory) / "docs" / "infra" / "report.json"
            args = ("plan", "quick", "default", [], ("rev-1", "aud-1"), save)
            _, saved, candidate = policy.assemble(review, audit, *args, design=b"# Draft\n", designer_run="des-1")
            self.assertEqual(candidate, save.parent / "report-candidate.md")
            written = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(written["snapshot"], policy.file_digest(candidate))
            self.assertEqual(written["designer_run"], "des-1")
            policy.assemble(review, audit, *args, design=b"# Draft\n")
            with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
                policy.assemble(review, audit, *args, design=b"# Another draft\n")
            self.assertEqual(candidate.read_text(encoding="utf-8"), "# Draft\n")

    def test_candidate_and_design_are_exclusive(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.assemble(*self.files(passing_report()))

    def test_assemble_leaves_its_inputs_unchanged(self):
        review, audit = self.files(passing_report())
        review["risks"]["R90"] = {"severity": "CRITICAL", "status": "OPEN", "description": "x", "checks": ["G03"]}
        audit["persistent_data"] = review["persistent_data"] = 1
        before = json.dumps([review, audit], sort_keys=True)
        with tempfile.TemporaryDirectory() as directory:
            _, report, _ = self.assemble(review, audit, directory)
        self.assertEqual(json.dumps([review, audit], sort_keys=True), before)
        self.assertIsNone(report["persistent_data"])

    def test_containers_that_are_not_objects_are_noted(self):
        review, audit = self.files(passing_report())
        audit["evidence"], review["risks"] = [1], [1]
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.assemble(review, audit, directory)
        self.assertIn("auditor: evidence is not an object, ignored", result["normalized"])
        self.assertIn("reviewer: risks is not an object, ignored", result["normalized"])

    def test_assemble_repairs_single_source_type(self):
        _, audit = self.files(passing_report())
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
            result, report, _ = self.assemble({}, {"evidence": {}}, directory)
            self.assertEqual(result["decision"], "CONDITIONAL")
            with self.assertRaises(ValueError):
                self.assemble([], {}, directory)

    def test_assemble_repairs_citation_bookkeeping(self):
        _, audit = self.files(passing_report())
        first = next(iter(audit["evidence"]))
        audit["evidence"][first]["checks"] = []
        audit["checks"]["G01"]["evidence"] = [first, "E99", first]
        audit["score"] = {"feasibility": {"points": 0, "reason": "r", "evidence": []}}
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertIn(f"{first}: linked to G01", notes)
        self.assertIn("G01: dropped unknown evidence ['E99']", notes)
        self.assertEqual(audit["checks"]["G01"]["evidence"], [first])
        self.assertEqual(audit["score"]["cost"]["points"], 0)

    def test_invalid_evidence_check_ids_are_dropped_not_fatal(self):
        review, audit = self.files(passing_report())
        cited = audit["checks"]["G01"]["evidence"][0]
        audit["evidence"][cited]["checks"] = ["G01", "network-segmentation"]
        audit["evidence"]["A99"] = {**audit["evidence"][cited], "checks": ["not-a-check"]}
        audit["checks"]["G99"] = {"status": "PASS", "reason": "r", "evidence": []}
        with tempfile.TemporaryDirectory() as directory:
            result, _, _ = self.assemble(review, audit, directory)
        self.assertEqual(result["checks"]["G01"], "PASS")
        self.assertIn(f"{cited}: dropped unknown checks ['network-segmentation']", result["normalized"])
        self.assertIn("A99: dropped, it applies to no known check", result["normalized"])
        self.assertIn("auditor: dropped ruling on unknown check G99", result["normalized"])

    def test_unruled_claims_are_kept_without_a_checks_object(self):
        _, audit = self.files(passing_report())
        audit.pop("checks")
        audit["critical_claims"] = ["C05"]
        notes = policy.normalize_audit(audit, audit["risks"], policy.GATES)
        self.assertEqual(audit["checks"]["C05"]["status"], "UNKNOWN")
        self.assertIn("C05: not ruled, recorded as UNKNOWN", notes)

    def test_save_none_checks_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            result, report, copy = policy.assemble(*self.files(passing_report()), "plan", "quick", "default", [],
                                                   ("r", "a"), None, design=b"# Draft\n")
            self.assertEqual(os.listdir(directory), [])
        self.assertIsNone(copy)
        self.assertEqual(report["snapshot"], hashlib.sha256(b"# Draft\n").hexdigest())

    def test_validation_error_lists_allowed_values(self):
        report = passing_report()
        report["evidence"]["E01"]["checks"] = ["G99"]
        with self.assertRaisesRegex(ValueError, r"E01: checks must be .*G01.*got \['G99'\]"):
            policy.decision(report, "default", DIGEST)

    def test_output_leads_with_findings_and_separates_implementation_checks(self):
        review, audit = self.files(passing_report())
        review["findings"] = "Move backups off the data disk first."
        audit["checks"]["G04"]["status"] = "UNKNOWN"
        audit["checks"]["G03"]["status"] = "UNKNOWN"
        with tempfile.TemporaryDirectory() as directory:
            result, report, _ = self.assemble(review, audit, directory)
        text = policy.render_lean(result, report)
        lines = text.splitlines()
        self.assertTrue(lines[0].startswith("**CONDITIONAL**"))
        self.assertLess(text.index("Move backups"), text.index("Design checks:"))
        self.assertIn("Design checks: 5/6 PASS, 0 FAIL, 1 open", text)
        self.assertIn("Open design checks (1):", text)
        self.assertIn("Verify at implementation (not design gaps): G03", text)
        self.assertNotIn("- G03:", text)

    def test_output_separates_failed_design_and_implementation_checks(self):
        review, audit = self.files(passing_report())
        for eid, check in (("E04", "G04"), ("E11", "C01")):
            audit["evidence"][eid]["class"] = "CONTRADICTED"
            audit["checks"][check]["status"] = "FAIL"
        with tempfile.TemporaryDirectory() as directory:
            result, report, _ = self.assemble(review, audit, directory)
        text = policy.render_lean(result, report)
        self.assertIn("Design checks: 5/6 PASS, 1 FAIL, 0 open", text)
        self.assertIn("Failed design checks (1):", text)
        self.assertIn("Implementation checks the design already fails (2):", text)
        self.assertIn("- G07: critical claims C01 failed", text)
        self.assertNotIn("resolved the check differently", text)

    def self_review(self):
        checks = {gate: {"status": "PASS", "reason": "specified", "where": "design.md:1"} for gate in policy.DESIGN_GATES}
        checks.update({gate: {"status": "UNKNOWN", "reason": "needs a test"} for gate in policy.IMPLEMENTATION_GATES})
        return {"personas": ["platform"], "findings": "Pin the uploader version.", "persistent_data": False,
                "risks": {}, "checks": checks}

    def test_selfcheck_records_which_routed_personas_replied(self):
        review = {**self.self_review(), "personas": ["security", "gpu"]}
        report = policy.selfcheck(review, "review", "standard", "kubernetes")
        self.assertEqual(report["lenses"], ["principal", "platform", "network", "security", "reliability"])
        self.assertEqual(report["personas"], ["security"])
        self.assertIn("personas: gpu is not a routed lens, ignored", report["notes"])
        self.assertIn("personas: no reliability persona replied; the principal covered that lens alone",
                      report["notes"])
        self.assertIn("Personas: 1/4 replied (security)", policy.render_self(report))

    def test_selfcheck_is_capped_and_labelled(self):
        report = policy.selfcheck(self.self_review(), "review", "quick", "default", design=b"# D\n")
        self.assertEqual(report["decision"], "CONDITIONAL")
        self.assertEqual(report["label"], policy.SELF_LABEL)
        self.assertEqual(report["notes"], [])
        self.assertEqual(report["design_sha256"], hashlib.sha256(b"# D\n").hexdigest())
        self.assertEqual(report["coverage"], "lenses")
        text = policy.render_self(report)
        self.assertTrue(text.startswith("**CONDITIONAL** (self-review; not independently audited"))
        self.assertIn("Design checks: 6/6 PASS, 0 FAIL, 0 open", text)
        self.assertIn("Verify at implementation (not design gaps): G01, G03, G07, G08", text)

    def test_selfcheck_downgrades_unsupported_rulings(self):
        review = self.self_review()
        review["checks"]["G01"] = {"status": "PASS", "reason": "version", "where": "design.md:2"}
        review["checks"]["G04"] = {"status": "FAIL", "reason": "no rollback"}
        review["checks"]["G05"] = {"status": "PASS", "reason": "HA"}
        del review["checks"]["G09"]
        report = policy.selfcheck(review, "review", "quick", "default")
        self.assertEqual({c: report["checks"][c] for c in ("G01", "G04", "G05", "G09")},
                         dict.fromkeys(("G01", "G04", "G05", "G09"), "UNKNOWN"))
        self.assertEqual(report["decision"], "CONDITIONAL")
        self.assertEqual(len(report["notes"]), 4)

    def test_selfcheck_rejects_on_a_supported_failure(self):
        review = self.self_review()
        review["risks"] = {"R01": {"severity": "CRITICAL", "status": "OPEN", "description": "backups on the data disk",
                                   "checks": ["G03"]},
                           "R02": {"severity": "BLOCKER", "status": "OPEN", "description": "vague", "checks": ["G10"]}}
        review["checks"]["G03"] = {"status": "FAIL", "reason": "same disk"}
        report = policy.selfcheck(review, "review", "quick", "default")
        self.assertEqual(report["decision"], "REJECT")
        self.assertEqual(report["checks"]["G03"], "FAIL")
        self.assertEqual(report["checks"]["G10"], "FAIL")
        self.assertEqual(report["risks"]["R02"]["severity"], "HIGH")
        self.assertIn("open CRITICAL R01", report["reasons"]["G10"])
        text = policy.render_self(report)
        self.assertIn("Failed design checks (1):", text)
        self.assertIn("Implementation checks the design already fails (1):", text)

    def test_selfcheck_cli_saves_and_prints(self):
        script = ROOT / "skills" / "infra-team" / "scripts" / "policy.py"
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "review.json").write_text(json.dumps(self.self_review()), encoding="utf-8")
            (folder / "design.md").write_bytes(b"# D\r\n")
            done = subprocess.run([sys.executable, "-B", str(script), "selfcheck", "plan", "--profile", "kubernetes",
                                   "--input", str(folder / "review.json"), "--design", str(folder / "design.md"),
                                   "--save", str(folder / "report.json")],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, policy.EXIT_CODES["CONDITIONAL"], done.stderr)
            saved = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["design_sha256"], hashlib.sha256(b"# D\n").hexdigest())
        self.assertIn("platform", saved["lenses"])
        self.assertIn("P-K8S-01", saved["checks"])

    def test_cli_files_and_bundle_with_crlf_design(self):
        review, audit = self.files(passing_report())
        script = ROOT / "skills" / "infra-team" / "scripts" / "policy.py"
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            candidate = self.candidate(directory)
            for name, item in (("review", review), ("audit", audit)):
                (folder / f"{name}.json").write_text(json.dumps(item), encoding="utf-8")
            base = [sys.executable, "-B", str(script), "assemble", "review", "--depth", "quick",
                    "--reviewer-run", "r", "--audit-run", "a"]
            first = subprocess.run(base + ["--candidate", str(candidate), "--review", str(folder / "review.json"),
                                           "--audit", str(folder / "audit.json"),
                                           "--save", str(folder / "report.json")],
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(first.returncode, policy.EXIT_CODES["CONDITIONAL"], first.stderr)
            self.assertIn("Findings (reviewer):", first.stdout)
            bundle = {"review": review, "audit": audit, "design_text": "# Draft\r\nline\r\n"}
            second = subprocess.run(base + ["--designer-run", "d", "--bundle", "-", "--save", "-"],
                                    input=json.dumps(bundle), capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(second.returncode, policy.EXIT_CODES["CONDITIONAL"], second.stderr)
            printed = json.loads(second.stdout.strip().splitlines()[-1])
            self.assertEqual(printed["snapshot"], hashlib.sha256(b"# Draft\nline\n").hexdigest())
            self.assertEqual(printed["designer_run"], "d")
            bad = dict(bundle, audit=[])
            third = subprocess.run(base + ["--bundle", "-", "--save", "-"], input=json.dumps(bad),
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(third.returncode, policy.EXIT_ERROR)
            self.assertIn("do not read policy.py", third.stderr)
            self.assertEqual(sorted(os.listdir(directory)), ["audit.json", "candidate.md", "report.json", "review.json"])
