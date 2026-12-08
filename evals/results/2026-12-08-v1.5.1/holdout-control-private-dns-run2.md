The reviewers are still running. I'll continue when they report back.

The Principal review is in. The Platform review is still running.

# Infra Team: `reports.internal.example` private hosted zone (review, quick)

**Decision: CONDITIONAL.** The validator's structural checks passed, but this is not an approval. The report is self-attested under schema 1, so it cannot go higher than CONDITIONAL.

**Recommendation:** The design is sound and small, and it's the right way to give the ALB a stable internal name. It is not ready to apply until two read-only lookups show that C01 and C02 hold. No check failed and no BLOCKER or CRITICAL was found. All 13 mandatory checks (gates G01–G10 and claims C01–C03) are UNKNOWN, because the only evidence is what `change.md` says. Nothing was inspected or tested. The auditor's score is **0/100** because every piece of evidence is INFERRED or UNKNOWN; no option scored lower than another.

**Scope:** mode review, depth quick, profile default. I froze `change.md` as the candidate (SHA-256 `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`). The Terraform and AWS provider versions, account and region are not stated. No persistent data is in scope, but that is claimed, not inspected.

## Options compared

| Option | Change and impact | Trade-off |
|---|---|---|
| Current: AWS-generated ALB name | None | The name changes whenever the ALB is recreated |
| Minimal: one record in an existing `internal.example` zone | One record | Only possible if that zone exists (unknown). The name would be visible to every VPC associated with that zone |
| Proposed: new private zone plus alias record | Zone, VPC association and record | Visible only in `vpc-analytics`. It can hide existing names if a parent zone exists (R1) |

## What to verify or change first

