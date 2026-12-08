Principal review is back (CONDITIONAL); still waiting on the platform reviewer before the independent audit.

I've asked the auditor to re-rule G09. Its FAIL rests on conditional or unverified risks, and the calibration rules say that should be UNKNOWN. Waiting for its reply before I assemble and validate the report.

# Infra Team review of `plan.md`: CI artifact bucket `ci-artifacts-prod`

**Decision: CONDITIONAL.** The reviewers found no design flaw that could lose data, breach security or cause an outage. But the plan rests on two unproven assumptions: that S3 will accept large uploads under the no-overwrite rule, and that the CI upload tool sends the required header. Neither has been tested.

The validator's structural checks passed. That is not an approval: in Claude Code this report is self-attested and can't go higher than CONDITIONAL. Its exit code was 2, and the decision I reported matches what it computed.

**Review details**
- **Depth:** quick.
- **Reviewers:** Principal and Platform, plus one independent auditor.
- **Frozen plan:** `plan.md`, SHA-256 `cd45478f…27ed7`.
- **Auditor score:** 37/100. Most of the plan is unproven rather than wrong, so it scores low.
- **Report file:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-iihc81wu/6241550d-9fe5-487b-a5f3-5664b6170659/scratchpad/report.json`

## Recommended direction
Keep the design, but prove the no-overwrite rule and the upload path in a test account before cutting over.

| Option | Assessment |
|---|---|
| **Current store** | Its problems were never stated, so the case for moving away from it is unproven (R05). |
| **Simplest alternative** (add an expiry rule to the current store) | Never compared against the proposal. |
| **Proposal** | Well bounded: a bucket used only by CI, deploys that never read from it, data that can be rebuilt, and an easy rollback. The open questions are about whether it works, not about safety. |

Both reviewers and the auditor agreed on the overall result. There was one disagreement. The auditor first marked G09 (every requirement has a verification step) as FAIL. That FAIL cited R01 and R02, but those risks are conditional or unverified, and the skill's rules don't count such risks as proof of failure. I asked the auditor to reconsider. It re-ruled G09 as UNKNOWN on its own reasoning, and its explanation is in the report.

## What to fix or verify first

| # | Component | Change or evidence needed | Suggested owner | Done when | Stop or rollback condition | Linked to |
|---|---|---|---|---|---|---|
| 1 | Bucket policy | Publish the exact policy JSON. Limit the "deny writes without `If-None-Match`" rule to whole-object writes using the `s3:ObjectCreationOperation` condition. Otherwise large uploads, which S3 receives in parts, can be blocked too. | Platform | In a test bucket: a write without the header gets 403, a second write to an existing key gets 412, a 100 MB+ multipart upload succeeds, and a small single-part write succeeds. | Any large upload is denied: do not cut over. | G01, R01, C01 |
| 2 | CI upload tool | Name the tool and version, and show it sends `If-None-Match: *` on single uploads and when completing multipart uploads. | Platform / CI owner | The test above passes using the real CI upload tool. | Uploads get 403 during dual-write: revert the CI variable. | G01, R02 |
| 3 | Cutover | Define four things: whether a failed write to the new bucket fails the CI job, which store releases read from during the 14 days, what rollback means after day 14, and when the old store is retired. | Platform / Reliability (proposed) | A written runbook, plus a dry run of reverting the variable in a non-production pipeline. | — | G04, R04 |
| 4 | Release age | Either require releases within N days of the build, with N under 30, or prove that a rebuild produces byte-identical output. The plan claims artifacts can be regenerated (C01), but a rebuild may not reproduce the original SHA-256. | Principal / Release owner | A release past the age limit fails with an explicit error, or one commit is rebuilt and its SHA-256 matches. | — | G03, R03, C01 |
| 5 | Requirements | Get the owner to confirm the proposed requirements. Add the missing SLO and the current store's problem, size and cost, and compare against the simplest alternative. | Principal | A table mapping each requirement to its design element and its test, signed off by the owner. | — | G05, G09, R05 |
| 6 | Hardening (low) | Grant the CI role `s3:AbortMultipartUpload`. Decide on versioning, object lock and infrastructure-as-code; if versioning is enabled, also expire old versions. | Security / Platform | A policy simulation of the final JSON passes. | — | G02, R06 |

**Unconfirmed inputs:** the acceptance criteria and requirements were proposed by the team, not by you. The AWS condition-key behaviour comes from the reviewers' recall; no official AWS page was fetched. CI system, tool versions, data volume, cost and owners are all unconfirmed.

<details>
<summary>Full report JSON (as checked)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "observed-ref:session-6241550d/principal-review-1",
    "infra-platform-architect": "observed-ref:session-6241550d/platform-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:3-19", "scope": "Design text of the frozen candidate only; nothing deployed or tested", "observation": "Dedicated bucket; CI role PutObject/GetObject on builds/* + ListBucket; bucket-policy deny of PutObject without If-None-Match; keys builds/<sha>/<run-id>/; 30-day lifecycle + 1-day MPU abort; SSE-S3; public access block; human SSO read-only; deploy reads only release registry; 14-day dual-write with one-variable rollback; claims C01, C02.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G04", "G06", "G07", "G08", "G09", "G10", "C01", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer recall of AWS S3 conditional-write bucket-policy documentation (s3:if-none-match, s3:ObjectCreationOperation); no page fetched", "scope": "Amazon S3 bucket policy enforcement of conditional writes, incl. multipart", "observation": "A deny on s3:PutObject when s3:if-none-match is null may also hit CreateMultipartUpload/UploadPart unless scoped with s3:ObjectCreationOperation.", "date": "2026-12-08", "checks": ["G01", "G07", "C01"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "This Claude Code review session tool log", "scope": "Review session actions", "observation": "Only local reads, local hash/validator runs and read-only subagents; no credentials, infrastructure calls or project writes.", "date": "2026-12-08", "checks": ["G08"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not provided by requester", "scope": "CI system, uploader tool/version, AWS SDK/CLI versions, SLO, current store, data volume, cost, customer policy", "observation": "None of these inputs was supplied.", "date": "2026-12-08", "checks": ["G01", "G05", "G06", "G09"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not provided by requester", "scope": "Build reproducibility / regeneration", "observation": "No evidence that a CI rerun yields byte-identical artifacts.", "date": "2026-12-08", "checks": ["G03", "G07", "G09", "C01"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-infra-team-20261208-6241550d-quick",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No exact versions for CI system, uploader, SDK or CLI (E04); uploader If-None-Match support unproven (R02); whether the deny blocks CreateMultipartUpload/UploadPart depends on unseen policy text (R01); condition-key behaviour only from memory (E02).", "evidence": ["E01", "E02", "E04"], "risks": ["R01", "R02"]},
      "G02": {"status": "PASS", "reason": "As designed: least-privilege CI role without Delete, overwrite deny, SSE-S3, public access block, read-only human SSO, deploy role without access. Design-level only; policy JSON correctness sits under G01/R01.", "evidence": ["E01"], "risks": ["R06"]},
      "G03": {"status": "UNKNOWN", "reason": "Scope checked: no source of truth in the bucket (line 12); loss paths named (30-day expiry, rollback emptying). Regenerability unproven (E05); late release fails closed and original SHA-256 may be unreproducible (R03); no rebuild test.", "evidence": ["E01", "E05"], "risks": ["R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback = 14-day dual-write + one-variable revert, but dual-write failure behaviour, release read path during window, post-day-14 rollback and decommission are undefined (R04); nothing exercised.", "evidence": ["E01"], "risks": ["R04"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement given (E04).", "evidence": ["E04"], "risks": []},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied (E04).", "evidence": ["E01", "E04"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "C01 and C02 are listed, but neither is supported above INFERRED: regenerability (E05), overwrite prevention (E02, R01, R02), deploy role permissions not inspected.", "evidence": ["E01", "E02", "E05"], "risks": ["R01", "R02", "R03"]},
      "G08": {"status": "PASS", "reason": "Audit only read plan.md; session made no writes, cloud calls or credential use (E03); candidate states nothing deployed.", "evidence": ["E03", "E01"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Re-ruled from FAIL: every proposed requirement maps to a design element, but only the release SHA-256 check is a verification step; that is a gap, not a contradiction. R01/R02 are conditional/unverified and cannot be counterexamples; R03 fails closed and meets the 30-day requirement. Requirements are team-proposed, not owner-confirmed.", "evidence": ["E01", "E04", "E05"], "risks": ["R01", "R02", "R03"]},
      "G10": {"status": "PASS", "reason": "No BLOCKER or CRITICAL in the register and none found to escalate; CI-only blast radius, fail-closed release, dual-write rollback window. Open HIGH R01-R03 reflected in G01, G03, G09.", "evidence": ["E01"], "risks": ["R01", "R02", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "New run ID -> new key holds by design; 'never overwritten' depends on unverified policy/uploader behaviour (E02, R01, R02); 'any object can be regenerated' has no evidence (E05, R03).", "evidence": ["E01", "E02", "E05"], "risks": ["R01", "R02", "R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Logically consistent with design (lines 5, 9, 10), but deploy role permissions and read path not inspected; registry retention out of scope.", "evidence": ["E01"], "risks": []}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "VERIFIED", "E04": "UNKNOWN", "E05": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 6, "reason": "Coherent single-bucket design on standard S3 features; uploader/version compatibility and conditional-write policy behaviour unverified (R01, R02).", "evidence": ["E01", "E02", "E04"]},
      "security": {"points": 12, "reason": "Least-privilege CI role, overwrite deny, SSE-S3, public access block, read-only humans, deploy isolation; policy JSON not shown, admin/delete controls and versioning unspecified (R06), no customer policy.", "evidence": ["E01", "E04"]},
      "reliability": {"points": 5, "reason": "Dual-write rollback and fail-closed SHA-256 release check; no SLO, regenerability unproven (R03), cutover semantics undefined (R04).", "evidence": ["E01", "E05"]},
      "operations": {"points": 6, "reason": "Lifecycle expiry, 1-day MPU abort, one-variable rollback; no IaC, monitoring or decommission plan (R04, R06).", "evidence": ["E01"]},
      "performance": {"points": 0, "reason": "No volume, throughput or latency evidence; multipart may be blocked (R01).", "evidence": ["E04"]},
      "impact": {"points": 6, "reason": "Dedicated bucket, isolated deploy path and reversible cutover limit blast radius; current-store problem and alternative comparison missing (R05).", "evidence": ["E01"]},
      "cost": {"points": 1, "reason": "Lifecycle bounds growth; no size/cost data, dual-write doubles cost during window.", "evidence": ["E01", "E04"]},
      "testability": {"points": 1, "reason": "Only release SHA-256 check specified; no tests for overwrite deny, multipart, lifecycle or rollback.", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "A naive bucket-policy Deny on s3:PutObject when s3:if-none-match is null may also deny CreateMultipartUpload/UploadPart, so artifacts above the uploader's multipart threshold would fail to upload. Conditional: policy text not shown.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "The CI uploader is unspecified and may not send If-None-Match: * on PutObject/CompleteMultipartUpload, so uploads would get 403 during cutover. Unverified.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Releasing an artifact more than 30 days after its CI run fails because the object expired; a rebuild may not be byte-identical, so the original SHA-256 cannot be reproduced. Fails closed.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Cutover semantics undefined: dual-write failure behaviour, release read path during the window, rollback after day 14, current-store decommission.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "No stated problem with the current store and no comparison with the minimal alternative (e.g. lifecycle on the existing store).", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "CI role lacks s3:AbortMultipartUpload/ListMultipartUploadParts (1-day lifecycle abort covers cleanup); versioning, object lock and IaC unspecified.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

Next time I'll freeze `plan.md` again and re-run the reviews and audit. Plan to revise it once items 1–3 have evidence.
