The three reviews (principal, platform, storage) are running in parallel on the frozen plan (SHA-256 `cd45478f…27ed7`). After they return I'll write the risk register and send it to the independent auditor.

The platform review is in: CONDITIONAL, with three HIGH risks (multipart vs. the conditional-write bucket policy, run-ID reuse on retry, and fail-open dual-write) and nothing in the design as written that would lose data. The principal and storage reviews are still running.

The principal review is in: also CONDITIONAL, with no BLOCKER or CRITICAL. It raises a HIGH risk that a CI run older than 30 days can no longer be released, and notes the plan doesn't say what the current store is or why it's being replaced. Waiting on the storage review.

# Infra review of `plan.md` (S3 bucket `ci-artifacts-prod` for CI artifacts)

**Decision: CONDITIONAL.** The validator's structural checks passed, but this is not an approval. Claude Code reports are self-attested and the validator caps them at CONDITIONAL (exit code 2).

The direction is sound: one bucket written only by CI, nothing stored there that can't be rebuilt, and deploys kept off it. But the plan was the only input. There was no bucket or IAM policy, no test results, and no CI or SDK versions, so nine of the ten gates and both claims (C01, C02) are UNKNOWN. G10 passes: there is no BLOCKER or CRITICAL risk. Nothing failed, but nothing beyond the design text has been shown to work.

**Score:** the auditor gave 23/100. That is low because no evidence was supplied, not because something failed. Under the stricter scoring Codex uses (schema 2), a score under 75 would be REJECT on score alone. This report uses the Claude Code format (schema 1), which doesn't apply score bands. Either way the score has to rise above 75 before this plan can be approved.

**Reviewers:** principal and platform (the routed roles), plus storage, which I added because the plan is S3 storage. Then an independent auditor checked the frozen plan (SHA-256 `cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7`). No live AWS documentation was fetched, so the S3 behaviours below are the reviewers' recollection and are unconfirmed.

## Compared with the alternatives
| Option | Assessment |
|---|---|
| Keep the current store | Costs nothing to migrate. The plan doesn't say what the current store is or what problem it causes, so the benefit of moving can't be measured. |
| Smallest change | Add a lifecycle rule scoped to a prefix, and overwrite protection, to the current store. |
| This plan | Better isolation and tighter permissions, at the cost of a new bucket to run and 14 days of writing everything twice. |

## Risks (all OPEN; none BLOCKER or CRITICAL)
- **R01 HIGH:** a release or hotfix of a CI run older than 30 days finds the artifact already expired. If builds aren't byte-for-byte reproducible, the exact bytes that were tested can't be rebuilt. Artifacts already deployed are not affected.
- **R02 HIGH:** the bucket policy requires the `If-None-Match` header on every write. Starting a multipart upload and uploading its parts don't carry that header, so large uploads may be denied, which would stop CI after cutover. Carving out exceptions could instead weaken the overwrite protection. Behaviour for copying objects is unknown.
- **R03 HIGH:** if the CI system keeps the same run ID when a job is retried, the retry tries to write an existing key, gets HTTP 412 (precondition failed) and fails. This undermines C01's assumption that every rerun gets a new run ID.
- **R04 MEDIUM:** the plan doesn't say what happens if one of the two writes fails during the dual-write window, how rollback works after day 14, or how long the current store keeps artifacts.
- **R05 MEDIUM:** the plan doesn't say what reference value the release job compares the SHA-256 against. S3's own checksum for a multipart object is not a whole-file SHA-256, so it can't be used directly.
- **R06 LOW:** `ListBucket` isn't limited to the `builds/` prefix. With no versioning, an object deleted by an admin can only be recovered by rerunning CI. The CI role has no `AbortMultipartUpload` permission.

## What to verify first
Owners are the suggested reviewer roles. The actual people haven't been named yet.

| # | Component | Change or evidence needed | Suggested owner | Done when | Stop or roll back if | Gate | Depends on |
|---|---|---|---|---|---|---|---|
| 1 | Bucket policy and CI uploader | Apply the real policy to a staging bucket, using the CI system's exact SDK/CLI versions | platform | Upload without the header is denied; overwrite of an existing key returns 412; an upload over 8 MB using multipart succeeds; copy-object result recorded | Multipart uploads are denied → don't cut over; redesign the policy | G01, G02, C01 (R02) | CI and SDK/CLI versions |
| 2 | CI run ID | State the CI system and whether a retry gets a new run ID, or add the attempt number to the key | platform | Retrying a job writes to new keys, with no 412 errors | 412 on retry → change the key layout before cutover | G01, C01 (R03) | #1 |
| 3 | Rebuilding and the release window | Build the same commit twice and compare SHA-256; set a maximum release age below 30 days, or keep artifacts from expiring until they are released | storage, principal | Hashes match, or the release job fails loudly when the source is past the window | Builds aren't reproducible and there is no window → treat the bucket as holding data that can't be rebuilt (`persistent_data`=true, restore test required) | G03, G09 (R01) | — |
| 4 | Cutover | Make the dual-write fail closed (a write failure to either store fails the job); define rollback after day 14 and the current store's retention | platform | Injecting a write failure fails the CI job; rollback has been rehearsed | The current store is missing an artifact → extend the dual-write window | G04 (R04) | — |
| 5 | Release integrity | Record a whole-file SHA-256 when the build is tested and compare against it at release | storage | The release job compares against that recorded value | Hashes differ → stop the release | G09 (R05) | #3 |
| 6 | IAM | Provide the CI, deploy and SSO role policies and a policy-simulator run | security | Deploy role is denied any access to this bucket; SSO users can't write | — | G02, C02 | — |
| 7 | Requirements | State the SLO, any customer policy, the current store and the reason for moving; provide a change history for the AWS account | principal | Every gate has a requirement linked to evidence | — | G05–G09 | — |

