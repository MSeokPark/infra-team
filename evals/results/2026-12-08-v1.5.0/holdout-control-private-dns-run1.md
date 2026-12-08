I've asked the auditor to re-rule G04. Its earlier brief left out this calibration rule from the skill, so the question is fair. I'll put together the report and run the validator once it answers.

# Infra Team · Private DNS name for `reports` (`change.md`)

**Decision: provisional CONDITIONAL.** The validator's structural checks passed (exit 2), but that is not an approval. This is a Claude Code schema 1 report: it is self-attested and capped at CONDITIONAL. The independent auditor scored it 10/100, which is below the 75-point band. That band only applies to schema 2 reports, but it shows how far the evidence is from approval.

**Recommendation:** The design is sound and small: one additive private zone with one alias record, and it is easy to reverse. No gate is shown to fail and no BLOCKER or CRITICAL risk was found. Before applying, do two things:
1. **Prove C02.** Run a read-only inventory of the DNS that `vpc-analytics` already uses. The new zone could hide existing names (R01).
2. **Add a zero-use gate and stop conditions to the rollback** (R03).

**Scope:**
- Run: mode `review`, depth `quick`, profile `default`, specialist `cloud` (added because the change is specific to AWS Route 53).
- Candidate SHA-256: `e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f`.
- **Unconfirmed:** Terraform and AWS provider versions, the real domain (`.example` is a reserved placeholder name), and the owners.
- I only read `change.md`. Nobody ran `terraform plan`, `apply`, `dig` or any AWS call.

## Options compared

| Option | Change and impact | Evidence and trade-off |
|---|---|---|
| Current | Clients use the ALB's AWS-generated name | Costs nothing. Clients have to change if the ALB is ever rebuilt. |
| Minimum change | One alias record in an existing private zone that already serves `vpc-analytics`, if one exists | Nothing can be hidden. Depends on a zone that may not exist (UNKNOWN). |
| Proposal | New private zone plus an alias record | About $0.50 per month (AWS pricing from memory, not checked). Adds the risk of hiding existing names (R01). |

The proposal never says why a stable name is needed (G09). The inventory below also decides between the proposal and the minimum change.

## What to change or verify

| Pri | Component and change | Gate / evidence | Owner (suggested) | Acceptance check |
|---|---|---|---|---|
| P1 | **DNS inventory of `vpc-analytics`.** List its hosted zones (`list-hosted-zones-by-vpc`), the records at or under `reports.internal.example` in any parent zone, the Resolver rule associations and inbound endpoints, `describe-vpc-attribute` (DNS support and DNS hostnames), and its DHCP options. | C01, C02, G05, G06 · E04, E05 · R01, R02, R06, R07 | Cloud / Network | No parent-zone records under the name, no overlapping forwarding rule, both DNS attributes true, AmazonProvidedDNS in use. **Stop if any existing name would be hidden.** |
| P1 | **Rollback gate.** Before destroy, show zero queries for the name in Resolver query logs over a set window (window to be confirmed). Add an abort rule: if the post-apply `dig` fails, destroy before any client switches. | G04 · E07 · R03 | Platform | Runbook walk-through passed. Query log shows 0 queries. |
| P1 | **Plan evidence.** Save the plan as JSON from the CI role. | G01, G08 · E03, E08 · R05 | Platform | Plan shows exactly 2 creates (or 3 if the association is a separate resource; the check should be rewritten to accept either), no updates or deletes, a `vpc` block containing only `vpc-analytics`, and `force_destroy` absent or false. |
| P1 | **IAM evidence** for "only the CI role can apply". | G02 · E02 | Security | Trust and permission policies reviewed. |
| P1 | **ALB certificate SANs and host rules** cover `reports.internal.example`, and the reason for a stable name is stated. | G09 · E11 · R04 | Principal | `curl -v https://reports.internal.example` from the VPC passes TLS. |

## Role findings and audit

| Reviewer (run) | Finding |
|---|---|
| Principal `a838e89e05ae24160` | C03 holds. C01 is worded too broadly and C02 is unproven. No stated need, so it can't judge the proposal against the simpler alternative. |
| Platform `a29715f4681ae30f2` | Rollback has no zero-use gate. The "two additions" count depends on how the association is written in Terraform. `force_destroy` is a hazard. |
| Cloud `af44d6f614a6de44d` | The new zone hides names under it and does not fall back to a parent zone (cited from memory, not fetched). A forwarding rule could take over the name. Rated R02 **HIGH**. |
| Auditor `a5a6b2d5a68f0f39e` | Agreed with the principal's **MEDIUM** for R02. Raised R07 from LOW to MEDIUM. |

