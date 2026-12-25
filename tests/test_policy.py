from __future__ import annotations

import hashlib
import json
import re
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
        schema_version=1, routing=policy.ROUTING, profile=profile, mode="review", depth="standard", specialists=[],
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

    def test_the_team_is_sized_by_depth_and_is_the_same_for_every_mode(self):
        core = [policy.agent_name(role) for role in policy.DESIGNERS[1:]]
        for mode in policy.MODES:
            with self.subTest(mode=mode):
                quick, standard, deep = (policy.route(mode, depth, "default") for depth in policy.DEPTHS)
                self.assertEqual((quick["parallel"], quick["after_candidate"]), ([], None))
                self.assertEqual((standard["parallel"], standard["after_candidate"]), (core, None))
                self.assertEqual((deep["parallel"], deep["after_candidate"]), (core, policy.AUDITOR))
        self.assertEqual(policy.route("review", "quick", "default", ["gpu"])["parallel"], ["infra-gpu-architect"])
        # A profile's lens is always covered, but its architect runs only from standard up.
        self.assertIn("gpu", policy.lenses("ai-infrastructure"))
        self.assertEqual(policy.team("quick", "ai-infrastructure"), [])
        self.assertEqual(policy.team("standard", "ai-infrastructure")[-1], "gpu")
        self.assertEqual(policy.lenses("default", ["cost"]), ["principal", *policy.DESIGNERS[1:], "cost"])
        with self.assertRaisesRegex(ValueError, "Unknown extra roles"):
            policy.route("plan", "standard", "default", ["principal"])

    def test_a_report_without_routing_keeps_the_route_it_was_made_with(self):
        legacy = policy.route("review", "quick", "default", (), 1)
        self.assertEqual((legacy["parallel"], legacy["after_candidate"]),
                         (["infra-platform-architect"], policy.AUDITOR))
        self.assertEqual(len(policy.route("compare", "deep", "default", (), 1)["parallel"]), 4)
        self.assertIn("infra-gpu-architect", policy.route("review", "quick", "ai-infrastructure", (), 1)["parallel"])
        report = passing_report()
        del report["routing"]
        # The 1.x review route had no network reviewer at standard, so that run is outside it.
        with self.assertRaisesRegex(ValueError, "outside the selected route"):
            self.validate(report)
        del report["design_runs"]["infra-network-architect"]
        self.assertEqual(self.validate(report)["structural_decision"], "APPROVE")
        with self.assertRaisesRegex(ValueError, "routing must be 1 or 2"):
            self.validate(dict(passing_report(), routing=3))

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

    @staticmethod
    def short_path():
        """The rules of the short path: short.md, and server.md for a product with a server."""
        root = ROOT / "skills" / "infra-team" / "references"
        return "\n".join((root / name).read_text(encoding="utf-8") for name in ("short.md", "server.md"))

    def test_lean_references_match_policy_and_cover_every_lens(self):
        references = ROOT / "skills" / "infra-team" / "references"
        texts = {name: (references / f"lean-{name}.md").read_text(encoding="utf-8")
                 for name in ("principal", "architect", "auditor")}
        self.assertEqual(texts["principal"], policy.lean_principal_text())
        self.assertEqual(texts["architect"], policy.lean_architect_text())
        self.assertEqual(texts["auditor"], policy.lean_auditor_text())
        for gone in ("challenger", "designer", "reviewer", "single", "persona"):
            self.assertFalse((references / f"lean-{gone}.md").exists())
        # What blind judges found missing from one-sentence plans is a rule every architect and the principal read.
        for name in ("principal", "architect"):
            flat = " ".join(texts[name].split())
            self.assertIn("gets that CA into its trust store", flat)
            self.assertIn("or the design says how both start from cold", flat)
            self.assertIn("ends in MISS, OUTAGE or LOSS, not GAP", flat)
        principal = " ".join(texts["principal"].split())
        self.assertIn("how the people and systems that use it connect", principal)
        self.assertIn("which writes a rollback to a backup or snapshot loses", principal)
        # A vague or trial request builds stage 1 on the simplest platform, and later stages stay a path.
        self.assertIn("build stage 1 when the request says it is a test, a first try or a proof of concept", principal)
        self.assertIn("do not assume an existing Kubernetes cluster", principal)
        self.assertIn("a security table (each risk at the stage it builds", principal)
        self.assertIn("a path through an option the document rejected is not listed", principal)
        self.assertIn("never as if the user had given it", principal)
        # 3.0.3: what stage 1 does not have yet is said with the stage that adds it, never as left out on purpose,
        # redundant nodes say how their per-node state is shared, and a finding's open point is a question.
        self.assertIn("never calling it left out on purpose or deliberately excluded", principal)
        self.assertNotIn("what it leaves out on purpose", principal)
        self.assertIn("how state each node keeps is shared or what a switch to the other node allows", principal)
        self.assertIn("write a finding's `open` as a question too", principal)
        self.assertIn("or `asked` when a question already asks it", principal)
        self.assertIn("each question asks one thing in words a newcomer knows", principal)
        for rule in ("a healthcheck for each service a build step checks", "never the database superuser's secret",
                     "an init script that creates each account and secret the security section names",
                     "each row named after the event in plain words, never after a check's name",
                     "each alert with what sends it", "where the backup key is kept off the host",
                     "an index on every foreign key and on the column a retention job deletes by",
                     "the trigger to move on lies above the scale the design assumes",
                     "an application section right after the summary that designs the application itself",
                     "never add a feature it does not "
                     "state", "are not features and stay", "stage 1 is static hosting with no server",
                     "the document is the application design in full followed by one short section",
                     "a restart policy and a healthcheck for each service",
                     "when the hold ends and what returns it", "without a stage table"):
            self.assertIn(rule, principal)
        self.assertIn("merging paths that share a cause or a fix into one entry, the paths that would lose or expose "
                      "the most first, each `why` standing on its own", principal)
        self.assertIn("in a Korean answer Korean words rather than English terms such as off-host", principal)
        self.assertIn("a table specification: for each table one line on what it holds, a table of its columns (name, "
                      "type in that database's own types, NULL, key, default, description)", principal)
        self.assertIn("not a packaged product that creates its own schema", principal)
        self.assertIn("for each scheduled job, such as a collector, a backup or a sync, the alert when it has not "
                      "succeeded on time", principal)
        self.assertIn("give a change that only a later stage needs", " ".join(texts["architect"].split()))
        self.assertEqual(set(policy.ROLE_PATHS), set(policy.ROLE_LENS))
        for role in policy.EXTRA_ROLES:
            for name in ("principal", "architect"):
                self.assertIn(f"| {role} | {policy.ROLE_PATHS[role]} |", texts[name])
        self.assertIn(f"| principal | {policy.ROLE_PATHS['principal']} |", texts["principal"])
        for role, checks in policy.ARCHITECT_CHECKS.items():
            self.assertTrue(set(checks) <= set(policy.GATES))
            self.assertIn(f"| {', '.join(checks)} |", texts["architect"])
        for gate in policy.GATES:
            for name in texts:
                self.assertIn(f"- {gate} (", texts[name])
        for rule in (policy.DESIGN_PASS_RULE, policy.IMPLEMENTATION_RULE, policy.ABSENCE_RULE, policy.DATA_RULE):
            self.assertIn(rule, texts["auditor"])
        for name in ("principal", "architect"):
            for rule in (policy.TRACE_RULE, policy.QUOTE_RULE, policy.GAP_RULE, policy.PATH_SEVERITY_RULE,
                         policy.SELF_PASS_RULE, policy.SELF_FAIL_RULE, policy.SELF_LATER_RULE, policy.DATA_RULE):
                self.assertIn(rule, texts[name])
            for ending, meaning in policy.ENDINGS.items():
                self.assertIn(f"- {ending}: {meaning}.", texts[name])
        self.assertIn(policy.ARCHITECT_REPLY, texts["architect"])
        self.assertIn("write nothing", texts["architect"])
        self.assertIn(policy.SELF_FILE, texts["principal"])
        self.assertEqual(set(policy.MODE_TRACES), set(policy.MODES))
        self.assertEqual(set(policy.MODE_DOCUMENTS), set(policy.MODES))
        for mode, (name, _) in policy.MODE_DOCUMENTS.items():
            self.assertIn(f"- {mode}: ", texts["architect"])
            self.assertIn(f"| {mode} | `{name}` |", texts["principal"])
        self.assertEqual(set(policy.DESIGN_GATES) | set(policy.IMPLEMENTATION_GATES), set(policy.GATES))
        self.assertTrue(set(policy.SEVERE_ENDINGS) < set(policy.ENDINGS))

    def test_full_flow_rules_from_held_out_set_2(self):
        # 3.3.1: a held-out set found a review at 5-7x plain, mostly thinking before the files, one Korean request
        # answered in English, a privileged container ranked medium and a fleet onboarded by hand.
        flow = (ROOT / "skills" / "infra-team" / "references" / "flow.md").read_text(encoding="utf-8")
        principal = (ROOT / "skills" / "infra-team" / "references" / "lean-principal.md").read_text(encoding="utf-8")
        self.assertIn("never draft the review file, the document or a product file in thinking", flow)
        self.assertIn("since text drafted first is paid for twice", flow)
        self.assertIn("Write every sentence of your own in the language of the request, Korean for a Korean request", flow)
        self.assertIn("one of those files sets each host up the same way, such as an Ansible playbook", flow)
        self.assertIn("the alert for a host that goes quiet names that host", flow)
        self.assertIn("such as a privileged container, an admin binding on a shared cluster", policy.EVENT_RULE)
        self.assertIn("a privileged container", principal)

    def test_rules_from_held_out_set_3(self):
        # 3.3.2: a third held-out set found a VPN for 200 people with no company sign-in, a shared server that printed
        # a placeholder address and offered a 127.0.0.1 link, an English design revised with Korean lines, and a
        # review whose order of work judges could not see.
        short = self.short_path()
        flow = (ROOT / "skills" / "infra-team" / "references" / "flow.md").read_text(encoding="utf-8")
        principal = (ROOT / "skills" / "infra-team" / "references" / "lean-principal.md").read_text(encoding="utf-8")
        for text in (policy.PLATFORM_RULE, principal):
            self.assertIn("sign in through the directory it already has, such as Microsoft Entra ID or Google Workspace",
                          text)
            self.assertIn("get access by their group in it and lose it when the directory disables them", text)
        self.assertNotIn("cloud account, identity provider or secrets store", policy.PLATFORM_RULE)
        self.assertIn("never an assumed existing Kubernetes cluster or cloud account, though people at an organization",
                      flow)
        self.assertNotIn("<this computer's IP>", short)
        self.assertIn("the lines the check gave, as they are, which say how to start it on their computer, first of all, how colleagues join, where the data is", short)
        self.assertIn("all in the design file's own language, whatever the user's", policy.MODE_DOCUMENTS["review"][1])
        self.assertIn("a revised design stays in the language of the design file", flow)
        self.assertIn("one sentence that orders the work by when, by the numbers the block gives", flow)
        self.assertIn("before each message that writes, think only about what that message writes", flow)
        self.assertIn("Write the product's files in the message after the document", flow)

    def test_a_review_is_the_corrected_file_and_a_short_answer(self):
        # 4.2.0: a review that only named the problems left 1.3 to 1.7 times less work than plain Claude Code, which
        # finds the severe ones too; with the corrected file it left 2.3 to 2.5 times less, so the file is the default.
        root = ROOT / "skills" / "infra-team"
        skill_md = (root / "SKILL.md").read_text(encoding="utf-8")
        review = (root / "references" / "review.md").read_text(encoding="utf-8")
        self.assertIn("It takes three messages: the reading, one file with every fix in place, and a short answer", review)
        self.assertIn("What a fix needs is written out once, in that file, and named in the answer in a few words", review)
        self.assertIn("never change the original", review)
        self.assertIn("Only when the user asks for the answer alone, write no file", review)
        self.assertIn("It stays under twice the original's length", review)
        self.assertIn("nothing is fixed in silence", review)
        self.assertIn("in the latter nobody reads from a place that is no longer written", review)
        self.assertIn("what cannot be changed in place", review)
        self.assertIn("Then hold the design against itself", review)
        self.assertIn("| Review | `<name>-revised`, the corrected file, and a short answer |", skill_md)
        self.assertIn("and last `grep -rli -e <name>-revised <folder>`", skill_md)

    def test_what_set_11_found_is_in_the_rules(self):
        # Set 11: a review started containers that were not allowed, a chart printed without its ticks, a page at a
        # restaurant's door had a lock of its own with a hole in it, and a job could not run for a day in the past.
        rules = ROOT / "skills" / "infra-team" / "references"
        review, page, plan = ((rules / name).read_text(encoding="utf-8") for name in ("review.md", "base-page.md", "plan.md"))
        self.assertIn("start no program, container or search for one to test it", review)
        self.assertIn("What cannot be taken back once it is live", review)
        self.assertIn("so never build a lock or such a screen yourself", page)
        self.assertIn("a box to tick is a `button` with `aria-pressed`", page)
        self.assertIn("takes the day it works for as an argument", plan)

    def test_a_how_question_gets_the_design_in_the_chat(self):
        # Set 10: a document with files for a question asked in one line cost 3.3 to 4.1 times plain Claude Code. The
        # design in one message costs half of that and more, and four of four blind judges preferred it to plain's answer.
        skill_md = (ROOT / "skills" / "infra-team" / "SKILL.md").read_text(encoding="utf-8")
        answer = skill_md.split("### Answer path")[1].split("### Team path")[0]
        for words in ("written at once with no draft in thinking", "what they decided, such as running it themselves, stays",
                      "each a product with its size from their numbers", "first what takes longest to get or guards data at risk now", "where a sign-in's accounts live",
                      "backups the machine cannot delete", "a password stolen", "each machine lost or broken into, each step possible after the last",
                      "that prices are estimates and nothing was applied, and what to send for files"):
            self.assertIn(words, answer)
        self.assertIn("files for a design from the chat keep its numbers", skill_md)

    def test_one_plain_sentence_is_enough(self):
        # 5.0.0: a newcomer knows no mode, no option and no path, and may send nothing, a question or a trouble.
        root = ROOT / "skills" / "infra-team"
        skill_md = (root / "SKILL.md").read_text(encoding="utf-8")
        header = skill_md.split("---")[1]
        hint = re.search(r"^argument-hint: (.*)$", header, re.M).group(1)
        for word in ("--", "|", "build", "review", "quick"):
            self.assertNotIn(word, hint, "the hint asks for one sentence, not for a mode or an option")
        self.assertIn("앱 만들어줘", header, "it also starts from a plain sentence, without its command")
        self.assertIn("One plain sentence is enough: the user knows no mode, option or term", skill_md)
        self.assertIn('| nothing, a greeting, a question of whether, which, why or how ("어떻게 구성하면 돼요?"), or a trouble right now | Answer | an answer in the chat, no file |', skill_md)
        self.assertIn('| a design or a move to make or save ("설계해줘"), files for one given in the chat, or anything else | Plan |', skill_md)
        self.assertLess(skill_md.index("### Answer path"), skill_md.index("### Team path"), "the first path that fits is taken")
        self.assertIn("It reads no reference and writes no file.", skill_md)
        self.assertIn("with three sentences ready to send, the command as they typed it, made from what the folder holds", skill_md)
        self.assertIn("at most three commands that only read, each with what its result means", skill_md)
        self.assertIn("when the request names no file, list the working directory first, take the design or the configuration it holds and say which", skill_md)
        # Everything one request makes lies in one folder, which a beginner can keep, copy and send.
        self.assertIn("otherwise to a new folder `<topic>` in the working directory, or to that directory itself when it is empty", skill_md)
        short, server = self.short_path(), (root / "references" / "server.md").read_text(encoding="utf-8")
        self.assertIn("how to start it on their computer, first of all", server)  # the check writes these lines, tests/test_base.py
        for name in ("start.command", "start.bat"):
            self.assertTrue((root / "base" / name).is_file())
        plan = (root / "references" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("going through it once more as the person who builds it", plan)
        self.assertIn("is a table of two or three cases with the choice for each", plan)
        # A blind newcomer judge preferred plain advice to use static hosting over a complete server for a homepage.
        self.assertIn("**The simplest thing that does the whole job** is what you design", plan)
        self.assertIn("for one small site or tool that keeps no data nobody could type in again", (root / "references" / "base-ops.md").read_text(encoding="utf-8"))
        self.assertIn("in words someone new to this follows", plan)
        self.assertIn("hold the answer against the marks in the file before you send it", (root / "references" / "review.md").read_text(encoding="utf-8"))

    def test_rules_from_held_out_set_10(self):
        # 5.1.0: a design for a hosted service answered "we want to run our own mail" and lost; two answers said that an
        # app open to the whole network opened only on this computer; two judges missed a clean-up of old backups, two a
        # registry login for a new account, and two found the alarms too much for one person.
        root = ROOT / "skills" / "infra-team" / "references"
        plan, server, base, ops, review = ((root / f"{name}.md").read_text(encoding="utf-8")
                                           for name in ("plan", "server", "base-server", "base-ops", "review"))
        self.assertIn("is designed to the end as they said it, with the simpler way and when it is better in two sentences", plan)
        self.assertIn("the clean-up that frees the space of old copies", plan)
        self.assertIn("all of it at the size of the people who look after it", plan)
        self.assertIn("when the request is not about monitoring, the mails of the product itself", ops)
        self.assertIn("neither the answer nor the document says that it opens only on this computer", server)
        self.assertIn("Whoever has not joined gets the name of the app and no other setting", base)
        self.assertIn("go by the time zone of the app's people", base)
        self.assertIn("such as a new account its own sign-in to a private image registry", review)
        self.assertIn("a version is called fixed only when its name cannot move", review)
        self.assertIn("such as a paper ticket whose order arrives after all", review)
        self.assertIn("never down a tree that holds the data of another program", review)
        short = (root / "short.md").read_text(encoding="utf-8")
        self.assertIn("a total or an exported table that still counts what was cancelled", short)
        # 6.0.0: the record of a run doubled in size, so the first search lay 290 KB back when the page was written, and
        # the page was refused and written twice, a sixth of the run's cost.
        self.assertIn("with the same search for the name of the test file, and the one that writes the server file with that for the name of the page", short)
        self.assertIn("never write a file in the message that searches for it or the one after", short)
        self.assertIn("says what happens when the second comes late, twice or never", review)

    def test_a_server_is_set_up_by_the_tested_file(self):
        # 6.0.0: every design for an own server wrote its own setup script, one with a firewall that Docker goes around,
        # and a judge found an app for neighbours unusable from their homes until somebody hosts it.
        root = ROOT / "skills" / "infra-team"
        plan, server, host, base = ((root / "references" / f"{name}.md").read_text(encoding="utf-8") for name in ("plan", "server", "base-host", "base-server"))
        self.assertIn("the safe settings, the firewall, Docker, web addresses with HTTPS and updates are the file of `base-host.md`", plan)
        self.assertIn("needs no container, no proxy and no unit, since `host.sh app <address>` does all of it", plan)
        self.assertIn("never write a setup script, a firewall script, a systemd unit for such an app or a web server's configuration again", host)
        self.assertIn("So never open that file, which is long, to find out", host)
        self.assertIn("`host.sh` in the folder does it on a rented Linux server", server)
        self.assertIn("**What the organiser passes on**", server)
        self.assertIn("on a `copy` button", base)

    def test_rules_from_held_out_set_8(self):
        # 4.2.0: judges of the eighth set could not follow bare line numbers, found nobody woken at night, readings
        # stored twice, an item shown as added that storage had refused, and a message that a second action broke.
        root = ROOT / "skills" / "infra-team" / "references"
        review, plan, short, server = ((root / f"{name}.md").read_text(encoding="utf-8")
                                       for name in ("review", "plan", "short", "server"))
        self.assertIn("one full sentence each that a reader follows without the original beside them", review)
        self.assertIn("another way the same stock or seat is given out", review)
        self.assertIn("those who already hold something, such as a sold ticket, are served all the while", review)
        self.assertIn("which failure wakes someone at night by a phone call or a pager", plan)
        self.assertIn("what happens to data that arrives late or twice", plan)
        self.assertIn("What could not be saved is never shown as saved", short)
        self.assertIn("stands outside every part of the page that is drawn again", short)
        self.assertIn("goes through all entries on the server", server)

    def test_server_rules_are_read_only_for_a_product_with_a_server(self):
        # 4.2.0: a page paid for the server rules in every message; its test, written first, cost more than it held.
        root = ROOT / "skills" / "infra-team" / "references"
        short, server = ((root / f"{name}.md").read_text(encoding="utf-8") for name in ("short", "server"))
        self.assertIn("and with it `<skill-dir>/references/server.md` and `<skill-dir>/references/base-server.md` when the product has a server", short)
        # 4.3.0: what every shared product needs is code the plugin tests (tests/test_base.py), not a rule to follow.
        self.assertIn("What the base does is not written, tested or explained again", server)
        self.assertIn("without a server the page comes first and its test last", short)
        self.assertIn("a document is itself where the parts are decided", short)
        self.assertIn("make the fix together with the improvement above", short)

    def test_rules_from_held_out_set_4(self):
        # 4.0.0: a fourth held-out set found plans and reviews at 3x plain, mostly thinking and an internal record,
        # reviews that lost on breadth and reading, a roster nobody could manage and a walk log that measured nothing.
        root = ROOT / "skills" / "infra-team"
        skill_md = (root / "SKILL.md").read_text(encoding="utf-8")
        review = (root / "references" / "review.md").read_text(encoding="utf-8")
        plan = (root / "references" / "plan.md").read_text(encoding="utf-8")
        short = self.short_path()
        self.assertIn("\neffort: low\n", skill_md.split("---")[1])
        self.assertIn("Work in one pass, by you alone: a team, `--depth standard`,", skill_md)
        self.assertIn("When the depth is `standard` or `deep`, or the user names a lens", skill_md)
        for path in ("flow", "review", "short"):
            self.assertIn(f"`<skill-dir>/references/{path}.md`", skill_md)
        self.assertIn("Read `plan.md`, `base-host.md`, `base-ops.md` and `versions.md` in `<skill-dir>/references/`", skill_md)
        # One pass keeps no internal record: neither path writes a review file or runs the review check.
        for text in (review, plan):
            self.assertNotIn("selfcheck", text)
            self.assertNotIn("review.json", text)
        self.assertIn("**What was wrong and is fixed in the file**", review)
        self.assertIn("read it for what it does not say at all", review)
        self.assertIn("**Whoever relies on its results**", review)
        self.assertIn("what a step could destroy is saved before it", review)
        self.assertIn("is closed or replaced first, today if it is live", review)
        self.assertIn("with no table, no settings and no severity words", review)
        self.assertIn("the design does that job completely in the stage it builds", plan)
        self.assertIn("a change from the commit through staging to production with its database migration", plan)
        self.assertIn("a table specification: for each table a table of its columns", plan)
        self.assertIn("At most sixteen lines", plan)
        self.assertIn("is a maintained product people already use, never one you write", plan)
        self.assertIn("is one the files handle or the document says they do not", plan)
        self.assertIn("the last ones are the first real use", plan)
        self.assertIn("it starts with a backup of the old system that was restored once", plan)
        self.assertIn("where the request counts its machines, those are all there are", plan)
        self.assertIn("stays well below the design's own alert thresholds", plan)
        self.assertIn("a rehearsal reads the live backups with a key that cannot write to them", plan)
        self.assertIn("Run no command but the listing, the search and the check", plan)
        for text in (plan, short):
            self.assertIn("never through a shell variable", text)
        self.assertIn("are a rule file its monitoring loads, not only a table", plan)
        self.assertIn("numbers already given out, such as order numbers, are not given out again", plan)
        self.assertIn("Let the device do what the user would otherwise do by hand", short)
        self.assertIn("It opens ready to use", short)
        self.assertIn("is counted and taken in the one transaction of its route", short)
        self.assertIn("What is not finished stays in sight", short)
        # A sixth held-out set: self-declared names could approve their own purchase, and a seating chart had no room.
        self.assertIn("never changed or deleted, also by the organiser", short)
        self.assertIn("a larger amount goes to a second one after the first", short)
        self.assertIn("Give it the form people know the thing by", short)
        self.assertIn("Undo covers every change, also a typed title, with redo", short)
        self.assertIn("it says it is on only after a first one was really shown", short)
        self.assertIn("--look <scratch>/look.png --first '<steps>' --try '<steps>'", short)
        self.assertIn("read the picture once", short)
        self.assertIn("make it better once, with edits in one message", short)

    def test_skill_flow_runs_the_team_in_parallel_and_checks_with_one_command(self):
        skill_md = (ROOT / "skills" / "infra-team" / "SKILL.md").read_text(encoding="utf-8")
        short_ref = self.short_path()
        short = skill_md + short_ref
        flow = (ROOT / "skills" / "infra-team" / "references" / "flow.md").read_text(encoding="utf-8")
        self.assertIn("read `<skill-dir>/references/flow.md`, with only a listing of the working directory", skill_md)
        self.assertNotIn("selfcheck <mode>", short)
        self.assertLess(len(skill_md), 7_000)
        self.assertIn("then run `ls -la <folder above>` on the folder above the one the files go to, or on that folder itself when "
                      "it is the working directory, and last search it once with `grep -rli -e <name> -e <name> <folder above>` "
                      "for every file you will write", skill_md)
        # 3.2.4: a search for `vote-app` and `server` did not count for `vote-app-server`; the search names each file
        # by its whole name.
        self.assertIn("which is `<topic>` for the page and its test, `<topic>_server`, `<topic>-rules` and `<topic>-design`", skill_md)
        self.assertIn("`contest.html`, `contest_server.py` or `contest_server.mjs`, `test_contest.py` or `contest.test.mjs`", short_ref)
        self.assertIn("never a longer or a different one", short_ref)
        self.assertIn("then follow its file and read no other reference", skill_md)
        self.assertNotIn("Write the smallest file alone", skill_md)
        self.assertNotIn("at most thirteen lines", skill_md)
        # 3.3.2: one message that planned every file thought for over 100k tokens and hit the output cap; plain
        # Claude writes one file per message, so the short path does too.
        self.assertIn("write one new file per message, in full, each message starting with one sentence that names the "
                      "file it writes", short_ref)
        self.assertIn("a message that plans or holds several files leaves the user many minutes with nothing on the "
                      "screen", short_ref)
        # 3.3.0: the line limits made built tools narrower than plain Claude's; the core use is built complete.
        self.assertNotIn("at most 200 lines of server", short_ref)
        self.assertIn("Build the core use complete, as the people who use the best product of that kind would expect it", short_ref)
        self.assertIn("never asks that user to edit code", short_ref)
        self.assertIn("it starts with no sample records, offering a button that loads an example to try", short_ref)
        self.assertIn("changes or cancels only what they made", short_ref)
        # 3.2.5: the writing message spent 20k to 30k output tokens thinking before about 9k of files; code is not
        # drafted in thinking, and the next stage in a server build's document is about twelve lines.
        self.assertIn("never draft a file's code in thinking", short_ref)
        # 3.2.5: judges marked down a monitoring plan that had no logs and no outside check that monitoring is alive.
        principal = (ROOT / "skills" / "infra-team" / "references" / "lean-principal.md").read_text(encoding="utf-8")
        self.assertIn("when the design is itself monitoring or alerting, from stage 1 an outside check that alerts when "
                      "it stops", principal)
        self.assertIn("in about twelve lines a non-developer can follow", short_ref)
        # Found by blind judges reading 3.2.0 builds: a sample banner that stayed, a dropped connection, a document naming code that was not there.
        self.assertIn("from a flag in that block, so that the marks go when the values are real", short_ref)
        self.assertIn("it names only functions, files and settings that the files contain", short_ref)
        self.assertIn("a skip link or other in-page anchor that a hash router takes for a route", short_ref)
        self.assertIn("add the change to it as a section and correct the lines the change makes untrue, instead of writing a second document", short_ref)
        self.assertIn("It claims nothing the default does not do, and says of the check only what it tried", short_ref)
        # Two blind beginner judges preferred the reading without a server for "progress saved per user": a third of the wait and nothing to start.
        self.assertIn("build it without one, in the page, with names and no passwords, unless it names other devices, a login, accounts or a server", short_ref)
        self.assertIn("the answer's second line then says so and gives the sentence that asks for the server version", short_ref)
        self.assertIn("how to open it, such as a double click on the page, and what to try first to see it work", short_ref)
        # A first build with a small server is something to try: it takes the short path, and real operation the plan path.
        self.assertIn("or a first version with a small server, run on the user's own computer", skill_md)
        self.assertIn("a product that asks for real operation or the next stage, or names users, load or uptime", skill_md)
        self.assertIn("one server file on Node's standard library", short_ref)
        self.assertIn("Add one test file with `Trial`", short_ref)
        self.assertIn("Add no container or deployment file unless the request asks", short_ref)
        # 3.3.2: judges read "2단계(실제 운영)" as jargon; the sentence says the need in the user's words.
        self.assertIn("<folder>를 회사 서버에 올려서 계속 쓸 수 있게 해줘", short_ref)
        self.assertNotIn("2단계(실제 운영)", short_ref + flow)
        # 3.2.4: an English request got the Korean stage-2 sentence in its design document; the example sentences
        # follow the request's language in the answer and in the document.
        self.assertIn("in the language of the request, the English request getting an English sentence", short_ref)
        self.assertIn("in the language of the request, and so does every such sentence in the document", short_ref)
        self.assertIn("written in the language of the request in the answer and in the document alike", flow)
        self.assertIn("it also gives the table specification", short_ref)
        # 3.2.3: a folder the request names may not exist yet; a failed listing or search shows an error and lets no
        # new file pass, so the first listing is of the folder above and the search of a new folder runs there.
        self.assertNotIn("naming the folder's full path, such as `<folder>/*`", short)
        # A search one message before a write is not always seen by such a host, so the first message searches.
        self.assertIn("Write each new file under the very name the first message searched for", short_ref)
        self.assertIn("when the folder is not there yet, run that listing and that search, for every file you will write, on "
                      "the folder above it, which is there, since a listing or search of a folder that is not there fails", short_ref)
        # 5.0.0: a host looks back 256 KB for the search; the references read after the first one pushed it out, and
        # three files of a new folder were asked about and written twice.
        self.assertIn("the search comes last, after everything this message reads, also when the first message searched already", short_ref)
        self.assertIn("came two messages before or earlier and did not fail", short_ref)
        self.assertIn("when the listing at the start showed that the folder the files go to is not there yet, list "
                      "nothing for it and run that search on the folder above it", flow)
        self.assertIn("Write a Python test for `python3 -m unittest` or a JavaScript one for `node --test`, the ways the "
                      "check runs it, and never read the script to find out.", short_ref)
        self.assertIn("which builds its server, security and backups on these files", short)
        # A host that asks before a new file accepts a listing it saw in an earlier message, so nothing is written with the listing.
        # 3.2.1: a search of the names comes between the listing and the writes, so a host that asks before a new
        # or changed file has seen both and asks nothing; no file is created with one line first.
        self.assertIn("Write nothing in the first two messages.", short)
        self.assertIn("as `grep -rli -e <name> -e <name> <folder>`, exactly that one command with nothing chained, piped "
                      "or echoed after it", short)
        self.assertIn("then the rules or server file, its test, and the page last; without a server the page comes first and its "
                      "test last, since the page fixes the names the test uses; change no existing file in these "
                      "messages.", short)
        self.assertIn("After the new files, only when the folder holds files to change, in one message that starts with "
                      "one sentence that says what is being changed, make every change to them as edits in place, never "
                      "by writing a whole file again", short)
        self.assertIn("of every file already there that you will change and of every file you will write", short)
        self.assertIn("never change an existing file in the message right after the search, never create a file with "
                      "only its first line, and use full paths with no `cd`", short)
        self.assertNotIn("with only its first line, code files first", short + flow)
        self.assertNotIn("has done its job", short + flow)
        # 3.2.2: a build with a test file runs it once, since blind judges marked unrun tests and games down.
        self.assertNotIn("Run no command", short)
        self.assertNotIn("written and not yet run", short)
        self.assertIn("End the message that writes or changes the last file with this check", short)
        self.assertIn("--copy app-base.js,app-base.css,app-team.js,app_base.py,start.command,start.bat,host.sh --test <the test file> --serve <the server file> --look", short)
        self.assertIn("`--test` without a test file, `--serve` and `--first` without a server", short)
        self.assertIn("A host may question the first command of a session once: give its facts in one sentence", short)
        self.assertIn("when it names none, fix what it names", short)
        # 3.3.0: a newcomer's answer gives the check's line, not a test runner's command.
        self.assertIn("where it has a test file the line the check gave, the defaults to confirm as questions", short)
        self.assertIn("the test file's first comment gives the command that runs it", short)
        # 3.2.2: a tuned game is played by its test; a server never stores a total the page reports.
        self.assertIn("its test plays whole games with no page: a fixed simple strategy wins and doing nothing loses",
                      short)
        self.assertIn("its rules move out of the page into `<topic>-rules.js`, one file that the page loads with a script "
                      "tag and the server loads as a module", short)
        self.assertIn("**A number the page reports**, such as a price or a score, is never stored", short)
        self.assertIn("a forged total where the page reports one", short)
        # 3.2.1: the user sees what is happening while it works.
        self.assertIn("until the answer that sentence is all the text of the message, in no other language and without a "
                      "word on a path, file or step of this skill", skill_md)
        self.assertIn("Start every message, also on a later run in one conversation, with one short "
                      "plain sentence in the user's language", skill_md)
        self.assertTrue(skill_md.split("# Infra Team\n\n", 1)[1].startswith("Start every message"))
        self.assertIn("Every message before the answer starts with one short plain sentence in the user's language that "
                      "says what you are doing, also when the skill is used again in the same conversation", short)
        self.assertIn("also says what is written next, one file at a time, and that each takes a minute or two", short)
        self.assertIn("say only, in one short sentence in the user's language, who has replied and who is still tracing",
                      flow)
        self.assertIn("for the entry the owner must be able to take down, and show its number small beside it", short)
        self.assertIn('in one `<script id="logic">` block, and comes with `<name>.test.mjs`', short)
        self.assertNotIn("but not a game's play", short)
        self.assertIn("stored state thrown away, not carried over, when its format changes", short)
        self.assertIn("refuses a value the product cannot produce, such as a score above the number of questions", short)
        self.assertIn("migration code for a format that never shipped, and a rule or name changed that the request did not ask about", short)
        self.assertIn('as a short word such as "sample" that never tells a visitor how to edit the code', short)
        self.assertNotIn("policy.py\" version", skill_md)
        # The product can be run another way and grown, and a product whose real use needs a server gets its next stage planned.
        self.assertIn("one HTML file when it fits, unless the request names a stack, such as React or Vue, which gets its project files", short)
        self.assertIn("A request to run such a product another way, such as in a container or as a framework's project, stays on this path", short)
        self.assertIn("then a short table of the ways to run it", short)
        self.assertIn("the document ends with the next stage as an infrastructure team plans it", short)
        self.assertIn("sized for its first real users, such as one VM with Docker Compose, not for scale", short)
        self.assertNotIn("and another way to run it", short)  # 3.3.0: one growth sentence, the real-use need
        self.assertIn("When the request grows a product already in the folder", flow)
        self.assertIn("in the message that writes the new files in full", flow)
        self.assertIn("with edits, never by writing a whole file again", flow)
        self.assertIn("do not repeat the refused call, never in a message of its own", flow)
        self.assertIn("is set in one place that the other reads as data, such as a JSON block in the page", flow)
        self.assertIn("never by cutting code out of a file and running it", flow)
        self.assertIn("and in build mode the product's files with it", flow)
        self.assertIn("end with one sentence the user can send to take the next step the document names", flow)
        # A beginner tries a build on their own computer first, so the answer leads with how.
        self.assertIn("The example settings start the product on the user's own computer as they are, with `localhost`", flow)
        self.assertIn("read its files in step 2's opening message.", flow)
        self.assertNotIn("grep -rn", flow)
        self.assertNotIn("short message of its own", flow)
        self.assertNotIn("in the stack the request names", flow)
        self.assertIn("the application at the size the request asks, in as few files as it needs, and the stage-1 deployment files", flow)
        self.assertNotIn("as a command of its own", short)
        self.assertIn("put next what was made and how to try it, before the block", flow)
        self.assertIn("any sample value to change for that try, such as an entry period that has not begun", flow)
        self.assertNotIn("the answer then names each file's full path after the document's", flow)
        flow_text = (ROOT / "skills" / "infra-team" / "references" / "flow.md").read_text(encoding="utf-8")
        self.assertIn("each settings file such as `namespace` included, and write no file under a name the search left out", flow_text)
        self.assertIn("all in the one folder `SKILL.md` names and none in a folder inside it", short)
        self.assertIn("ls -la <folder>", short)
        # 3.2.1: the full flow lists and searches after the replies, writes the review alone, then everything.
        self.assertIn("write nothing yet, and start the message with one sentence in the user's language", flow)
        # 3.3.2: the document gets a message of its own, so its thinking does not hold every file.
        self.assertIn("In the second, after one sentence that names it, write your document to the path from step 1",
                      flow)
        self.assertIn("write your JSON object to `<scratch>/review.json`, then run one command", flow)
        self.assertIn("Settle here only those names, from the parts the stage has", flow)
        self.assertIn("so `--design` is its document as you leave it, never a copy of how it was", flow)
        self.assertIn("Name the example settings file `env.example` or `<topic>.env.example`, never a name that starts "
                      "with `.env`", flow)
        self.assertIn("came two messages before or earlier and after the architects' replies, and lets a message's only "
                      "call pass on the listing just before it", flow)
        self.assertIn("written now or already in its folder, add `--test` with its path", flow)
        self.assertIn("In build mode, and in plan mode when you wrote such files, end the command with `--built` and the "
                      "full path of every product file you wrote", flow)
        # 3.2.2: a plan applied as files writes them; a try-out keeps its data where the container can write.
        self.assertIn("In plan mode, when the stage it builds is applied as files, such as Helm values, Kubernetes "
                      "manifests, a compose file or Terraform, write those files as well", flow)
        self.assertIn("only alerts, rules, metrics and settings that the pinned version of the chart or tool has by "
                      "default or that a file you write defines", flow)
        self.assertIn("its data in a named volume, never in a folder of the user's that the container's own user cannot "
                      "write", flow)
        self.assertIn("rules both run, such as a game's, sit in one module file both load", flow)
        principal = (ROOT / "skills" / "infra-team" / "references" / "lean-principal.md").read_text(encoding="utf-8")
        self.assertIn("name a part by what it does, such as `서버 밖 백업 저장소`", principal)
        self.assertIn("When it prints `Product check failed`, fix only the lines it names and run the same command again.",
                      flow)
        self.assertIn("keep other people's details typed into a test form in memory, not in browser storage", short)
        self.assertIn("Keep the user's own state that a return visit needs, such as progress, scores or settings, in the "
                      "browser's storage", short)
        self.assertIn("a quiz whose right answer sits in the same place most of the time", short)
        self.assertIn("a leaderboard or a practice lab in a lesson app, and name those in the document as later", short)
        # 3.3.2: six starter words lost a newcomer's vote; a study product starts with a week's content.
        self.assertIn("starts with enough for its first week, such as 50 words or 20 questions", short)
        self.assertIn("otherwise a simple or basic product has about five items", short)
        for text in (short, flow):
            self.assertIn("never install packages, create environments", text.replace("Never install", "never install"))
        skill = short + flow
        for reference in ("lean-principal.md", "lean-architect.md", "lean-auditor.md", "security-policy.md"):
            self.assertIn(f"references/{reference}", skill)
            self.assertTrue((ROOT / "skills" / "infra-team" / "references" / reference).is_file())
        self.assertIn("no shell variables", skill)
        self.assertIn("one architect agent per team lens", skill)
        self.assertIn("Never send an architect another architect's reply", skill)
        self.assertIn("at quick without `--with` start none", skill)
        self.assertIn("Never send the auditor your review", skill)
        self.assertIn("selfcheck <mode> --depth <depth>", skill)
        self.assertIn("assemble <mode> --profile <profile>", skill)
        self.assertIn("--design <design file> --revised <your document>", skill)
        self.assertIn("--input - --save -", skill)
        # Files go through the host's write tools, so a hook or a permission prompt that guards writes sees them.
        self.assertIn("never through a shell command such as a redirect, a heredoc or a script", skill)
        self.assertIn("never force an overwrite", skill)
        for path in ("short", "plan", "review", "flow"):    # every path that writes says how, since 5.2.0 in its own file
            text = (ROOT / "skills" / "infra-team" / "references" / f"{path}.md").read_text(encoding="utf-8")
            self.assertIn("Write and change files only with the host's file-writing and editing tools", text, path)
        # A product with no server of its own skips the references, the script and the team.
        self.assertIn("Take the first path that fits, send its first message, which writes nothing", skill)
        # A request to make something gets the working files, and the script still sees it as a plan.
        self.assertIn("| something to make that runs, such as a page, an app, a game or a script", skill)
        self.assertIn("The script knows `build` as `plan`", skill)
        self.assertIn("Then write the files in full: in build mode the product's files, and the design document when the user asks for one or the product has a server", skill)
        self.assertIn("in the home directory list `~` and search only its own files", skill)
        self.assertIn("Write only your document, the files of its stage or product", skill)
        self.assertIn("holds every sample value in one settings block that the page renders from", skill)
        self.assertIn("a live region on anything that changes every second", skill)
        for mode, (name, _) in policy.MODE_DOCUMENTS.items():
            # 5.0.0: the table is by what is asked for; the words that name a mode stay, each with its document.
            self.assertIn(f"`{mode}`", skill_md)
            if mode not in ("review", "validate"):
                named = "".join((ROOT / "skills" / "infra-team" / "references" / f"{path}.md").read_text(encoding="utf-8")
                                for path in ("review", "plan"))
                self.assertIn(f"`{name}`", named)
        for lens in policy.DESIGNERS[1:]:
            self.assertIn(f"| {lens} | ", skill)
        for depth in policy.DEPTHS:
            self.assertIn(f"| {depth} | ", skill)
        for gone in ("persona", "lean-single", "deep-review", "--reviewer-run", "--candidate", "[--audit]"):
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

    def test_missing_lens_blocks_and_a_legacy_deep_review_needs_role_runs(self):
        report = passing_report()
        report.update(coverage="lenses", lenses=["principal"],
                      design_runs={"infra-principal-architect": "rev-1"})
        result = policy.decision(report, "default", DIGEST)
        self.assertTrue(any(b.startswith("Incomplete lens coverage") for b in result["blockers"]))
        report["depth"] = "deep"
        self.assertTrue(any(b.startswith("Incomplete lens coverage")
                            for b in policy.decision(report, "default", DIGEST)["blockers"]))
        del report["routing"]  # a 1.x deep review kept one run per role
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

    DESIGN = ("# Internal API database\n\n"
              "Single-node PostgreSQL 16 on one VM.\n"
              "Backups: nightly pg_dump is written to the same data disk.\n"
              "Upgrades: in-place `apt upgrade` with no snapshot.\n"
              "Access: only the api role may connect, over TLS.\n"
              "Recovery time objective: 30 minutes.\n")
    REVISED = DESIGN.replace("written to the same data disk", "shipped to a bucket in another account") + (
        "\n| Check | Verify | Passes when |\n|---|---|---|\n| G01 | support matrix | supported pair |\n"
        "| G03 | restore rehearsal | restored within 30 minutes |\n| G07 | claims | each has a source |\n")

    def self_review(self, **findings):
        quote = "only the api role may connect, over TLS"
        checks = {gate: {"status": "PASS", "reason": "specified", "quote": quote} for gate in policy.DESIGN_GATES}
        checks.update({gate: {"status": "UNKNOWN", "reason": "needs a test"} for gate in policy.IMPLEMENTATION_GATES})
        return {"architects": [], "persistent_data": True, "findings": findings, "checks": checks}

    def finding(self, **changes):
        return {"by": ["reliability"], "ends": "LOSS", "severity": "CRITICAL", "checks": ["G03"],
                "quote": "nightly pg_dump is written to the same data disk",
                "path": "the disk fails -> data and dump are lost together", "fix": "ship dumps off the host",
                **changes}

    def check(self, review, mode="review", depth="quick", profile="default", extra=(), **texts):
        return policy.selfcheck(review, mode, depth, profile, extra, texts.pop("design", self.DESIGN), **texts)

    def test_selfcheck_records_the_team_and_which_architects_replied(self):
        review = {**self.self_review(), "architects": ["security", "gpu"]}
        report = self.check(review, depth="standard", profile="kubernetes")
        self.assertEqual(report["lenses"], ["principal", "platform", "network", "security", "reliability"])
        self.assertEqual(report["team"], report["lenses"][1:])
        self.assertEqual(report["architects"], ["security"])
        self.assertIn("architects: gpu is not on this review's team, ignored", report["notes"])
        self.assertIn("architects: no reliability architect replied; the principal covered that lens alone",
                      report["notes"])
        # 3.3.0: who traced it stays in the record; the answer carries the verdict.
        self.assertNotIn("architects replied", policy.render_self(report))
        quick = self.check(self.self_review(), profile="ai-infrastructure")
        self.assertEqual((quick["team"], quick["lenses"][-1]), ([], "gpu"))
        self.assertNotIn("principal alone on every lens", policy.render_self(quick))
        self.assertEqual(self.check(self.self_review(), extra=["database"])["team"], ["database"])

    def test_selfcheck_is_capped_and_labelled(self):
        report = self.check(self.self_review())
        self.assertEqual(report["decision"], "CONDITIONAL")
        self.assertEqual((report["kind"], report["version"], report["label"]), ("self-review", 2, policy.SELF_LABEL))
        self.assertEqual(report["notes"], [])
        self.assertEqual(report["design_sha256"], hashlib.sha256(self.DESIGN.encode()).hexdigest())
        self.assertIsNone(report["document_sha256"])
        self.assertEqual(report["coverage"], "lenses")
        text = policy.render_self(report)
        # 3.3.0: a review closes with its verdict in plain words, with no English decision word, check counts
        # or list of checks to verify when building.
        # 3.3.2: the footer says in plain words that a person still signs the automated review off.
        self.assertTrue(text.rstrip().endswith("Verdict: no single event breaks it as written; settle the items "
                                               "above, then build. This review is automated: a person who will "
                                               "run the system still signs it off."))
        self.assertNotIn("CONDITIONAL", text)
        self.assertNotIn("design checks", text)
        self.assertNotIn("Verify when building", text)
        self.assertIn("no row in the test table yet: needs a test", text)
        # The same answer in Korean, with the check names the gates carry.
        korean = policy.render_self(report, "ko")
        self.assertIn("판단: 사건 하나로 바로 깨지는 문제는 없으니 위 항목을 정리한 뒤 만들어도 됩니다.", korean)
        self.assertNotIn("CONDITIONAL", korean)
        self.assertIn("테스트 표에 아직 행이 없음: needs a test", korean)
        self.assertEqual(policy.render_self(report, "fr"), text)  # any other language gets the English words

    def test_a_finding_needs_its_quote_in_the_design(self):
        report = self.check(self.self_review(F01=self.finding()))
        self.assertEqual((report["findings"]["F01"]["line"], report["findings"]["F01"]["match"]), (4, "exact"))
        for quote, match in (("**Backups**: nightly `pg_dump` is written", "exact"),  # Markdown marks are ignored
                             ("- Backups: nightly pg_dump is written", "exact"),  # so is a list marker
                             ("nightly pg_dump is written to the same data disk;", "near"),  # punctuation only
                             ("Backups nightly pg_dump is written", "near")):
            with self.subTest(quote=quote):
                found = self.check(self.self_review(F01=self.finding(quote=quote)))["findings"]["F01"]
                self.assertEqual((found["line"], found["match"]), (4, match))
        for quote, why in (("backups are kept on the primary volume", "F01: the quote is not in the design"),
                           ("Recovery time objective: 15 minutes", "closest is line 7"),  # a changed number
                           ("nightly pg_dump is written to the same data disc", "closest is line 4"),  # a changed word
                           ("in-place apt upgrade with snapshot", "closest is line 5"),  # a dropped "no"
                           ("Backups: nightly pg_dump ... the same data disk", "an ellipsis joins two places"),
                           ("Single-node PostgreSQL ... Recovery time objective: 30 minutes",
                            "is not in the design"),  # two places joined by an ellipsis are not one quote
                           ("pg_dump", "is shorter than 8 characters"), ("", "F01: the quote is missing")):
            with self.subTest(quote=quote), self.assertRaisesRegex(ValueError, why):
                self.check(self.self_review(F01=self.finding(quote=quote)))
        with self.assertRaisesRegex(ValueError, "F01: needs `ends`"):
            self.check(self.self_review(F01=self.finding(ends="RISK")))
        with self.assertRaisesRegex(ValueError, "F01.*F02"):  # every unfounded finding is named at once
            self.check(self.self_review(F01=self.finding(quote="nothing like this"),
                                        F02=self.finding(quote="nor like this one")))
        with self.assertRaisesRegex(ValueError, "findings must be an object"):
            self.check({**self.self_review(), "findings": "Move the backups."})
        with self.assertRaisesRegex(ValueError, "Pass the design"):
            policy.selfcheck(self.self_review(), "review", "quick", "default")

    def test_a_quote_is_whole_words_in_one_place(self):
        design = policy.Design(
            "The p99 latency must stay < 200 ms.\nreplicas: 30\n- Kafka 3.7.1, cache of 0.5 GB\n"
            "- local admin 계정은 비활성화한다.\n| redis 노드 상호 | TCP 6379만 허용 | 복제 |\n"
            "> builds/<commit-sha>/<file>\r\nunencrypted backups stay 7–14 days\n")
        found = lambda quote: (design.find(quote)["match"], design.find(quote)["line"])
        for quote, line in (("latency must stay < 200 ms", 1), ("replicas: 30", 2), ("cache of 0.5 GB", 3),
                            ("local admin 계정은 비활성화", 4),  # a Korean ending may be left off
                            ("TCP 6379만 허용", 5), ("builds/<commit-sha>/<file>", 6),
                            ("unencrypted backups stay 7-14 days", 7),  # any dash is a hyphen
                            ("ＴＣＰ 6379만 허용", 5)):  # full-width letters are the same letters
            with self.subTest(quote=quote):
                self.assertEqual(found(quote), ("exact", line))
        for quote, line in (("redis 노드 상호: TCP 6379만 허용", 5), ("Kafka 3.7.1 cache of 0.5 GB", 3)):
            with self.subTest(quote=quote):
                self.assertEqual(found(quote), ("near", line))
        for quote in ("latency must stay > 200 ms",  # the operator is part of the words
                      "replicas: 3", "Kafka 3.7, cache", "cache of 5 GB",  # a number cut short
                      "계정은 활성화한다", "encrypted backups stay",  # the start of a word cut off
                      "builds/<other>/<file>", "TCP 6379 허용"):
            with self.subTest(quote=quote):
                self.assertIsNone(found(quote)[0])
        self.assertEqual(policy.Design("").find("nothing here at all"),
                         {"match": None, "line": None, "why": "is not in the design"})
        self.assertEqual(policy.Design(b"caf\xc3\xa9 backups \xff are nightly").find("backups \ufffd are nightly")["match"],
                         "exact")

    def test_a_gap_needs_no_quote_and_never_fails_a_check(self):
        review = self.self_review(F01=self.finding(ends="GAP", quote="", checks=["G02"]),
                                  F02=self.finding(ends="GAP", quote="roles are undefined here", checks=[]))
        review["checks"]["G02"] = {"status": "FAIL", "reason": "no roles"}
        report = self.check(review)
        self.assertEqual([report["findings"][i]["line"] for i in ("F01", "F02")], [None, None])
        self.assertEqual(report["findings"]["F01"]["severity"], "HIGH")
        self.assertEqual(report["findings"]["F01"]["downgraded_from"], "CRITICAL")
        self.assertEqual(report["findings"]["F02"]["quote"], "")
        self.assertIn("F02: the quote of a GAP is not in the design, ignored", report["notes"])
        self.assertEqual((report["checks"]["G02"], report["checks"]["G10"]), ("UNKNOWN", "PASS"))
        self.assertEqual(report["decision"], "CONDITIONAL")
        text = policy.render_self(report)
        self.assertIn("### Missing from the design (2)\n- #1 high risk: the disk fails → data and "
                      "dump are lost together. Fix: ship dumps off the host", text)
        self.assertNotIn("### Fix first", text)

    def test_a_path_that_assumes_what_the_design_does_not_state_is_a_gap(self):
        review = self.self_review(
            F01=self.finding(ends="BREACH", checks=["G02"], quote="only the api role may connect, over TLS",
                             path="an account admin deletes the role -> anyone connects",
                             assumes="an admin with rights the design  does not grant"),
            F02=self.finding(assumes=" None. "), F03=self.finding(ends="MISS", severity="HIGH", checks=["G09"],
                                                                 quote="", assumes="a second tenant"))
        review["checks"]["G02"] = {"status": "FAIL", "reason": "the role can be replaced"}
        review["checks"]["G09"] = {"status": "FAIL", "reason": "a tenant is not served"}
        report = self.check(review)
        first, second, third = (report["findings"][i] for i in ("F01", "F02", "F03"))
        # Breaking a line the design states only under an assumption is a question for the user, not a defect.
        self.assertEqual((first["ends"], first["ends_if_assumed"], first["severity"], first["line"],
                          first["downgraded_from"]), ("GAP", "BREACH", "MEDIUM", 6, "CRITICAL"))
        self.assertIn("F01: BREACH only under its assumption, on a line the design states, counted as MEDIUM",
                      report["notes"])
        self.assertEqual(first["assumes"], "an admin with rights the design does not grant")
        self.assertIn("F01: the path to BREACH assumes what the design does not state, counted as a GAP",
                      report["notes"])
        self.assertIn("F01: CRITICAL ends in GAP, counted as HIGH", report["notes"])
        # "none" is no assumption, and an assumed path needs no quote, as any GAP.
        self.assertEqual((second["ends"], "assumes" in second), ("LOSS", False))
        self.assertEqual((third["ends"], third["quote"], third["line"]), ("GAP", "", None))
        self.assertEqual((report["checks"]["G02"], report["checks"]["G09"]), ("UNKNOWN", "UNKNOWN"))
        # An assumed path without a quote keeps its severity: the design leaves the control out.
        self.assertEqual(third["severity"], "HIGH")
        self.assertIn("### Fix next (1)", policy.render_self(report))
        self.assertIn("| 2 | line 6 `only the api role may connect, over TLS` | medium risk: an "
                      "account admin deletes the role → anyone connects (assumes: an admin with rights the design "
                      "does not grant) |", policy.render_self(report))

    def test_a_fail_needs_a_finding_that_defeats_the_check(self):
        cases = (("LOSS", "CRITICAL", "FAIL"),  # one ordinary event
                 ("LOSS", "HIGH", "UNKNOWN"),  # two events: a risk, not a counterexample
                 ("BREACH", "HIGH", "UNKNOWN"), ("OUTAGE", "HIGH", "UNKNOWN"),
                 ("STUCK", "HIGH", "FAIL"), ("MISS", "HIGH", "FAIL"),  # the design fixes these endings by itself
                 ("STUCK", "CRITICAL", "FAIL"),  # counted as HIGH, and still a counterexample
                 ("MISS", "MEDIUM", "UNKNOWN"), ("GAP", "HIGH", "UNKNOWN"))
        for ends, severity, expected in cases:
            with self.subTest(ends=ends, severity=severity):
                review = self.self_review(F01=self.finding(ends=ends, severity=severity, checks=["G05"]))
                review["checks"]["G05"] = {"status": "FAIL", "reason": "single node"}
                report = self.check(review)
                self.assertEqual(report["checks"]["G05"], expected)
                self.assertEqual(report["decision"], "REJECT" if expected == "FAIL" else "CONDITIONAL")
                self.assertEqual(policy.defeats(report["findings"]["F01"]), expected == "FAIL")
                if expected == "UNKNOWN":
                    self.assertIn("G05: FAIL without a finding that defeats it (Critical or Blocker, or HIGH ending "
                                  "in STUCK or MISS), recorded as UNKNOWN", report["notes"])

    def test_severity_and_rulings_follow_the_findings(self):
        review = self.self_review(
            F01=self.finding(),
            F02=self.finding(ends="STUCK", checks=["G04", "G99"], quote="in-place apt upgrade with no snapshot",
                             path="the upgrade fails -> nothing to return to", by=["platform", "nobody"]),
            F03=self.finding(ends="OUTAGE", checks=["G10"], quote="Single-node PostgreSQL 16 on one VM"),
            F04=self.finding(severity="MEDIUM", checks=["G06"], quote="Recovery time objective: 30 minutes"))
        review["checks"].update(G03={"status": "FAIL", "reason": "same disk"},
                                G04={"status": "FAIL", "reason": "no way back"},
                                G05={"status": "FAIL", "reason": "single node"},
                                G01={"status": "PASS", "reason": "version", "quote": "PostgreSQL 16 on one VM"},
                                G09={"status": "PASS", "reason": "stated", "quote": "all requirements are traced"})
        del review["checks"]["G02"]
        report = self.check(review, depth="standard")
        found = report["findings"]
        self.assertEqual([found[i]["severity"] for i in ("F01", "F02", "F03")], ["CRITICAL", "HIGH", "HIGH"])
        self.assertEqual((found["F02"]["checks"], found["F02"]["by"]), (["G04"], ["platform"]))
        self.assertIn("F02: CRITICAL ends in STUCK, counted as HIGH", report["notes"])
        self.assertIn("F03: CRITICAL names no specific check, counted as HIGH", report["notes"])
        self.assertIn("F02: by platform, but that architect did not reply", report["notes"])
        self.assertEqual({c: report["checks"][c] for c in ("G01", "G02", "G03", "G04", "G05", "G06", "G09", "G10")},
                         {"G01": "UNKNOWN", "G02": "UNKNOWN", "G03": "FAIL", "G04": "FAIL", "G05": "UNKNOWN",
                          "G06": "PASS", "G09": "UNKNOWN", "G10": "FAIL"})
        self.assertIn("CRITICAL F01: the disk fails → data and dump are lost together", report["reasons"]["G10"])
        self.assertEqual(report["decision"], "REJECT")
        text = policy.render_self(report)
        self.assertTrue(text.startswith("### Fix first (2)"))
        self.assertIn("Verdict: do not build it as written until the 2 item(s) under Fix first are fixed.", text)
        self.assertNotIn("REJECT", text)
        self.assertLess(text.index("| 1 | line 4 `nightly pg_dump is written to the same data disk` | critical "
                                   "risk"), text.index("| 2 | line 5 `in-place apt upgrade with no snapshot` | "
                                                       "high risk"))
        self.assertIn("| 3 | line 3 `Single-node PostgreSQL 16 on one VM` | high risk", text)
        # A PASS cannot stand beside a HIGH or worse finding that names the same check.
        review = self.self_review(F01=self.finding(severity="HIGH", checks=["G05"]))
        report = self.check(review)
        self.assertEqual(report["checks"]["G05"], "UNKNOWN")
        self.assertIn("G05: PASS, but F01 names it, recorded as UNKNOWN", report["notes"])

    def test_the_written_document_is_checked_for_fixes_rows_and_kept_lines(self):
        review = self.self_review(
            F01=self.finding(fixed="shipped to a bucket in another account"),
            F02=self.finding(ends="STUCK", severity="HIGH", checks=["G04"], fixed="a snapshot is taken first",
                             quote="in-place apt upgrade with no snapshot"))
        report = self.check(review, revised=self.REVISED)
        self.assertEqual((report["findings"]["F01"]["fixed_line"], report["findings"]["F02"]["fixed_line"]), (4, None))
        self.assertIn("F02: the words in `fixed` are not in the document you wrote", report["notes"])
        self.assertEqual(report["verification"], {"needed": ["G01", "G03", "G07", "G08"], "missing": ["G08"]})
        self.assertEqual(report["revision"], {"kept": 5, "of": 6, "changed": [4]})
        self.assertEqual(report["document_sha256"], hashlib.sha256(self.REVISED.encode()).hexdigest())
        text = policy.render_self(report)
        self.assertIn("| ship dumps off the host | line 4 |", text)
        self.assertIn("| ship dumps off the host | no fix written |", text)
        self.assertIn("no row in the test table yet: needs a test", text)
        self.assertNotIn("revision: fix written", text)
        # A revision that rewrites the design lists every original line that is gone, the first few in the answer.
        rewritten = "\n".join(f"Line {n} of a rewritten design." for n in range(1, 30))
        long_design = "\n".join(f"Decision {n} is stated here." for n in range(1, 21)) + "\n" + self.DESIGN
        report = self.check(self.self_review(), design=long_design, revised=rewritten)
        self.assertEqual(report["revision"]["kept"], 0)
        self.assertEqual(report["revision"]["changed"][:3] + report["revision"]["changed"][-1:], [1, 2, 3, 27])
        self.assertNotIn("original lines kept", policy.render_self(report))
        # A revision that copies every line says so without a list.
        same = self.check(self.self_review(), revised=self.DESIGN + "\n| G08 | approvals | recorded |\n")
        self.assertEqual(same["revision"], {"kept": 6, "of": 6, "changed": []})
        self.assertNotIn("original lines kept", policy.render_self(same))
        # A plan judges the document it wrote: the rows are looked for there, and nothing was revised.
        plan = self.check(self.self_review(), mode="plan", design=self.REVISED + "| G08 | approvals | recorded |\n")
        self.assertEqual((plan["verification"]["missing"], plan["revision"]), ([], None))
        self.assertNotIn("no verification row yet", policy.render_self(plan))
        # A row may name its check in plain words, in either language, so the document needs no codes.
        for row in ("| External changes and approval records | change tickets | approved |",
                    "| 외부 시스템 변경 및 승인 이력 | 변경 티켓 | 승인됨 |"):
            named = self.check(self.self_review(), mode="plan", design=self.REVISED + row + "\n")
            self.assertEqual(named["verification"]["missing"], [])
        shortened = self.check(self.self_review(), mode="plan", design=self.REVISED + "| approvals | tickets | ok |\n")
        self.assertEqual(shortened["verification"]["missing"], ["G08"])
        # A row named after what is tested is found through the words the check's `quote` copies from it.
        plain = self.self_review()
        plain["checks"]["G08"] = {"status": "UNKNOWN", "reason": "built later", "quote": "firewall change ticket opened"}
        found = self.check(plain, mode="plan", design=self.REVISED + "| firewall change ticket opened | ticket | ok |\n")
        self.assertEqual(found["verification"]["missing"], [])
        # Words too few to ground a PASS still show which row is meant; fewer than four characters do not.
        plain["checks"]["G08"]["quote"] = "로그인 응답 헤더"
        short = self.check(plain, mode="plan", design=self.REVISED + "| 쿠키 설정 확인 | 로그인 응답 헤더 | HttpOnly |\n")
        self.assertEqual(short["verification"]["missing"], [])
        plain["checks"]["G08"]["quote"] = "ok"
        tiny = self.check(plain, mode="plan", design=self.REVISED + "| approvals | tickets | ok |\n")
        self.assertEqual(tiny["verification"]["missing"], ["G08"])
        # A plan's answer says what has no row in the principal's words, not by the check's name.
        answer = policy.render_self(tiny, "ko")
        self.assertIn("- 테스트 표에 아직 행이 없음: built later", answer)
        self.assertNotIn("외부 시스템 변경 및 승인 이력", answer)

    def test_labelled_requirements_are_traced_and_sound_choices_kept(self):
        design = ("# Cache\n\n- R1: writes survive the loss of one zone.\n- R2: only the app may connect.\n"
                  "- C01: failover finishes within 30 seconds.\n\n"
                  "Persistence is RDB snapshots every 10 minutes, with appendonly no.\n"
                  "Replicas: one in each of three zones, min-replicas-to-write 2.\n"
                  "Monitoring: Prometheus scrapes every 30 seconds.\n")
        review = self.self_review(
            F01=self.finding(ends="OUTAGE", severity="CRITICAL", checks=["G05"],
                             quote="min-replicas-to-write 2", path="one replica is lost -> writes stop"))
        review["requirements"] = {"R1": {"status": "MISS", "findings": ["F01"]},
                                  "R2": {"status": "MET", "quote": "only the app may connect"},
                                  "C01": {"status": "MET", "quote": "failover is instant"},
                                  "R9": {"status": "MET", "quote": "only the app may connect"}}
        review["sound"] = [{"quote": "RDB snapshots every 10 minutes, with appendonly no", "why": "the RPO allows it"},
                           {"quote": "min-replicas-to-write 2", "why": "wrong"},
                           {"quote": "not in the design at all", "why": "x"}]
        revised = design.replace("min-replicas-to-write 2", "min-replicas-to-write 1")
        report = self.check(review, design=design, revised=revised)
        self.assertEqual(report["requirements"]["R1"], {"status": "MISS", "line": None, "findings": ["F01"],
                                                     "defined": 3, "text": "writes survive the loss of one zone."})
        self.assertEqual((report["requirements"]["R2"]["line"], report["requirements"]["R2"]["revised_line"]), (4, 4))
        self.assertEqual(report["requirements"]["C01"]["status"], "GAP")
        self.assertEqual(report["untraced"], [])
        self.assertIn("C01: MET without words from the design, recorded as GAP", report["notes"])
        self.assertIn("requirements: R9 is not labelled in the design, ignored", report["notes"])
        self.assertEqual([(s["line"], s["kept"]) for s in report["sound"]], [(7, True)])
        self.assertIn("sound 2: line 8 also carries F01, which is HIGH or worse, so it is not listed as sound",
                      report["notes"])
        self.assertIn("sound 3: the quote is not in the design, ignored", report["notes"])
        self.assertEqual(report["examined"]["of"], 6)
        self.assertEqual(report["examined"]["not_cited"], [9])  # a traced requirement's own line counts
        text = policy.render_self(report)
        self.assertIn("| R1 writes survive the loss of one zone. | not met (#1) | no fix written |", text)
        self.assertIn("| R2 only the app may connect. | met, line 4 | kept, line 4 |", text)
        self.assertIn("| C01 failover finishes within 30 seconds. | not in the design | — |", text)
        self.assertIn("### Kept on purpose (1)\n- line 7: the RPO allows it", text)
        review["sound"].append({"quote": "Prometheus scrapes every 30 seconds", "why": "enough for alerts"})
        changed = self.check(review, design=design, revised=revised.replace("every 30 seconds", "every 60 seconds"))
        self.assertIn("(changed in the document)", policy.render_self(changed))
        # An ID the review leaves out is listed as not traced.
        del review["requirements"]["R2"]
        self.assertEqual(self.check(review, design=design)["untraced"], ["R2"])

    def test_a_plan_answer_leads_with_the_design_and_what_the_user_decides(self):
        document = ("# Internal API database\n\n## Summary\nPostgreSQL 16 with Patroni on three VMs, 4 vCPU and 16 GiB each.\n"
                    "Backups: pgBackRest to object storage in another account, restored monthly.\n"
                    "| Test | Passes when |\n|---|---|\n| version compatibility (G01) | supported pair |\n"
                    "| restore rehearsal (G03) | within 30 minutes |\n| claims (G07) | sourced |\n"
                    "| approvals (G08) | recorded |\n")
        review = self.self_review(F01=self.finding(
            ends="LOSS", severity="MEDIUM", checks=["G03"], quote="restored monthly",
            path="a bad backup -> found only at the monthly restore", fix="verify each backup daily"))
        del review["checks"]["G10"]
        review["checks"]["G02"] = {"status": "UNKNOWN", "reason": "the recovery time, to confirm with the DBA"}
        review["checks"]["G06"] = {"status": "UNKNOWN", "reason": "`asked`"}  # a question asks it: not repeated
        review["checks"]["G07"] = {"status": "UNKNOWN", "reason": "the CA rollout, for the user (asked)"}
        review["dropped"] = [
            {"by": "reliability", "what": "dumps on the data disk", "why": "the document ships them off the host",
             "fixed": "pgBackRest to object storage in another account"},
            {"by": "network", "what": "a VIP on one node", "why": "the document uses no VIP", "fixed": "keepalived"},
            {"by": "security", "what": "a public listener", "why": "not applicable"},
            {"by": "network", "what": "Dumps on the data disk", "why": "the same path found twice",
             "fixed": "pgBackRest to object storage in another account"},
            # Other words, the same fixing line: one path for the reader, not two.
            {"by": "security", "what": "a lost host takes the only copy", "why": "as above",
             "fixed": "pgBackRest to object storage in another account"}]
        review["decisions"] = [{"what": "PostgreSQL 16 with Patroni on three VMs", "quote": "Patroni on three VMs"},
                               {"what": "nightly backups", "quote": "words that are not there"},
                               "postgresql 16 with patroni on three vms"]
        review["next_steps"] = ["Stage 2: a standby in a second rack when the data passes 200 GB",
                                {"what": "Security: TLS between the app and the database", "quote": "Backups: pgBackRest"}, 7]
        review["questions"] = [{"ask": "How large is the data?", "default": "under 500 GB",
                                "if_not": "bigger disks and a longer restore"}]
        review["architects"] = ["reliability", "network", "security"]
        report = self.check(review, mode="plan", depth="standard", design=document)
        self.assertEqual((report["checks"]["G10"], report["decision"]), ("PASS", "CONDITIONAL"))
        self.assertFalse([note for note in report["notes"] if note.startswith("G10")])  # derived, not adjusted
        self.assertEqual([d.get("fixed_line") for d in report["dropped"]], [5, None, None, 5, 5])
        self.assertNotIn("fixed_line", report["dropped"][2])
        self.assertIn("dropped 2: the words in `fixed` are not in the document", report["notes"])
        # A decision given twice is kept once; next steps are read like decisions, plain strings included.
        self.assertEqual(report["decisions"], [{"what": "PostgreSQL 16 with Patroni on three VMs", "line": 4},
                                               {"what": "nightly backups", "line": None}])
        self.assertEqual(report["next_steps"], [
            {"what": "Stage 2: a standby in a second rack when the data passes 200 GB", "line": None},
            {"what": "Security: TLS between the app and the database", "line": 5}])
        self.assertIn("next step 3: needs `what`, ignored", report["notes"])
        paths = {"document": "/work/db-design.md", "report": "/scratch/report.json"}
        text = policy.render_self(report, "ko", paths)
        lines = text.splitlines()
        self.assertEqual(lines[0], "설계 문서: /work/db-design.md")
        # The check record stays in the scratch directory; the next step is its own paragraph.
        self.assertNotIn("검사 기록", text)
        self.assertNotIn("/scratch/report.json", text)
        self.assertEqual(lines[-3:], ["판단: 위 기본값과 남은 위험을 받아들이면 이 단계를 만들어도 됩니다. 자동으로 한 "
                                      "검토이므로 운영을 맡을 사람이 최종 확인해야 합니다.", "",
                                      "다음 단계: 위 질문에 답해 주시면 문서를 고칩니다. 직접 고친 뒤 다시 검토받으려면 "
                                      "`/infra-team review /work/db-design.md`를 보내세요."])
        # The next step names the command the way the user typed it.
        typed = policy.render_self(report, "ko", dict(paths, command="/infra-team:infra-team"))
        self.assertIn("`/infra-team:infra-team review /work/db-design.md`", typed)
        # Only the path whose countermeasure words were found is shown as designed out.
        self.assertLess(text.index("### 구성 요약"), text.index("### 설계에 미리 반영한 위험 (1)"))
        self.assertNotIn("a lost host takes the only copy", text)
        self.assertNotIn("검토 팀", text)
        # What is left to confirm reads in plain words, without the check names.
        # Only what the team left open; a PASS the script set to UNKNOWN for a missing quote stays in the record.
        self.assertIn("### 확인 필요 사항 (1)\n- the recovery time, to confirm with the DBA\n", text)
        self.assertNotIn("- specified", text)
        self.assertNotIn("최소 권한 및 보안 설정", text)
        # Questions come before the later stages and security steps, and those before the risks left.
        self.assertLess(text.index("### 정해 주셔야 할 것"), text.index("### 다음 단계와 보안 강화 (2)"))
        self.assertLess(text.index("### 다음 단계와 보안 강화 (2)"), text.index("### 남은 위험"))
        self.assertIn("- Security: TLS between the app and the database\n", text)
        self.assertNotIn("a VIP on one node", text)
        # The summary reads plainly; the decisions' lines stay in the record.
        self.assertIn("- PostgreSQL 16 with Patroni on three VMs\n- nightly backups\n", text)
        self.assertEqual(report["decisions"][0]["line"], 4)
        # A newcomer reads the plan: the document carries the lines, the answer does not.
        self.assertIn("- dumps on the data disk ⇒ the document ships them off the host\n", text)
        self.assertNotIn("5행", text)
        self.assertIn("- How large is the data? — 기본값: under 500 GB — 다르면: bigger disks and a longer restore", text)
        self.assertIn("- #1 위험도 중간: a bad backup → found only at the monthly restore. 대책: verify each backup "
                      "daily\n", text)
        # 3.2.5: a newcomer reads no English decision word and no review label in a plan's answer.
        self.assertNotIn("CONDITIONAL", text)
        self.assertNotIn("중간 · ", text)
        # The status line says in plain words what the check was and was not, without the breakdown or notes.
        self.assertIn("판단: 위 기본값과 남은 위험을 받아들이면 이 단계를 만들어도 됩니다. 자동으로 한 검토이므로 "
                      "운영을 맡을 사람이 최종 확인해야 합니다.\n",
                      text)
        self.assertNotIn("조정된 판정", text)
        # A plan opens with the design, not a verdict; the decision and its meaning close the answer.
        self.assertNotIn("CONDITIONAL:", text.split("팀 자체 검토")[0])
        self.assertIsNone(re.search(r"(?<![\w-])(G\d{2}|P-[A-Z0-9]+-\d{2}|F\d{2})(?![\w-])", text))
        # Every question is shown: the user cannot answer one kept only in a scratch file.
        many = dict(review, questions=[{"ask": f"Question {n}?", "default": "", "if_not": ""} for n in range(7)])
        asked = policy.render_self(self.check(many, mode="plan", depth="standard", design=document), "en", paths)
        self.assertIn("### For you to decide (7)\n- Question 0?\n", asked)
        self.assertIn("- Question 6?\n", asked)
        self.assertNotIn("Check record", asked)
        self.assertEqual(policy._short("Any object can be regenerated by re-running CI for its commit", 60),
                         "Any object can be regenerated by re-running CI for its…")
        # A Critical finding still derives a failed G10, without a note, and a REJECT plan says so in its verdict.
        review["findings"]["F02"] = self.finding(quote="Patroni on three VMs", checks=["G05"],
                                                 ends="OUTAGE", path="one VM fails -> no quorum")
        rejected = self.check(review, mode="plan", depth="standard", design=document)
        self.assertEqual((rejected["checks"]["G10"], rejected["decision"]), ("FAIL", "REJECT"))
        self.assertFalse([note for note in rejected["notes"] if note.startswith("G10")])
        rejected_text = policy.render_self(rejected, "en", paths)
        self.assertNotIn("REJECT", rejected_text)
        self.assertIn("Verdict: fix the remaining risks that end in loss or exposure first.", rejected_text)

    def test_a_requirement_whose_fix_needs_the_user_is_not_shown_as_fixed(self):
        design = "# Cache\n\n- R1: writes survive the loss of one zone.\nReplicas: min-replicas-to-write 2.\n"
        review = self.self_review(F01=self.finding(
            ends="MISS", severity="HIGH", checks=["G05"], quote="min-replicas-to-write 2",
            path="a zone is lost -> writes stop", fix="min-replicas-to-write 1, accepting a lost write",
            fixed="min-replicas-to-write 1", open="Keep writes during a zone loss, or never lose an acknowledged write?"))
        review["requirements"] = {"R1": {"status": "MISS", "findings": ["F01"]}}
        report = self.check(review, design=design, revised=design.replace("write 2", "write 1"))
        text = policy.render_self(report)
        self.assertIn("| R1 writes survive the loss of one zone. | not met (#1) | needs your decision |", text)
        self.assertIn("- Keep writes during a zone loss, or never lose an acknowledged write? (remaining risk #1 below)", text)
        self.assertNotIn("need your decision", text)
        named = policy.render_self(report, "en", {"document": "/work/cache-revised.md", "report": "/s/report.json"})
        self.assertEqual(named.splitlines()[:3], ["Revised design: /work/cache-revised.md", "", "### Fix first (1)"])
        self.assertIn("Verdict: fix the 1 item(s) under Fix first before building.", named)

    def test_the_checker_reads_what_a_model_writes_and_finds_the_fix_where_it_is(self):
        design = ("# Cache\n\n- **R1**: writes survive the loss of one zone.\n### R2 — Backups are kept for 30 days.\n"
                  "Backups of the database are written to the same disk as the data.\nUpgrades replace nodes in place.\n")
        revised = ("# Cache\n\n| Where | New value | Why |\n|---|---|---|\n"
                   "| line 5 | Backups are shipped to object storage in another account | disk loss |\n\n"
                   "- **R1**: writes survive the loss of one zone.\n### R2 — Backups are kept for 30 days.\n"
                   "Backups of the database are written to the same disk as the data.\nUpgrades replace nodes in place.\n")
        review = self.self_review(F01=self.finding(
            quote="Backups of the database are written to the same disk as the data",
            fixed="Backups are shipped to object storage in another account"),
            F02=self.finding(ends="STUCK", severity="HIGH", checks=["G04"], quote="Upgrades replace nodes in place",
                             path="an upgrade fails -> no way back", assumes="the second node fails too"))
        review["checks"]["G10"] = {"status": "UNKNOWN", "reason": "unsure"}
        review["questions"] = ["Is one zone enough?", 7]
        review["decisions"] = ["Redis with Sentinel"]
        review["requirements"] = {"R1": {"status": "GAP"}, "R2": {"status": "GAP"}}
        report = self.check(review, design=design, revised=revised)
        # The fix is only in the change table, not where the body still keeps the old line.
        self.assertIsNone(report["findings"]["F01"]["fixed_line"])
        # An assumed STUCK on a stated line is MEDIUM, like an assumed loss.
        self.assertEqual(report["findings"]["F02"]["severity"], "MEDIUM")
        # G10 follows from the findings even when the review rules it.
        self.assertEqual(report["checks"]["G10"], "FAIL")
        self.assertEqual(report["questions"], [{"ask": "Is one zone enough?", "default": "", "if_not": ""}])
        self.assertIn("question 2: needs `ask`, ignored", report["notes"])
        self.assertEqual(report["decisions"], [{"what": "Redis with Sentinel", "line": None}])
        self.assertEqual((report["requirements"]["R1"]["text"], report["requirements"]["R2"]["text"]),
                         ("writes survive the loss of one zone.", "Backups are kept for 30 days."))

    def run_cli(self, *arguments, data=None):
        script = ROOT / "skills" / "infra-team" / "scripts" / "policy.py"
        return subprocess.run([sys.executable, "-B", str(script), *arguments], input=data, capture_output=True,
                              text=True, encoding="utf-8")

    def test_selfcheck_cli_saves_and_prints(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "review.json").write_text(json.dumps(self.self_review(F01=self.finding())), encoding="utf-8")
            (folder / "design.md").write_bytes(self.DESIGN.replace("\n", "\r\n").encode())
            base = ["selfcheck", "review", "--depth", "quick", "--profile", "kubernetes",
                    "--input", str(folder / "review.json"), "--save", str(folder / "report.json")]
            missing = self.run_cli(*base)
            self.assertEqual(missing.returncode, policy.EXIT_ERROR)
            self.assertIn("Pass --design", missing.stderr)
            done = self.run_cli(*base, "--design", str(folder / "design.md"))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("| 1 | line 4 `nightly pg_dump is written to the same data disk` |", done.stdout)
            self.assertNotIn("Check record", done.stdout)
            # No revision was written, so the reviewed design itself is named, on the first line.
            self.assertEqual(done.stdout.splitlines()[0], f"Design reviewed: {(folder / 'design.md').resolve()}")
            self.assertTrue(done.stdout.rstrip().splitlines()[-1].startswith("Next: to have the document reviewed again after editing it, send "))
            self.assertTrue((folder / "report.json").is_file())  # saved, only not named in the answer
            version = self.run_cli("version")
            self.assertEqual(version.returncode, 0, version.stderr)
            self.assertRegex(version.stdout, r"^infra-team \d+\.\d+\.\d+ · Python 3\.")
            saved = json.loads((folder / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["design_sha256"], hashlib.sha256(self.DESIGN.encode()).hexdigest())
            self.assertIn("P-K8S-01", saved["checks"])
            (folder / "review.json").write_text(json.dumps(self.self_review(F01=self.finding(quote="not in it at all"))),
                                                encoding="utf-8")
            bad = self.run_cli(*base, "--design", str(folder / "design.md"))
            self.assertEqual(bad.returncode, policy.EXIT_ERROR)
            self.assertIn("F01: the quote is not in the design", bad.stderr)
            self.assertIn("do not read policy.py", bad.stderr)

    def test_a_build_names_its_files_and_they_are_checked_before_the_answer(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            review = self.self_review()
            review["decisions"] = [f"decision {n}" for n in range(1, 7)]
            review["next_steps"] = [f"stage 2 step {n}" for n in range(1, 6)]
            review["questions"] = [{"ask": f"Question {n}?", "default": f"default {n}"} for n in range(1, 7)]
            (folder / "review.json").write_text(json.dumps(review), encoding="utf-8")
            (folder / "design.md").write_text(self.REVISED + "| G08 | approvals | recorded |\n", encoding="utf-8")
            (folder / "server.py").write_text("import json\n\ndef main():\n    return json.dumps({})\n", encoding="utf-8")
            (folder / "settings.json").write_text('{"port": 8080}\n', encoding="utf-8")
            (folder / "compose.yaml").write_text("services:\n  app:\n    image: python:3.13-slim\n", encoding="utf-8")
            (folder / "Dockerfile").write_text("FROM python:3.13-slim\nCOPY server.py /app/\n", encoding="utf-8")
            (folder / "index.html").write_text(
                '<!doctype html>\n<title>t</title>\n<script type="application/json">{"a": 1}</script>\n'
                "<script>\nconst a = 1;\n</script>\n", encoding="utf-8")
            base = ["selfcheck", "plan", "--depth", "quick", "--lang", "ko", "--input", str(folder / "review.json"),
                    "--design", str(folder / "design.md"), "--save", str(folder / "report.json")]
            names = ("server.py", "settings.json", "compose.yaml", "Dockerfile", "index.html")
            built = ["--built", *[str(folder / name) for name in names]]
            done = self.run_cli(*base, *built)
            self.assertEqual(done.returncode, 0, done.stderr)
            saved = json.loads((folder / "report.json").read_text(encoding="utf-8"))
            self.assertEqual((saved["built"]["files"], saved["built"]["unparsed"][0]), (5, "Dockerfile"))
            self.assertIn("만든 파일 5개 검사: 모두 끝까지 작성됨, ", done.stdout)
            self.assertIn("실행해 보지는 않았음.", done.stdout)
            # A build's answer shows the start of each list and says the document holds the rest.
            self.assertIn("- decision 4", done.stdout)
            self.assertNotIn("- decision 5", done.stdout)
            self.assertIn("- Question 3?", done.stdout)
            self.assertNotIn("- Question 4?", done.stdout)
            self.assertIn("외 3건은 문서에 적은 기본값으로 만들었음", done.stdout)
            self.assertIn("- stage 2 step 3", done.stdout)
            self.assertIn("외 2건은 문서에 있음", done.stdout)
            # With the build's own test named, the script runs it once and the line says so.
            (folder / "test_server.py").write_text(
                "import unittest\nimport server\n\n\nclass T(unittest.TestCase):\n"
                "    def test_main(self):\n        self.assertEqual(server.main(), '{}')\n", encoding="utf-8")
            tested = [*built, str(folder / "test_server.py"), "--test", str(folder / "test_server.py")]
            ran = self.run_cli(*base, *tested)
            self.assertEqual(ran.returncode, 0, ran.stderr)
            self.assertIn("자동 시험 1개를 통과했습니다", ran.stdout)
            self.assertNotIn("실행해 보지는 않았음", ran.stdout)
            (folder / "server.py").write_text("import json\n\ndef main():\n    return json.dumps([])\n", encoding="utf-8")
            red = self.run_cli(*base, *tested)
            self.assertIn("Product check failed:", red.stdout)
            self.assertIn("Tests: 1 of 1 failed", red.stdout)
            self.assertNotIn("구성 요약", red.stdout)
            (folder / "server.py").write_text("import json\n\ndef main():\n    return json.dumps({})\n", encoding="utf-8")
            # 3.2.1: a test already in the product's folder, which this build did not write, is run too.
            kept = self.run_cli(*base, *built, "--test", str(folder / "test_server.py"))
            self.assertEqual(kept.returncode, 0, kept.stderr)
            self.assertIn("자동 시험 1개를 통과했습니다", kept.stdout)
            away = self.run_cli(*base, *built, "--test", str(folder / "other" / "test_server.py"))
            self.assertEqual(away.returncode, policy.EXIT_ERROR)
            self.assertIn("--test must be a test file in the folder of the --built files", away.stderr)
            # A plan, with no files named, lists everything as before.
            plan = self.run_cli(*base)
            self.assertIn("- Question 6?", plan.stdout)
            self.assertNotIn("만든 파일", plan.stdout)
            # A file that is missing, still one line long or does not parse stops the answer and names the line.
            (folder / "server.py").write_text("import json\n\ndef main(:\n    return 1\n", encoding="utf-8")
            (folder / "settings.json").write_text('{"port": 8080,}\n', encoding="utf-8")
            (folder / "compose.yaml").write_text("services:\n", encoding="utf-8")
            (folder / "index.html").write_text(
                '<!doctype html>\n<script type="application/json">{"a": }</script>\n', encoding="utf-8")
            broken = self.run_cli(*base, *built, str(folder / "absent.js"))
            self.assertEqual(broken.returncode, 0, broken.stderr)
            self.assertTrue(broken.stdout.startswith("Product check failed:"), broken.stdout)
            self.assertNotIn("구성 요약", broken.stdout)
            if sys.version_info >= (3, 11):
                self.assertIn("server.py: line 3: ", broken.stdout)
            self.assertIn("settings.json: line 1: ", broken.stdout)
            self.assertIn("compose.yaml: still holds only its first line", broken.stdout)
            self.assertIn("index.html: line 2: ", broken.stdout)
            self.assertIn("absent.js: not written", broken.stdout)
            self.assertIn("then run the same command again", broken.stdout)

    @unittest.skipUnless(policy.shutil.which("node"), "node is not installed")
    def test_scripts_are_parsed_with_node_and_never_run(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            marker = folder / "ran.txt"
            (folder / "app.js").write_text(
                f"require('fs').writeFileSync({json.dumps(str(marker))}, 'x');\nconst a = 1;\n", encoding="utf-8")
            (folder / "page.html").write_text(
                "<!doctype html>\n<h1>t</h1>\n<script>\nconst a = 1;\nfunction (\n</script>\n", encoding="utf-8")
            (folder / "module.html").write_text(
                '<!doctype html>\n<script type="module">\nexport const a = await Promise.resolve(1);\n</script>\n',
                encoding="utf-8")
            result, problems = policy.check_built([folder / "app.js", folder / "page.html", folder / "module.html"])
            self.assertEqual((result["parsed"], result["unparsed"]), (2, []))
            self.assertEqual(len(problems), 1)
            self.assertIn("page.html: line 5: ", problems[0])
            self.assertFalse(marker.exists())

    def test_a_page_that_looks_up_an_element_it_does_not_have_is_caught(self):
        page = ('<label for="name">n</label><input id="name" aria-describedby="name-err hint">\n'
                '<p id="name-err"></p><ul id="list"></ul>\n'
                '<script>\nconst list = document.getElementById("list");\n'
                "const gone = document.getElementById('lst');\nrow.id = \"q-\" + n;\n"
                'document.getElementById("q-3"); document.querySelector("#total"); if (row.id === "x") {}\n</script>\n')
        missing, judged = policy.page_references(page)
        self.assertTrue(judged)
        self.assertEqual([(line, message.split('"')[1]) for line, message in missing],
                         [(1, "hint"), (5, "lst"), (7, "total")])
        # An attribute of the page's own, such as data-error-for, is no lookup, and a script it loads may make elements.
        self.assertEqual(policy.page_references('<p data-error-for="plate"></p>'), ([], True))
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "page.html"
            page.write_text('<dialog aria-labelledby="t"></dialog><script src="app.js"></script>', encoding="utf-8")
            self.assertEqual(len(policy.page_file_references(page)[0]), 1)
            (Path(directory) / "app.js").write_text("h('h2', { id: 't' }, title)", encoding="utf-8")
            self.assertEqual(policy.page_file_references(page), ([], True))
        # An id built with no fixed start cannot be followed, so nothing is claimed about the page.
        # 4.2.0: an id handed to a helper that makes the element is one; the check named it as missing in two builds.
        dialog = '<dialog id="dlg" aria-labelledby="dlgT"></dialog><script>%s</script>'
        for script in ("h('h2',{id:'dlgT'},title)", 'h("h2", {class: "t", id: "dlgT"}, title)',
                       "const field=(name,text)=>h('h2',{id:name},text);field('dlgT','Title')"):
            self.assertEqual(policy.page_references(dialog % script), ([], True), script)
        for script in ("h('h2',{id:'dlgTitle'},title)", "const field=name=>h('h2',{id:name});field('other')", ""):
            self.assertEqual([message for _, message in policy.page_references(dialog % script)[0]],
                             ['the page looks up "dlgT" but no element has that id'], script)
        self.assertEqual(policy.page_references('<script>item.id = next; document.getElementById("x")</script>'),
                         ([], False))

    def test_built_runs_the_builds_own_test_once_and_gives_the_answer_line(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            (folder / "page.html").write_text(
                '<!doctype html>\n<p id="out"></p>\n<script>\ndocument.getElementById("out").textContent = "1";\n'
                "</script>\n", encoding="utf-8")
            test = folder / "test_app.py"
            test.write_text("import unittest\nimport app\n\n\nclass T(unittest.TestCase):\n"
                            "    def test_add(self):\n        self.assertEqual(app.add(1, 2), 3)\n\n"
                            "    def test_zero(self):\n        self.assertEqual(app.add(0, 0), 0)\n", encoding="utf-8")
            files = [str(folder / name) for name in ("app.py", "page.html", "test_app.py")]
            passed = self.run_cli("built", "--lang", "ko", "--test", str(test), *files)
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertIn("Product check passed: 3 files", passed.stdout)
            self.assertIn("Tests: 2 passed", passed.stdout)
            self.assertIn("확인: 자동 시험 2개를 통과했습니다. 브라우저로 열어 보지는 않았습니다.",
                          passed.stdout)
            self.assertFalse((folder / "__pycache__").exists())
            # A failing test prints what failed in place of the line, with exit 0: a result to act on, not an error.
            (folder / "app.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
            failed = self.run_cli("built", "--test", str(test), *files)
            self.assertEqual(failed.returncode, 0, failed.stderr)
            self.assertIn("Product check failed:", failed.stdout)
            self.assertIn("Tests: 1 of 2 failed", failed.stdout)
            self.assertIn("AssertionError", failed.stdout)
            self.assertIn("run the same command once more", failed.stdout)
            self.assertNotIn("Give this line", failed.stdout)
            # A page that looks up a missing element fails the check, and its test is still run.
            (folder / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            (folder / "page.html").write_text(
                '<!doctype html>\n<p id="out"></p>\n<script>\ndocument.getElementById("total").textContent = "1";\n'
                "</script>\n", encoding="utf-8")
            broken = self.run_cli("built", "--test", str(test), *files)
            self.assertIn('page.html: line 4: the page looks up "total"', broken.stdout)
            self.assertIn("Tests: 2 passed", broken.stdout)
            # A test already in the product's folder is run too, one from another folder is not.
            kept = self.run_cli("built", "--test", str(test), files[0])
            self.assertEqual(kept.returncode, 0, kept.stderr)
            self.assertIn("Tests: 2 passed", kept.stdout)
            other = self.run_cli("built", "--test", str(folder / "sub" / "elsewhere.py"), files[0])
            self.assertEqual(other.returncode, policy.EXIT_ERROR)
            self.assertIn("--test must be a test file in the folder of the files listed", other.stderr)
            alone = self.run_cli("built", files[0])
            self.assertIn("it has no test file to run", alone.stdout)
            # A design's files have no page and no test: nothing is said about either.
            compose = folder / "compose.yaml"
            compose.write_text("services:\n  app:\n    image: app:1\n", encoding="utf-8")
            applied = self.run_cli("built", str(compose))
            self.assertIn("Checked: every file is complete", applied.stdout)
            self.assertIn("Nothing was started or applied.", applied.stdout)
            self.assertNotIn("browser", applied.stdout)
            # Nor when a script the design installs is among them; a program on its own is still a build.
            both = self.run_cli("built", str(compose), files[0])
            self.assertIn("Nothing was started or applied.", both.stdout)
            self.assertNotIn("test file", both.stdout)

    def test_a_test_that_hangs_is_stopped(self):
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "test_slow.py"
            test.write_text("import time\nimport unittest\n\n\nclass T(unittest.TestCase):\n"
                            "    def test_slow(self):\n        time.sleep(30)\n", encoding="utf-8")
            limit, policy.TEST_TIMEOUT = policy.TEST_TIMEOUT, 1
            try:
                result = policy.run_product_test(test)
            finally:
                policy.TEST_TIMEOUT = limit
        self.assertTrue(result["ran"])
        self.assertFalse(result["ok"])
        self.assertLess(result["seconds"], 10)
        self.assertIn("did not finish", result["tail"])

    @unittest.skipUnless(policy.shutil.which("node"), "node is not installed")
    def test_a_node_test_file_is_run_with_node(self):
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "app.test.mjs"
            test.write_text("import test from 'node:test';\nimport assert from 'node:assert';\n"
                            "test('one', () => assert.equal(1, 1));\ntest('two', () => assert.equal(2, 2));\n",
                            encoding="utf-8")
            result = policy.run_product_test(test)
            self.assertEqual((result["ok"], result["passed"], result["failed"]), (True, 2, 0))
            test.write_text("import test from 'node:test';\nimport assert from 'node:assert';\n"
                            "test('one', () => assert.equal(1, 2));\n", encoding="utf-8")
            result = policy.run_product_test(test)
            self.assertEqual((result["ok"], result["failed"]), (False, 1))

    def test_selfcheck_reads_one_object_on_stdin_and_writes_nothing(self):
        bundle = {"review": self.self_review(), "design_text": self.DESIGN.replace("\n", "\r\n"),
                  "revised_text": self.REVISED}
        with tempfile.TemporaryDirectory() as directory:
            done = subprocess.run([sys.executable, "-B", str(ROOT / "skills/infra-team/scripts/policy.py"),
                                   "selfcheck", "review", "--depth", "quick", "--input", "-", "--save", "-"],
                                  input=json.dumps(bundle), capture_output=True, text=True, encoding="utf-8",
                                  cwd=directory)
            self.assertEqual(os.listdir(directory), [])
        self.assertEqual(done.returncode, 0, done.stderr)
        printed = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual(printed["design_sha256"], hashlib.sha256(self.DESIGN.encode()).hexdigest())
        self.assertEqual(printed["revision"], {"kept": 5, "of": 6, "changed": [4]})
        bad = self.run_cli("selfcheck", "review", "--input", "-", "--save", "-", data=json.dumps({"review": {}}))
        self.assertEqual(bad.returncode, policy.EXIT_ERROR)
        self.assertIn("design_text", bad.stderr)

    def test_a_deep_review_is_judged_on_the_auditors_evidence(self):
        _, audit = self.files(passing_report())
        review = self.self_review(F01=self.finding(fixed="shipped to a bucket in another account"))
        review["architects"] = ["platform", "reliability"]
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name, item in (("review", review), ("audit", audit)):
                (folder / f"{name}.json").write_text(json.dumps(item), encoding="utf-8")
            (folder / "design.md").write_bytes(self.DESIGN.encode("utf-8"))
            (folder / "design-revised.md").write_bytes(self.REVISED.encode("utf-8"))
            base = ["assemble", "review", "--input", str(folder / "review.json"), "--design",
                    str(folder / "design.md"), "--revised", str(folder / "design-revised.md"), "--audit-run", "a1"]
            none = self.run_cli(*base, "--save", str(folder / "report.json"))
            self.assertEqual(none.returncode, policy.EXIT_ERROR)
            self.assertIn("Pass --audit", none.stderr)
            first = self.run_cli(*base, "--audit", str(folder / "audit.json"), "--save", str(folder / "report.json"))
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("Findings (principal; quotes checked against the design):", first.stdout)
            self.assertIn("- F01 CRITICAL LOSS [G03] line 4 (reliability)", first.stdout)
            saved = json.loads((folder / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(os.listdir(directory)),
                             ["audit.json", "design-revised.md", "design.md", "report.json", "review.json"])
            digest = policy.file_digest(folder / "design.md")
        self.assertEqual((saved["routing"], saved["depth"], saved["coverage"]), (2, "deep", "lenses"))
        self.assertEqual(saved["lenses"], ["principal", *policy.DESIGNERS[1:]])
        self.assertEqual(saved["design_runs"], {"infra-principal-architect": "self"})
        self.assertEqual(saved["audit"]["run_id"], "a1")
        own = saved["self_review"]
        self.assertEqual((own["architects"], own["findings"]["F01"]["line"], own["findings"]["F01"]["fixed_line"]),
                         (["platform", "reliability"], 4, 4))
        # The auditor did not reach G03, so the principal's Critical finding counts as HIGH and decides nothing.
        self.assertEqual(saved["risks"]["F01"]["downgraded_from"], "CRITICAL")
        self.assertNotIn("FAIL", policy.decision(saved, "default", digest)["checks"].values())
        self.assertEqual(policy.decision(saved, "default", digest)["decision"], saved["reported_decision"])
        bundle = {"review": review, "audit": audit, "design_text": self.DESIGN.replace("\n", "\r\n")}
        second = self.run_cli("assemble", "review", "--input", "-", "--audit-run", "a1", "--save", "-",
                              data=json.dumps(bundle))
        self.assertEqual(second.returncode, 0, second.stderr)
        printed = json.loads(second.stdout.strip().splitlines()[-1])
        self.assertEqual(printed["snapshot"], hashlib.sha256(self.DESIGN.encode()).hexdigest())
        third = self.run_cli("assemble", "review", "--input", "-", "--audit-run", "a1", "--save", "-",
                             data=json.dumps(dict(bundle, audit=[])))
        self.assertEqual(third.returncode, policy.EXIT_ERROR)
        self.assertIn("do not read policy.py", third.stderr)
        same = self.run_cli("assemble", "review", "--input", "-", "--audit-run", "self", "--save", "-",
                            data=json.dumps(bundle))
        self.assertEqual(same.returncode, policy.EXIT_ERROR)
        self.assertIn("distinct run IDs", same.stderr)



class NewerVersionTests(unittest.TestCase):
    """A session keeps the plugin folder it started with, so an update applies only in a new session."""

    def make(self, root, running, installed):
        skill = root / "plugins" / "cache" / "infra-team" / "infra-team" / running / "skills" / "infra-team"
        skill.mkdir(parents=True)
        (root / "plugins" / "installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"infra-team@infra-team": [{"scope": "user", "version": installed}]}}),
            encoding="utf-8")
        return skill

    def test_an_older_session_is_told_a_newer_version_is_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(policy.newer_installed(self.make(Path(tmp), "3.0.3", "3.0.10")), "3.0.10")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(policy.newer_installed(self.make(Path(tmp), "3.0.8", "3.0.8")))
        # A script install or a repository checkout is not a plugin folder and says nothing.
        self.assertIsNone(policy.newer_installed(Path(policy.SKILL)))
        self.assertIn("새 세션에서 실행하면", policy.LABELS["ko"]["newer"])
