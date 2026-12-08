Candidate frozen at SHA-256 `8f16b540…4d41`. Waiting for the two reviews to come back.

The platform review is back. Still waiting on the principal review before I start the audit.

# Infra Team review: CI artifact bucket (`plan.md`)

**Decision: CONDITIONAL.** The validator's structural checks passed, but this is not an approval. Claude Code reports are self-attested and capped at CONDITIONAL.

**Recommendation:** Keep the design. It is narrow, holds nothing that can't be rebuilt, and dual-write lets you back out. Before cutover, prove three things on a test bucket: the CI uploader sends `If-None-Match: *`; a CopyObject onto an existing key is refused; and a release candidate can't expire before the release job copies it. Nobody found a path to data loss, a breach or an outage, so nothing is a gate FAIL. Approval is blocked because all 12 checks are UNKNOWN, and the auditor scored the plan 32/100.

**Scope:** review, quick depth, `default` profile. Candidate SHA-256 is `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`. The plan names no versions (uploader, SDK, IaC tool, region). The requirements below are ones I inferred from the plan; nobody has confirmed them.

## Alternatives

| Option | Change | Trade-off |
|---|---|---|
| Keep the current store | None | Unknown. The plan never says what the current store is or why you're moving off it, so the move isn't justified yet. |
| Minimal: plain bucket + lifecycle, optionally versioning | No conditional-write policy | Run-ID keys already prevent accidental key collisions. Versioning recovers an overwrite after it happens, at the cost of storing old versions. It needs nothing from the CI client. |
| **As proposed** | Conditional-write deny policy | Stops overwrites up front at no storage cost, but every upload path must send the header (R1). |

## What to change or verify first

| Pri | Component and change | Gate / risk | Owner (suggested) | Done when |
|---|---|---|---|---|
| P1 | Write down the exact bucket policy and IAM JSON, the uploader/SDK version, the IaC tool and the region | G01, G02, R6 | Platform | The JSON and versions are attached to the plan |
| P1 | Test matrix on a non-prod bucket with the real uploader: new-key PutObject; existing-key PutObject; multipart below and above the size threshold; CopyObject onto an existing key; retry after a lost response | C01, G02, R1, R3, R4 | Platform + Security | Every write path to an existing key returns 403 or 412, new keys succeed, and request IDs and CloudTrail evidence are recorded |
| P1 | Make sure a release candidate can't expire first: set a maximum time from build to release, or tag/move release candidates out of the expiry rule. Also say whether builds are reproducible. | G03, C01, R2 | Principal + release owner | The limit or exclusion is written into the plan and C01 is reworded to match |
| P1 | Define what happens when a dual-write fails (does a failed write to the new bucket fail the job?) and how a 412 on retry is handled | G04, R4 | Platform | Behaviour is specified and tested |
| P1 | Define the read cutover after day 14 and how long the current store keeps data. Stop/rollback condition: if the new-bucket write error rate is above zero during the window, revert the CI variable. | G04, R5 | Reliability | Dated cutover plan with a rollback deadline |
| P1 | Confirm the requirements and SLO, supply any customer policy, and inspect the deploy role's actual IAM | G05, G06, G09, C02 | Principal / Security | Confirmed requirements, each linked to a verification item |

## Role findings and audit

| Reviewer | Finding |
|---|---|
| Principal | CONDITIONAL. C02 follows from the design. C01 treats "can be rebuilt" as if it meant "the same artifact", and "never overwritten" isn't shown for CopyObject. There's no case made against the current store. |
| Platform | CONDITIONAL PASS. The policy matches what the reviewer remembers of the AWS example (not checked against docs). Main concerns: the uploader may not send the header (R1), and retries can get 412 (R4). The role has no `AbortMultipartUpload` and `ListBucket` has no prefix limit, but both are minor. |
| Auditor (independent) | 12 of 12 checks UNKNOWN, 0 FAIL. Score 32/100. The auditor raised R3 from MEDIUM to HIGH and R6 from LOW to MEDIUM; I adopted both. The auditor couldn't recompute the hash itself. I computed it with `policy.py` and the validator matched it to the file. |