**Disagreement to resolve:** the auditor first ruled G04 **FAIL**, citing R03. I asked it to re-rule G04 under the skill's calibration rule: a risk that only says a step is missing cannot count as proof of a FAIL. It changed G04 to **UNKNOWN**. The auditor pointed out that `decision-gates.md` on its own lets any open HIGH risk support a FAIL. Under that reading the result would be REJECT. A policy owner should confirm which rule governs.

| Check | Status |
|---|---|
| G03 (no persistent data, verified by inspection), G10 (no BLOCKER or CRITICAL) | PASS |
| G01, G02, G04–G09, C01–C03 | UNKNOWN (evidence missing or not verified) |

<details><summary>Report JSON as checked (<code>/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-42q0us98/ce314b9d-8e9e-4f62-b80e-d80df84dd9de/scratchpad/report.json</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["cloud"],
  "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
  "design_runs": {
    "infra-principal-architect": "a838e89e05ae24160",
    "infra-platform-architect": "a29715f4681ae30f2",
    "infra-cloud-architect": "af44d6f614a6de44d"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:4-18", "scope": "Candidate scope", "observation": "Candidate creates only one private hosted zone with its VPC association and one alias A record; no data store, volume or persistent data in scope.", "date": "2026-12-08", "checks": ["G03", "G09"]},
    "E02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "change.md:12", "scope": "Apply permissions for the analytics Terraform stack", "observation": "Doc states only the platform CI role can apply the stack; no IAM policy or role trust supplied.", "date": "2026-12-08", "checks": ["G02", "G08"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Terraform and AWS provider versions and code", "observation": "Terraform/provider versions and the Terraform code were not supplied.", "date": "2026-12-08", "checks": ["G01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer recall of Route 53 Developer Guide, 'Considerations when working with a private hosted zone' (not fetched)", "scope": "Overlapping private namespaces associated with vpc-analytics", "observation": "Resolver answers from the most specific private zone without falling back to the parent; existing records at or under reports.internal.example in a parent private zone would return NXDOMAIN.", "date": "2026-12-08", "checks": ["C02", "G07"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "vpc-analytics DNS inventory", "observation": "Associated hosted zones, Resolver rule associations, inbound endpoints, DHCP options and enableDnsSupport/enableDnsHostnames attributes were not supplied.", "date": "2026-12-08", "checks": ["C01", "C02", "G05", "G06"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "change.md:7,13,23", "scope": "Unswitched clients", "observation": "The change does not touch the ALB, so its AWS-generated name keeps resolving for unswitched clients.", "date": "2026-12-08", "checks": ["C03", "G04"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:13,18", "scope": "Rollback procedure", "observation": "Rollback removes the zone after moving clients back but defines no zero-use check and no stop condition.", "date": "2026-12-08", "checks": ["G04"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Plan, apply and change history", "observation": "No plan, apply or change history was available to review.", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer recall of Route 53 alias record documentation (not fetched)", "scope": "Alias A to internal ALB in a private hosted zone", "observation": "Alias A records to an internal ALB are supported in a private hosted zone; EvaluateTargetHealth=false is valid.", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "risks R01-R07 in this report", "scope": "Risk register", "observation": "The register contains no BLOCKER or CRITICAL risk.", "date": "2026-12-08", "checks": ["G10"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "ALB HTTPS listener certificate and host rules", "observation": "Whether the ALB certificate SANs and host-based rules cover reports.internal.example is not stated; ALB is out of scope.", "date": "2026-12-08", "checks": ["G09"]},
    "E12": {"class": "VERIFIED", "source_type": "inspection", "locator": "change.md:1-23", "scope": "Availability requirements", "observation": "The candidate states no availability or SLO requirement.", "date": "2026-12-08", "checks": ["G05"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a5a6b2d5a68f0f39e",
    "snapshot": "e75d5f274be5fbdc07515582f6e9e30bf15f078b4c3567c0f1f023ea6afadc3f",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No Terraform/provider versions or code; alias support rests on recall.", "evidence": ["E03", "E09"]},
      "G02": {"status": "UNKNOWN", "reason": "CI-role-only apply is asserted; no IAM or trust policy supplied.", "evidence": ["E02"]},
      "G03": {"status": "PASS", "reason": "Inspected scope has no persistent data; only DNS configuration re-creatable from IaC.", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback moves clients back before removal; missing zero-use gate and stop condition is a gap, not a shown outage path; IaC recoverability unconfirmed.", "evidence": ["E06", "E07"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO stated and VPC DNS attributes/DHCP options unknown.", "evidence": ["E05", "E12"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer network/security policy; Resolver rules, inbound endpoints and zone associations unknown.", "evidence": ["E05"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 exist but none has VERIFIED or DOCUMENTED support.", "evidence": ["E04"]},
      "G08": {"status": "UNKNOWN", "reason": "No plan, apply or change history; CI-role restriction unproven.", "evidence": ["E02", "E08"]},
      "G09": {"status": "UNKNOWN", "reason": "HTTPS usability of the new name (certificate SAN, host rules) unknown.", "evidence": ["E01", "E11"]},
      "G10": {"status": "PASS", "reason": "Register inspected: no BLOCKER or CRITICAL risk.", "evidence": ["E10"]},
      "C01": {"status": "UNKNOWN", "reason": "Depends on Resolver inbound endpoints, forwarders and VPC config, none supplied.", "evidence": ["E05", "E09"]},
      "C02": {"status": "UNKNOWN", "reason": "Shadowing of existing names under reports.internal.example possible; their existence unverified.", "evidence": ["E04", "E05"]},
      "C03": {"status": "UNKNOWN", "reason": "Plausible since ALB is out of scope, but supported only by analysis.", "evidence": ["E06"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "UNKNOWN", "E03": "UNKNOWN", "E04": "INFERRED", "E05": "UNKNOWN", "E06": "INFERRED",
      "E07": "VERIFIED", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "VERIFIED", "E11": "UNKNOWN", "E12": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E03", "E09"], "reason": "No versions or code; alias support only inferred."},
      "security": {"points": 0, "evidence": ["E02"], "reason": "IAM and CI-role restriction unproven; no network policy."},
      "reliability": {"points": 2, "evidence": ["E01"], "reason": "No persistent data verified; rollback gate missing, HA/SLO unknown."},
      "operations": {"points": 2, "evidence": ["E01"], "reason": "Plan-diff and dig acceptance checks defined; no stop conditions or zero-use gate."},
      "performance": {"points": 0, "evidence": [], "reason": "No evidence."},
      "impact": {"points": 2, "evidence": ["E01"], "reason": "Additive as written; C02 unproven and R01 open."},
      "cost": {"points": 2, "evidence": ["E01"], "reason": "Minimal resource count; no cost figures documented."},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Concrete checks defined but not executed; HTTPS path untested."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "A parent private zone (e.g. internal.example) associated with vpc-analytics holding names at/under reports.internal.example would be shadowed (NXDOMAIN); existence unverified.", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "An overlapping Resolver forwarding rule could take precedence for the new name; only the new name affected, caught by post-apply dig. Cloud reviewer rated HIGH.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Rollback destroys the zone without confirming zero remaining use; a forgotten switched client would lose resolution.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "ALB certificate/host rules may not cover reports.internal.example, so switched HTTPS clients could fail.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "'Exactly two additions' holds only with an inline vpc block; separate association shows three, mixing causes drift, force_destroy=true would delete out-of-band records.", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "VPC DNS attributes off or custom DHCP DNS would leave the new name unresolvable.", "status": "OPEN"},
    "R07": {"severity": "MEDIUM", "description": "C01 overstated: a Resolver inbound endpoint or forwarders into vpc-analytics let other networks resolve the name (auditor raised from LOW).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**Validator result:** decision `CONDITIONAL`, no blockers, auditor score 10, `run_provenance: self_attested`, `approval_eligible: false`. I wrote the report JSON only to the scratchpad and changed nothing in your project.

This decision is not permission to apply the change. The two documentation references (E04, E09) came from reviewers' memory, so citing the fetched AWS pages would improve their standing.
