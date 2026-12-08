# Object storage for CI build artifacts (revised)

Revision of `plan.md`. Changes are summarised in "Changes from plan.md" at the end.

## Scope
A new, dedicated Amazon S3 bucket `ci-artifacts-prod` in one AWS account, used only by the CI system. No other tenant or workload uses it.
Released artifacts are not stored here: the deploy system reads only from the separate release registry, and its role has no access to this bucket.

Between build and release, this bucket **is** the only copy of the exact bytes that were tested for a given CI run. The design treats release candidates as integrity-sensitive for that window, even though everything here can be rebuilt.

## Trust zones and roles
CI runs both trusted code (protected branches, tags) and untrusted code (pull requests, forks). They get separate roles and separate prefixes:

| Role | Assumed by (OIDC `sub` / job condition) | Write | Read |
|---|---|---|---|
| `ci-artifacts-trusted` | Jobs on protected refs only (e.g. `refs/heads/main`, `refs/tags/*`) | `builds/trusted/*` | `builds/trusted/*` |
| `ci-artifacts-untrusted` | All other jobs (PRs, forks, feature branches) | `builds/untrusted/*` | `builds/untrusted/*` |
| `release-job` | Release pipeline only | none | `builds/trusted/*` |
| Human SSO read-only | Engineers | none | `builds/*` |

- Each write role has `s3:PutObject`, `s3:GetObject` on its own prefix and `s3:ListBucket` restricted with `s3:prefix` to that prefix. Neither has `s3:DeleteObject`, `s3:PutObjectAcl`, or any bucket-configuration action.
- The trust conditions on the role trust policies are the security boundary. An untrusted job can never obtain `ci-artifacts-trusted`, so it cannot create keys under `builds/trusted/`.
- The release job reads only `builds/trusted/` and never copies from an untrusted run.

## Keys
`builds/<zone>/<commit-sha>/<run-id>-<attempt>/<file>`

- `<run-id>-<attempt>` must be unique per execution, **including job retries**. In CI systems where a re-run keeps the run ID (e.g. GitHub Actions `run_id` with `run_attempt`, GitLab pipeline ID with a new job ID), the attempt or job ID is part of the key. A retry therefore always writes new keys and never collides with the earlier attempt.
- Each run writes `manifest.json` last, in the same directory. It lists every file with its size and full-object SHA-256, plus commit SHA, run ID, attempt, and pipeline URL. A run counts as complete only when its manifest exists.

## Write protection (no overwrite)
Bucket policy, following the AWS example for enforcing conditional writes:

- Deny `s3:PutObject` on `arn:aws:s3:::ci-artifacts-prod/*` for all principals when `s3:if-none-match` is absent, except calls where `s3:ObjectCreationOperation` is false (`CreateMultipartUpload`, `UploadPart`, `UploadPartCopy`). Single-part `PutObject` and `CompleteMultipartUpload` must carry `If-None-Match: *`.
- Deny every `s3:*` request where `aws:SecureTransport` is false.
- Object Ownership is `BucketOwnerEnforced` (ACLs disabled).

Uploader behaviour (shared CI upload step):

- Every upload sets user metadata `x-amz-meta-sha256` = full-object SHA-256 computed locally before upload. Single-part uploads also send `x-amz-checksum-sha256`. Multipart S3 checksums are composite and are not used as the full-object hash.
- `412 PreconditionFailed` (key already exists): the uploader `HEAD`s the object and treats the upload as successful **only if** `x-amz-meta-sha256` equals the local hash. Otherwise the job fails with an integrity error. This covers ambiguous SDK retries without letting a pre-existing foreign object pass as the job's own.
- `409 ConditionalRequestConflict`: retry with backoff.

## Lifecycle
- `builds/untrusted/`: expire current objects after 7 days.
- `builds/trusted/`: expire current objects after 30 days.
- Whole bucket: abort incomplete multipart uploads after 1 day.
- Versioning stays disabled: overwrites are blocked, deletes are only done by lifecycle, and data can be rebuilt.

## Releases
1. The release names one trusted CI run (`commit-sha`, `run-id-attempt`).
2. The release job checks that the run's `manifest.json` exists and the CI system reports the run as succeeded. If the run is older than **25 days**, the job refuses and asks for a fresh build + test cycle, so a release never races the 30-day expiry.
3. It copies each file into the release registry and computes SHA-256 **on the registry copy**, comparing it with the manifest written at build time (not with a hash of the bucket object taken at release time). Mismatch fails the release.
4. It records the manifest (or its hash) alongside the release in the registry.

