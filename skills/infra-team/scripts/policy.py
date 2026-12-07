#!/usr/bin/env python3
"""Route reviews and check a structured decision without changing any files."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
GATES = {
    "G01": ("필수 구성 및 버전 호환성", {"VERIFIED", "DOCUMENTED"}),
    "G02": ("최소 권한 및 보안 설정", {"VERIFIED", "DOCUMENTED"}),
    "G03": ("데이터 유실 방지 및 복구 가능성", {"VERIFIED"}),
    "G04": ("업그레이드 실패 복구 및 롤백", {"VERIFIED", "DOCUMENTED"}),
    "G05": ("필수 가용성 및 장애 허용 요구", {"VERIFIED", "DOCUMENTED"}),
    "G06": ("고객 보안 및 네트워크 정책", {"VERIFIED", "DOCUMENTED"}),
    "G07": ("핵심 기술 주장별 근거", {"VERIFIED", "DOCUMENTED"}),
    "G08": ("외부 시스템 변경 및 승인 이력", {"VERIFIED"}),
    "G09": ("필수 기능 및 운영 요구 추적", {"VERIFIED", "DOCUMENTED"}),
    "G10": ("미해결 Critical 및 Blocker 위험", {"VERIFIED"}),
}
RUBRIC = {
    "feasibility": 20, "security": 20, "reliability": 15, "operations": 15,
    "performance": 10, "impact": 10, "cost": 5, "testability": 5,
}
PROFILE_NAMES = ("default", "air-gapped", "financial", "kubernetes", "ai-infrastructure")
DESIGNERS = ("principal", "platform", "network", "security", "reliability")
# Principal consolidates every mode. The remaining designers run in a parallel batch.
MODES = {
    "plan": (("platform",), ("network", "reliability"), "architecture.md"),
    "review": (("platform",), ("security", "reliability"), "review-report.md"),
    "audit": (("security",), ("network", "reliability"), "threat-model.md"),
    "compare": ((), ("platform", "reliability"), "adr.md"),
    "migration": (("platform", "reliability"), ("network", "security"), "migration-plan.md"),
    "incident": (("reliability",), ("platform", "network"), "incident.md"),
    "validate": (("platform",), ("security", "reliability"), "review-report.md"),
}
SPECIALISTS = ("gpu", "database", "storage", "cloud", "cryptography", "cost")
AUDITOR = "infra-design-auditor"
EVIDENCE_SOURCES = {
    "VERIFIED": {"test", "inspection"},
    "DOCUMENTED": {"official", "upstream", "customer_policy"},
    "INFERRED": {"analysis"},
    "UNKNOWN": {"unavailable"},
    "CONTRADICTED": {"test", "inspection", "official", "upstream", "customer_policy"},
}
SNAPSHOT = re.compile(r"[0-9a-f]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def unique_strings(values):
    return (isinstance(values, list) and all(map(string, values))
            and len(values) == len(set(values)))


def distinct_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(stream):
    return json.load(stream, object_pairs_hook=distinct_object)


def profile(name):
    require(name in PROFILE_NAMES, f"Unsupported profile: {name}")
    with (SKILL / "profiles" / f"{name}.json").open(encoding="utf-8") as stream:
        return read_json(stream)


def route(mode, depth, profile_name, specialists=()):
    quick, standard, template = MODES[mode]
    selected = set(quick)
    if depth != "quick":
        selected.update(standard)
    if depth == "deep":
        selected.update(DESIGNERS[1:])
    selected.update(profile(profile_name)["reviewers"])
    return {
        "mode": mode, "depth": depth, "profile": profile_name,
        "coordinator": "infra-principal-architect",
        "parallel": [f"infra-{role}-architect" for role in (*DESIGNERS[1:], *SPECIALISTS)
                     if role in selected or role in specialists],
        "after_candidate": AUDITOR,
        "templates": list(dict.fromkeys((template, "review-report.md", "risk-register.md"))),
    }


def validate_evidence(items, check_ids):
    require(isinstance(items, dict), "evidence must be an object keyed by ID")
    for evidence_id, item in items.items():
        require(string(evidence_id) and isinstance(item, dict), "Evidence records require an ID and an object")
        classification = item.get("class")
        require(isinstance(classification, str) and classification in EVIDENCE_SOURCES,
                f"{evidence_id}: Invalid evidence class")
        require(item.get("source_type") in EVIDENCE_SOURCES[classification],
                f"{evidence_id}: Evidence class and source_type disagree")
        for field in ("locator", "scope", "observation"):
            require(string(item.get(field)), f"{evidence_id}: {field} is required")
        ids = item.get("checks")
        require(unique_strings(ids) and ids and set(ids) <= check_ids,
                f"{evidence_id}: Valid checks are required")
        dt.date.fromisoformat(item.get("date", ""))
        if item["source_type"] == "test":
            require(item.get("outcome") in ("PASS", "FAIL"), f"{evidence_id}: An observed test outcome is required")
            require(item["outcome"] != "FAIL" or classification == "CONTRADICTED",
                    f"{evidence_id}: Record failed tests as CONTRADICTED")
        require(not (classification == "CONTRADICTED" and item.get("outcome") == "PASS"),
                f"{evidence_id}: Counterevidence and test outcome disagree")


def assess_check(check_id, entry, accepted, evidence, test_required):
    if entry is None:
        return "UNKNOWN"
    require(isinstance(entry, dict), f"{check_id}: A check object is required")
    status, ids = entry.get("status"), entry.get("evidence")
    require(status in ("PASS", "FAIL", "UNKNOWN"), f"{check_id}: Expected PASS, FAIL or UNKNOWN")
    require(string(entry.get("reason")), f"{check_id}: A check reason is required")
    require(unique_strings(ids) and set(ids) <= evidence.keys(), f"{check_id}: Invalid evidence IDs")
    for evidence_id in ids:
        require(check_id in evidence[evidence_id]["checks"], f"{check_id}: Evidence applies to a different check")
    if status != "PASS":
        return status
    for evidence_id in ids:
        item = evidence[evidence_id]
        if item["class"] in accepted and (not test_required or item["source_type"] == "test"):
            return "PASS"
    return "UNKNOWN"


def score_report(scoring, evidence):
    if scoring is None:
        return None
    require(isinstance(scoring, dict) and scoring.keys() == RUBRIC.keys(),
            "All eight score items are required")
    total = 0
    for key, limit in RUBRIC.items():
        item = scoring[key]
        require(isinstance(item, dict), f"{key}: A score item object is required")
        points, ids = item.get("points"), item.get("evidence")
        require(type(points) is int and 0 <= points <= limit, f"{key}: Expected an integer from 0 to {limit}")
        require(string(item.get("reason")), f"{key}: A score reason is required")
        require(unique_strings(ids) and set(ids) <= evidence.keys(), f"{key}: Invalid evidence IDs")
        require(points == 0 or any(evidence[i]["class"] in {"VERIFIED", "DOCUMENTED", "INFERRED"}
                                   for i in ids), f"{key}: A positive score requires evidence")
        total += points
    return total


def decision(report, profile_name, candidate_digest=None):
    require(isinstance(report, dict) and type(report.get("schema_version")) is int
            and report["schema_version"] == 1, "Expected schema_version 1")
    require(report.get("profile") == profile_name, "Report profile differs from requested profile")
    require(report.get("mode") in MODES and report.get("depth") in ("quick", "standard", "deep"),
            "Invalid mode or depth")
    snapshot = report.get("snapshot")
    require(isinstance(snapshot, str) and SNAPSHOT.fullmatch(snapshot), "Candidate SHA-256 is required")
    require(candidate_digest is None or candidate_digest == snapshot, "Candidate file SHA-256 mismatch")
    designers = report.get("design_runs")
    require(isinstance(designers, dict) and unique_strings(list(designers.values())),
            "Distinct design run IDs by role are required")
    persistent = report.get("persistent_data")
    require("persistent_data" in report and (persistent is None or type(persistent) is bool),
            "persistent_data must be true, false or null")
    primary_claims = report.get("critical_claims")
    require(unique_strings(primary_claims) and all(re.fullmatch(r"C[0-9]{2,}", c)
                                                   for c in primary_claims),
            "critical_claims must be a list of unique C01-format IDs")
    checks = dict(GATES)
    test_required = {"G03"} if persistent is True else set()
    for setting in profile(profile_name)["checks"]:
        checks[setting["id"]] = (setting["description"], set(setting["accepted"]))
        if setting.get("test"):
            test_required.add(setting["id"])
    checks.update({claim: ("핵심 기술 주장", GATES["G07"][1]) for claim in primary_claims})

    evidence = report.get("evidence")
    validate_evidence(evidence, set(checks))
    specialists = report.get("specialists")
    require(unique_strings(specialists) and set(specialists) <= set(SPECIALISTS), "Invalid specialist list")
    plan = route(report["mode"], report["depth"], profile_name, specialists)
    required_roles = {plan["coordinator"], *plan["parallel"]}
    require(designers.keys() <= required_roles, "Completed reviewer is outside the selected route")
    blockers = [f"Incomplete review: {role}" for role in sorted(required_roles - designers.keys())]
    if candidate_digest is None:
        blockers.append("Candidate file SHA-256 unverified")
    audit = report.get("audit")
    audit_checks = {}
    if audit is None:
        blockers.append("Independent audit incomplete")
    else:
        require(isinstance(audit, dict), "Expected an audit object")
        require(audit.get("role") == AUDITOR and string(audit.get("run_id"))
                and audit["run_id"] not in designers.values(), "Invalid audit role or independent run ID")
        require(audit.get("snapshot") == snapshot, "Audit snapshot mismatch")
        audit_checks = audit.get("checks")
        require(isinstance(audit_checks, dict) and set(audit_checks) <= checks.keys(),
                "Unknown audit check")
        require(all(isinstance(entry, dict) for entry in audit_checks.values()),
                "Audit checks must be objects")

    contradicted = {check for item in evidence.values() if item["class"] == "CONTRADICTED"
                    for check in item["checks"]}
    statuses = {}
    for check_id, (_, accepted) in checks.items():
        status = assess_check(check_id, audit_checks.get(check_id), accepted, evidence,
                              check_id in test_required)
        statuses[check_id] = "FAIL" if check_id in contradicted else status
    if persistent is None and statuses["G03"] == "PASS":
        statuses["G03"] = "UNKNOWN"
    claim_statuses = [statuses[claim] for claim in primary_claims]
    if "FAIL" in claim_statuses:
        statuses["G07"] = "FAIL"
    elif statuses["G07"] == "PASS" and (not claim_statuses or "UNKNOWN" in claim_statuses):
        statuses["G07"] = "UNKNOWN"

    risks = report.get("risks")
    require(isinstance(risks, dict), "risks must be an object keyed by ID")
    for risk_id, item in risks.items():
        require(string(risk_id) and isinstance(item, dict), "Risk records require an ID and an object")
        require(item.get("severity") in ("BLOCKER", "CRITICAL", "HIGH", "MEDIUM", "LOW"),
                f"{risk_id}: Invalid risk severity")
        require(item.get("status") in ("OPEN", "CLOSED") and string(item.get("description")),
                f"{risk_id}: Risk status and description are required")
        if item["severity"] in ("BLOCKER", "CRITICAL"):
            ids = item.get("closure_evidence", [])
            require(unique_strings(ids) and set(ids) <= evidence.keys(), f"{risk_id}: Invalid closure evidence")
            if item["status"] != "CLOSED" or not any(
                evidence[i]["class"] == "VERIFIED" and "G10" in evidence[i]["checks"]
                for i in ids
            ):
                statuses["G10"] = "FAIL"

    total = score_report(report.get("score"), evidence)
    computed = "APPROVE"
    if "FAIL" in statuses.values():
        computed = "REJECT"
    elif blockers or "UNKNOWN" in statuses.values():
        computed = "CONDITIONAL"
    return {
        "decision": computed, "checks": statuses, "blockers": blockers, "score": total,
        "reported_decision_matches": report.get("reported_decision") == computed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    routing = commands.add_parser("route")
    routing.add_argument("mode", choices=MODES)
    routing.add_argument("--depth", choices=("quick", "standard", "deep"), default="standard")
    routing.add_argument("--profile", choices=PROFILE_NAMES, default="default")
    routing.add_argument("--specialist", choices=SPECIALISTS, action="append", default=[])
    check = commands.add_parser("check")
    check.add_argument("report", help="JSON path or - for stdin")
    check.add_argument("--profile", choices=PROFILE_NAMES, required=True)
    check.add_argument("--candidate", type=Path, help="Frozen candidate file required for APPROVE")
    args = parser.parse_args()
    try:
        if args.command == "route":
            result = route(args.mode, args.depth, args.profile, args.specialist)
            code = 0
        else:
            if args.report == "-":
                report = read_json(sys.stdin)
            else:
                with Path(args.report).open(encoding="utf-8") as stream:
                    report = read_json(stream)
            candidate_digest = None
            if args.candidate is not None:
                with args.candidate.open("rb") as stream:
                    candidate_digest = hashlib.file_digest(stream, "sha256").hexdigest()
            result = decision(report, args.profile, candidate_digest)
            code = (1 if not result["reported_decision_matches"] else
                    {"APPROVE": 0, "CONDITIONAL": 2, "REJECT": 3}[result["decision"]])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return code
    except (OSError, ValueError, TypeError) as error:
        print(f"Validation error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