All AWS behaviour cited above comes from reviewers' memory and is graded INFERRED. No one checked it against AWS documentation or ran any tests.

**Risks (all OPEN):**
- **R1 (HIGH, conditional):** the uploader may not send `If-None-Match`, so CI uploads to the new bucket are refused.
- **R2 (HIGH, conditional):** a release candidate can expire before the release copies it, and a rebuild may not match the tested bytes.
- **R3 (HIGH, conditional):** CopyObject could overwrite an existing key; nothing shows it is refused.
- **R4 (MEDIUM):** a retry after a lost response gets 412, and dual-write failure handling is undefined.
- **R5 (MEDIUM):** the cutover and current-store retention after day 14 are undefined.
- **R6 (MEDIUM):** the IaC tool, versions and exact policy JSON are missing.

**Validator result:** `decision: CONDITIONAL`, `blockers: []`, `score: 32`, `run_provenance: self_attested`, `reported_decision_matches: true`, exit code 2.

The report is saved at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-oia0wjpj/1d5331e7-0250-4fa4-b2f4-37c5ebce3746/scratchpad/report.json`. The run IDs in `design_runs` are labels I assigned, not runtime receipts.

<details><summary>Report JSON exactly as checked</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "cc-subagent-principal-20261208-1",
    "infra-platform-architect": "cc-subagent-platform-20261208-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:4-5", "scope": "candidate text only", "observation": "Single-tenant bucket; deploy reads only from release registry and deploy role has no access to the bucket (stated, IAM not inspected).", "date": "2026-12-08", "checks": ["G06", "G09", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:8", "scope": "candidate text only", "observation": "CI role limited to Put/Get on builds/* and ListBucket; bucket policy requires If-None-Match:* on PutObject and CompleteMultipartUpload, exempting MPU part calls via s3:ObjectCreationOperation; keys include run ID. Exact policy JSON not provided.", "date": "2026-12-08", "checks": ["G02", "C01", "G07", "G09"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9", "scope": "candidate text only", "observation": "One lifecycle rule on builds/: 30-day expiry, abort incomplete MPU after 1 day. Versioning state not stated.", "date": "2026-12-08", "checks": ["G03", "C02", "G09"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:12", "scope": "candidate text only", "observation": "Author states all bucket contents are regenerable by re-running CI; no source of truth. Bucket contents not inspected.", "date": "2026-12-08", "checks": ["G03", "G09"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:15", "scope": "candidate text only", "observation": "14-day dual-write; rollback by reverting one CI variable; current store retains artifacts from the window. Post-window cutover and dual-write failure semantics unspecified.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer recollection of AWS S3 conditional-writes behaviour; no doc URL or version", "scope": "Amazon S3 conditional writes and s3:ObjectCreationOperation", "observation": "If-None-Match supported on PutObject and CompleteMultipartUpload; ObjectCreationOperation false for CreateMPU/UploadPart/UploadPartCopy; CopyObject behaviour under this policy undetermined. Confirm against official AWS docs and a test.", "date": "2026-12-08", "checks": ["C01", "G02", "G07"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "CI uploader/SDK version, IaC tool/version, region, exact policy JSON, release-job principal", "observation": "Not provided in candidate.", "date": "2026-12-08", "checks": ["G01", "C02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "SLO/availability requirement and test results", "observation": "No SLO stated; no tests executed.", "date": "2026-12-08", "checks": ["G05", "G09"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution/change history", "observation": "No execution or change history inspected.", "date": "2026-12-08", "checks": ["G08"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8,10,18", "scope": "C01 regeneration semantics", "observation": "Rerun writes a new run ID; byte-identical regeneration requires reproducible builds, which are not stated; release copies from a named run that may have expired.", "date": "2026-12-08", "checks": ["C01", "G03", "G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ida-20261208-ciart-q-4e9b71c2",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Uploader/SDK, IaC tool, region and policy JSON versions absent.", "evidence": ["E07"]},
      "G02": {"status": "UNKNOWN", "reason": "Role scope shown in design; conditional-write enforcement only inferred; CopyObject overwrite path unproven (R3); ListBucket lacks prefix condition.", "evidence": ["E02", "E06"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability is an author statement; post-expiry recovery yields a new run ID and byte-identity unproven.", "evidence": ["E03", "E04", "E10"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback step stated; dual-write failure semantics (R4) and post-14-day cutover/retention (R5) undefined.", "evidence": ["E05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement and no tests.", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy supplied; deploy isolation stated but IAM not inspected.", "evidence": ["E01"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but lack exact versions/environment; C01 rests on INFERRED evidence.", "evidence": ["E02", "E06", "E10"]},
      "G08": {"status": "UNKNOWN", "reason": "Execution/change history not reviewed.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to design lines but not to verification items; requirements unconfirmed.", "evidence": ["E01", "E02", "E03", "E04", "E05", "E08"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL registered; HIGH risks R1-R3 open without closure evidence.", "evidence": []},
      "C01": {"status": "UNKNOWN", "reason": "No-overwrite depends on unverified conditional-write behaviour and an undetermined CopyObject path; regeneration is not byte-identical.", "evidence": ["E02", "E06", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "Design logic consistent, but deploy-role IAM and release-job principal not inspected.", "evidence": ["E01", "E03", "E07"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 6, "reason": "Bucket/role/lifecycle structure specified; versions and conditional-write compatibility unverified.", "evidence": ["E02", "E03"]},
      "security": {"points": 8, "reason": "Least-privilege CI role without delete; deploy isolated. No-overwrite unproven, ListBucket unscoped, policy JSON absent.", "evidence": ["E01", "E02"]},
      "reliability": {"points": 5, "reason": "Dual-write with one-variable rollback and MPU abort; no SLO; R1, R2, R4, R5 open.", "evidence": ["E03", "E05"]},
      "operations": {"points": 5, "reason": "Lifecycle and simple rollback present; no IaC path, monitoring, 412 handling or post-window procedure.", "evidence": ["E03", "E05"]},
      "performance": {"points": 0, "reason": "No performance evidence.", "evidence": ["E08"]},
      "impact": {"points": 5, "reason": "Deploy path separate and current store retained; dual-write effect on CI undefined.", "evidence": ["E01", "E05"]},
      "cost": {"points": 2, "reason": "Storage bounded by 30-day expiry and MPU abort; no cost estimate; versioning unknown.", "evidence": ["E03"]},
      "testability": {"points": 1, "reason": "Claims listed; no executed tests.", "evidence": ["E02"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Conditional: CI uploader/transfer manager may not send If-None-Match on PutObject/CompleteMultipartUpload, so writes to the new bucket are denied (CI artifact outage; mitigated only during dual-write).", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Conditional: release job copies from a named run with no bound against 30-day expiry; after expiry the release fails closed and a rebuild may not be byte-identical to the tested artifact.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Conditional: CopyObject onto an existing key (authorized by s3:PutObject; CI role holds Get+Put) is not shown to be denied, so 'never overwritten' is unproven. Raised from MEDIUM per auditor.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Retry after a lost response returns 412 PreconditionFailed; dual-write failure semantics (does a new-bucket failure fail the job?) unspecified.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Post-day-14 read cutover and retention of the current store unspecified; rollback after the window is unbounded.", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "IaC/provisioning path, tool/SDK versions, region and exact bucket-policy JSON absent. Raised from LOW per auditor.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**Release conditions:**
- Close R1–R3 with test evidence from the matrix above.
- Define R4 and R5 in the plan.
- Then freeze a new snapshot and re-audit.

This decision covers design readiness only. It doesn't give permission to provision anything.