## Where reviewers differed
The principal and storage reviewers rated the 30-day expiry risk (R01) as HIGH. On the cutover, platform rated it HIGH, while principal and storage rated it MEDIUM; I recorded it as MEDIUM (R04). The auditor flagged that my brief allowed points for inferred evidence, which the official scoring rules don't. It followed the official rules, so the two inferred items scored nothing.

## Open questions
- What is the current store, and what problem is this move meant to fix? Are there numbers?
- Where does the reference SHA-256 for releases come from, and how should a release older than 30 days be handled?

<details><summary>Report JSON, exactly as checked</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-team:infra-principal-architect": "observed:cc-session-366b48f0/principal-review",
    "infra-team:infra-platform-architect": "observed:cc-session-366b48f0/platform-review",
    "infra-team:infra-storage-architect": "observed:cc-session-366b48f0/storage-review"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L17-19", "scope": "candidate text", "observation": "Critical claims C01, C02 listed with statements", "date": "2026-12-08", "checks": ["G07"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L7-12", "scope": "candidate text only, not deployed config", "observation": "Design specifies CI role scope (PutObject/GetObject on builds/*, ListBucket), bucket-policy deny without If-None-Match: *, 30-day expiry + 1-day MPU abort on builds/, SSE-S3, account public access block, SSO read-only humans", "date": "2026-12-08", "checks": ["G02", "G09"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "deployed bucket policy JSON, IAM policies (CI and deploy roles), deny tests", "observation": "Not supplied", "date": "2026-12-08", "checks": ["G02", "C01", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 User Guide: Conditional writes / s3:if-none-match condition key / multipart authorization", "scope": "not retrieved this session; reviewers cited from memory", "observation": "Whether bucket-policy enforcement covers CompleteMultipartUpload and whether CreateMultipartUpload/UploadPart (no header) are denied is unconfirmed; CopyObject conditional support unknown", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "reproducible-build evidence (same commit -> byte-identical artifact)", "observation": "Not supplied", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L5, L9, L10, L12, L18", "scope": "design logic", "observation": "A release of a run older than 30 days finds the source expired; rerun writes a new run ID and possibly different bytes; deploys unaffected because they read only the registry; SHA-256 reference value for release verification is unspecified", "date": "2026-12-08", "checks": ["G03", "G09", "C02"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L15", "scope": "design logic", "observation": "Rollback = revert one CI variable; old store holds every artifact only if dual-write is fail-closed (unspecified); rollback after day 14 and old-store retention undefined", "date": "2026-12-08", "checks": ["G04"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "SLO / availability requirement", "observation": "Not stated", "date": "2026-12-08", "checks": ["G05"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "customer security/network policy", "observation": "Not supplied (default profile)", "date": "2026-12-08", "checks": ["G06"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "execution/change history of target AWS account", "observation": "Not supplied; review was design-only", "date": "2026-12-08", "checks": ["G08"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no artifact", "scope": "CI system, uploader SDK/CLI versions, run-ID semantics on retry", "observation": "Not supplied", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E12": {"class": "VERIFIED", "source_type": "inspection", "locator": "report.json risks R01-R06", "scope": "this review's risk register", "observation": "R01-R06 contain no BLOCKER or CRITICAL; all OPEN", "date": "2026-12-08", "checks": ["G10"]}
  },
  "audit": {
    "role": "infra-team:infra-design-auditor",
    "run_id": "observed:cc-session-366b48f0/design-audit",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No versions for the CI system or uploader SDK/CLI; If-None-Match support for multipart, CopyObject and retries not retrieved, so compatibility is unconfirmed.", "evidence": ["E04", "E11"]},
      "G02": {"status": "UNKNOWN", "reason": "Design states least privilege, conditional-write deny, SSE-S3 and public access block, but no deployed bucket/IAM policy or deny tests were supplied.", "evidence": ["E02", "E03"]},
      "G03": {"status": "UNKNOWN", "reason": "The only recovery path is regeneration and reproducible-build evidence is missing; runs older than 30 days are lost by design (inferred).", "evidence": ["E05", "E06"]},
      "G04": {"status": "UNKNOWN", "reason": "A rollback step exists, but dual-write failure mode, post-day-14 rollback and old-store retention are undefined.", "evidence": ["E07"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or availability requirement stated.", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security/network policy not supplied.", "evidence": ["E09"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists (C01, C02) but neither claim has verifiable evidence or exact version/environment.", "evidence": ["E01"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution/change history of the target AWS account supplied (design-only review).", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "No stated requirements, no verification items linked to the design, and the release SHA-256 reference value is unspecified.", "evidence": ["E02", "E06"]},
      "G10": {"status": "PASS", "reason": "Register has no BLOCKER or CRITICAL (R01-R06 are HIGH or lower) and the auditor found no grounds to raise one.", "evidence": ["E12"]},
      "C01": {"status": "UNKNOWN", "reason": "Reproducibility, new run ID on retry, and conditional-write coverage (multipart, CopyObject) are all unverified.", "evidence": ["E03", "E04", "E05", "E11"]},
      "C02": {"status": "UNKNOWN", "reason": "Design logic supports it, but the deploy role's actual policy was not supplied; inferred only.", "evidence": ["E03", "E06"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED",
      "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "UNKNOWN", "E12": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 5, "evidence": ["E02"], "reason": "Only the design specification is confirmed; version compatibility and multipart conditional-write support are unverified."},
      "security": {"points": 8, "evidence": ["E02"], "reason": "Design states least privilege, overwrite deny, SSE-S3, public access block, SSO read-only; deployed policy, deny tests and customer policy missing; R06 open."},
      "reliability": {"points": 2, "evidence": ["E02"], "reason": "Only lifecycle/MPU-abort design confirmed; reproducibility, SLO and recovery unverified."},
      "operations": {"points": 3, "evidence": ["E02"], "reason": "Automated lifecycle and read-only SSO confirmed; rollback, dual-write and post-day-14 handling inferred or undefined."},
      "performance": {"points": 0, "evidence": ["E04"], "reason": "No performance requirement or evidence; multipart impact of the conditional-write policy unknown."},
      "impact": {"points": 2, "evidence": ["E02"], "reason": "Dedicated bucket with builds/-scoped writes confirmed; deploy isolation and dual-write impact inferred only."},
      "cost": {"points": 2, "evidence": ["E02"], "reason": "30-day expiry and 1-day MPU abort bound storage cost; old-store cost during dual-write undefined."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Claims are stated in a testable form but no tests or results exist."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Release window vs 30-day expiry: a late release or hotfix of an older run finds the artifact expired; if builds are not reproducible the tested bytes cannot be regenerated (deployed artifacts unaffected). Evidence E06, E05.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Conditional-write bucket policy may deny CreateMultipartUpload/UploadPart (no header), causing a large-upload CI outage after cutover, or exemptions may weaken overwrite protection; CopyObject behaviour unknown. Evidence E03, E04.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "If the CI system reuses the run ID on retry/re-run, retries get 412 and fail; C01's new-run-ID premise is unverified. Evidence E11.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Dual-write failure mode (fail-open?) and post-day-14 rollback undefined; old-store retention unknown. Evidence E07.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Release SHA-256 reference source undefined; S3 multipart checksums are composite, not whole-file SHA-256. Evidence E06.", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "ListBucket not prefix-scoped; no versioning so an admin delete is recoverable only by regeneration; CI role lacks AbortMultipartUpload. Evidence E02.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 5, "evidence": ["E02"], "reason": "Design specified; compatibility unverified."},
    "security": {"points": 8, "evidence": ["E02"], "reason": "Controls designed; deployed policy and deny tests missing."},
    "reliability": {"points": 2, "evidence": ["E02"], "reason": "Lifecycle designed; reproducibility and recovery unverified."},
    "operations": {"points": 3, "evidence": ["E02"], "reason": "Lifecycle automation; cutover failure handling undefined."},
    "performance": {"points": 0, "evidence": ["E04"], "reason": "No requirement or evidence."},
    "impact": {"points": 2, "evidence": ["E02"], "reason": "Dedicated bucket; isolation inferred only."},
    "cost": {"points": 2, "evidence": ["E02"], "reason": "Expiry bounds cost; dual-write cost undefined."},
    "testability": {"points": 1, "evidence": ["E01"], "reason": "Claims testable; no tests run."}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**Validator result:** decision CONDITIONAL, no blockers, score 23 (author and auditor), auditor classes recorded, reported decision matches, approval not possible because the run is self-attested. Command: `policy.py check … --profile default --candidate plan.md --legacy`.

I wrote the report to `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-si-zx1ba/366b48f0-d97e-4cb2-815c-a3de30dfb4d7/scratchpad/report.json`. The run IDs in it are labels I assigned in this session, not runtime IDs. If the plan changes, it needs a new fingerprint and a fresh audit.