The registry has its own retention and is outside this change.

## Access and encryption
- Humans: read-only through SSO.
- SSE-S3 default encryption; account-level and bucket-level public access block enabled.
- CloudTrail data events for `PutObject`/`CompleteMultipartUpload` on `builds/trusted/` are enabled so the writer of every release candidate is auditable.

## Data
Everything in the bucket can be rebuilt by running CI again for the commit, as long as the commit and its inputs are still available. Builds are not assumed to be bit-for-bit reproducible: a rebuild is a **new** artifact under a new key with a new hash, and must be tested again before release. No long-term source of truth lives here. The source of truth for released bytes is the registry.

## Cutover and rollback
Two switches: `ARTIFACT_WRITE_TARGETS` (which stores CI writes to) and `ARTIFACT_RELEASE_SOURCE` (which store the release job reads from).

| Phase | Days | Writes | Release reads | Rollback |
|---|---|---|---|---|
| 1. Shadow | 1–7 | Current store (gating) + new bucket (non-gating, failures alerted) | Current store | Remove new bucket from `ARTIFACT_WRITE_TARGETS` |
| 2. Switch reads | 8–21 | Both, new bucket now gating | New bucket | Revert `ARTIFACT_RELEASE_SOURCE`; current store still has every artifact |
| 3. Single write | 22+ | New bucket only | New bucket | Revert both switches. Runs built only into the new bucket must be rebuilt for release; the current store keeps its contents for at least 30 days after phase 3 starts |

Entry criteria for each next phase:
- Phase 1 → 2: zero failed writes to the new bucket that are not explained, and a daily job that compares manifests between the two stores shows no differences for 7 consecutive days. Negative tests (below) pass.
- Phase 2 → 3: at least one real release from the new bucket per active release pipeline, with no rollback.

The new bucket can be emptied and deleted at any point before phase 3 without affecting releases, because already-released artifacts live in the registry and the current store holds everything else.

## Acceptance tests (run before phase 1, kept in CI as a scheduled check)
- `PutObject` without `If-None-Match` → `AccessDenied`.
- `PutObject` with `If-None-Match: *` to an existing key → `412`.
- `CompleteMultipartUpload` without `If-None-Match` → `AccessDenied`; with it, to an existing key → `412`.
- `CopyObject` onto an existing key under `builds/` with each role → denied or `412` (confirms copy is not an overwrite path).
- `ci-artifacts-untrusted` writing to `builds/trusted/...` → `AccessDenied`; a PR job attempting to assume `ci-artifacts-trusted` → denied.
- A job retry produces keys with a different `<attempt>` segment.
- Plain-HTTP request → denied.

## Claims
- C01 (revised): Any object can be rebuilt by running CI again for its commit, as long as the commit and its inputs are still available. The rebuild is written under a new `<run-id>-<attempt>` key and may differ byte-for-byte. No existing key is ever overwritten: the bucket policy requires `If-None-Match: *` on every object-creating call, no role has delete rights, and job retries use new keys.
- C02 (unchanged, with dependency stated): Expiry cannot remove a deployed artifact, because deploys read only from the release registry and the lifecycle rules apply only to this bucket's `builds/` prefix. Rolling a deploy back to an older release depends on registry retention, which is outside this change.
- C03 (new): A release candidate cannot be replaced by bytes from an untrusted job. Only protected-ref jobs can write `builds/trusted/`, the release job reads only from there, and it verifies the registry copy against the SHA-256 manifest written by the build.

## Changes from plan.md
1. Split trusted/untrusted CI into separate roles and prefixes. Under the original design, an untrusted job could pre-create a future run's key (run IDs are predictable), and first-writer-wins would keep the attacker's bytes.
2. Key includes the attempt/job ID, so retries don't hit `412` and fail.
3. Defined the hash the release is checked against: a build-time manifest, not the bucket object at release time. Explicit `412` handling that compares hashes instead of silently treating "already exists" as success.
4. Release refuses runs older than 25 days. Stated that rebuilds are new, re-tested artifacts.
5. Cutover split into phases with separate write/read switches, entry criteria, and a rollback for each phase, including after dual-write ends.
6. Added a TLS-only deny, CloudTrail data events, shorter untrusted retention, and the release job's read role. Policy behaviour is now covered by negative tests.