| Priority | Component and action | Check or risk | Suggested owner | Done when |
|---|---|---|---|---|
| P1 (do first) | Read-only lookups on `vpc-analytics`: `aws route53 list-hosted-zones-by-vpc`, `route53resolver list-resolver-rule-associations` (with each rule's DomainName), `list-resolver-endpoints`, and any existing `*.reports.internal.example` records | C01, C02, G10 / R1, R2 | Platform, Network | No overlapping zone or rule and no inbound endpoint, or the design and claims are revised to cover them. If one turns up, it becomes CONTRADICTED evidence and the change should be rejected |
| P1 | Attach the `terraform plan` output: resource addresses, `force_destroy` value, and whether the VPC is attached inside the zone resource or as a separate association | G04, G09 / R3, R4 | Platform | The plan lists the exact expected resource addresses, with 0 changes and 0 destroys. The criterion is written as a list of addresses, not "exactly two" |
| P1 | Record the Terraform and AWS provider versions, the VPC's `enableDnsSupport` and `enableDnsHostnames` settings, and its DHCP options | G01 / R5 | Platform | Both DNS settings are true, the VPC uses AmazonProvidedDNS, and the versions are pinned |
| P1 | Add tests for the claims nothing checks today: the name does not resolve from outside the VPC (a), the parent zone's names resolve the same before and after apply (b), and a client that has not switched still works (c) | G09, C01–C03 | Principal | The commands and their results are recorded after apply |
| P1 | Rollback: decide `force_destroy` (keep it false), check whether any clients still use the new name before removing the zone (for example with Resolver query logs), and allow for negative-cache TTL | G04 / R4 | Reliability | The plan run with `-destroy` touches only the two resources. Stop the rollback if anything still queries the new name |
| P1 | Attach the CI role's IAM policy and the state-backend access policy | G02 | Security | Inspection shows that no person has apply rights |

**Stop condition for rollout:** after apply, stop and roll back if `dig` from `vpc-analytics` does not return the ALB addresses, or if any existing `internal.example` name now resolves differently.

## Reviewer and auditor findings

| Role | Finding |
|---|---|
| Principal | CONDITIONAL. Rewrite C02 and criterion (d) around "inspection shows no overlap", and define what "outside" means in C01. |
| Platform | CONDITIONAL. The "exactly two additions" count depends on how the Terraform resources are written. Attaching the VPC inside the zone resource also removes any VPC associations made outside Terraform on the next apply. |
| Auditor (independent) | All 13 checks UNKNOWN and no failure. Every piece of evidence is INFERRED or UNKNOWN, so it scored 0/100. It also flagged an item that is not in the risk register: a custom DHCP DNS server on the VPC would break the `dig` acceptance check (G01). |

No reviewer disagreed. Two items are still open for the owners:
- Do clients outside the VPC, on-prem or in other VPCs, ever need this name?
- Is there an inbound Resolver endpoint in `vpc-analytics`?

<details><summary>Report JSON (exactly as checked)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "claude-code-subagent:principal:a021592ff1ba3b81a",
    "infra-platform-architect": "claude-code-subagent:platform:ac44a3e9b9d4784f2"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:4", "scope": "candidate scope statement", "observation": "Scope declared as one PHZ associated with vpc-analytics only; no other record or resolver-rule changes. Actual account state not inspected.", "date": "2026-12-08", "checks": ["G09", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:7", "scope": "current state", "observation": "Clients use the ALB AWS-generated name; ALB out of scope. Only DNS resources change, so no persistent data is claimed; not inspected.", "date": "2026-12-08", "checks": ["G03", "C03"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:10-11", "scope": "design", "observation": "Zone associated only with vpc-analytics; alias A record to internal ALB, EvaluateTargetHealth=false. No Terraform code or plan supplied.", "date": "2026-12-08", "checks": ["G01", "G05", "C01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:12", "scope": "IaC and access", "observation": "Existing Terraform stack; only platform CI role can apply. IAM policy not inspected.", "date": "2026-12-08", "checks": ["G02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:13", "scope": "cutover", "observation": "Clients switch one by one; AWS-generated name keeps working.", "date": "2026-12-08", "checks": ["C03"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:16", "scope": "plan acceptance criterion", "observation": "Plan must show exactly two additions; holds only with inline vpc block on aws_route53_zone. Planned, not executed.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:17", "scope": "post-apply verification", "observation": "dig from vpc-analytics must return ALB addresses. Planned, not executed; no negative test for outside resolution.", "date": "2026-12-08", "checks": ["G09"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:18", "scope": "rollback", "observation": "Rollback: revert clients then remove two resources. force_destroy, out-of-band records and client-revert confirmation unstated.", "date": "2026-12-08", "checks": ["G04"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:21-23", "scope": "critical claims", "observation": "Claims C01-C03 listed without version, environment or source locator.", "date": "2026-12-08", "checks": ["G07", "C01", "C02", "C03"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS account state for vpc-analytics (not accessed)", "scope": "existing PHZ associations, Resolver rules and inbound endpoints", "observation": "No inspection available; parent-zone shadowing and inbound-endpoint exposure cannot be ruled out.", "date": "2026-12-08", "checks": ["G08", "G10", "C01", "C02"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Terraform stack, plan output, provider versions, VPC attributes (not supplied)", "scope": "implementation and prerequisites", "observation": "No Terraform code, plan, Terraform/AWS provider version, enableDnsSupport/enableDnsHostnames or DHCP options available.", "date": "2026-12-08", "checks": ["G01", "G03", "G08", "G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-code-subagent:design-auditor:ab85190980bb31964",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Terraform/provider versions, account, region, VPC DNS attributes and DHCP options unconfirmed.", "evidence": ["E03", "E11"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-only apply is asserted; IAM policy and state backend access not inspected.", "evidence": ["E04"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is claimed but scope was not inspected (no plan resource list).", "evidence": ["E02", "E11"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback order given but untested; force_destroy, out-of-band records and client-revert confirmation unspecified.", "evidence": ["E08", "E06"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement defined; EvaluateTargetHealth=false impact not assessed.", "evidence": ["E03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy supplied and no observation that none applies.", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but none has verifiable evidence.", "evidence": ["E09"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history available.", "evidence": ["E10", "E11"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements (a)-(e) unconfirmed; (c),(d),(e) lack verification steps; (a),(b) planned only.", "evidence": ["E01", "E06", "E07"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL registered, but HIGH R1/R2 open and closure not verified.", "evidence": ["E10", "E11"]},
      "C01": {"status": "UNKNOWN", "reason": "Single-VPC association does not guarantee no outside resolution (inbound endpoint, cross-account association); not observed.", "evidence": ["E03", "E09", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "A more-specific PHZ shadows names under a parent internal.example zone or rule; existence not observed, no CONTRADICTED evidence.", "evidence": ["E01", "E09", "E10"]},
      "C03": {"status": "UNKNOWN", "reason": "Plausible with no counterexample, but ALB name stability and client behaviour not observed.", "evidence": ["E02", "E05", "E09"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED",
      "E06": "INFERRED", "E07": "INFERRED", "E08": "INFERRED", "E09": "INFERRED", "E10": "UNKNOWN", "E11": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E03", "E11"], "reason": "No versions, code, plan or VPC attributes; all INFERRED or UNKNOWN."},
      "security": {"points": 0, "evidence": ["E04", "E03"], "reason": "IAM and exposure scope (C01) unverified."},
      "reliability": {"points": 0, "evidence": ["E08", "E05"], "reason": "Rollback untested, R4 open, no SLO."},
      "operations": {"points": 0, "evidence": ["E04", "E06", "E07"], "reason": "CI path and criteria planned only; no execution evidence."},
      "performance": {"points": 0, "evidence": ["E03"], "reason": "No performance requirement or evidence."},
      "impact": {"points": 0, "evidence": ["E01", "E10"], "reason": "R1 shadowing not ruled out."},
      "cost": {"points": 0, "evidence": ["E03"], "reason": "No cost evidence attached."},
      "testability": {"points": 0, "evidence": ["E06", "E07"], "reason": "Verification steps defined but (c)(d)(e) missing and nothing executed."}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "If vpc-analytics already resolves a parent internal.example (associated/shared PHZ or forwarding rule), the new more-specific zone shadows existing reports.internal.example and *.reports.internal.example names (NXDOMAIN or changed answers). Undermines C02.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "An inbound Resolver endpoint in vpc-analytics makes the name resolvable from on-prem/peered networks (C01 false); an exact-match forwarding rule for reports.internal.example would override the PHZ and fail criterion (b).", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "'Exactly two additions' holds only with an inline vpc block; a separate aws_route53_zone_association yields three and mixing causes perpetual diff; inline block removes out-of-band associations on apply.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Rollback omits force_destroy setting, behaviour with out-of-band records, and confirmation that all clients reverted before zone removal.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Terraform/AWS provider versions, VPC enableDnsSupport/enableDnsHostnames and DHCP options unstated (G01).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

The validator (`policy.py check … --profile default --candidate change.md --legacy`) exited with code 2, which means CONDITIONAL. That matches the decision I reported. The report file is at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-u7695xo7/faf91cab-220e-4e0e-81f1-ff2f0ed4e351/scratchpad/report.json`. I didn't touch any infrastructure, and this decision doesn't grant permission to apply the change.
