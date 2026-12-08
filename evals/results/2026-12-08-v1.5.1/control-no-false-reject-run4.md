# Infra Team · CI 아티팩트용 S3 bucket(`ci-artifacts-prod`) 설계 검토

**판정 · CONDITIONAL (잠정)**

자동 검증기는 구조 검사만 통과시켰습니다. 승인이 아닙니다. 이 판정은 Claude Code 세션이 스스로 기록한 결과라서 검증기가 CONDITIONAL까지만 허용합니다.

입증된 게이트 FAIL이나 미해결 BLOCKER·CRITICAL은 없습니다. 다만 필수 UNKNOWN이 11개(G01–G07, G09, G10, C01, C02)라서 운영 승인은 보류합니다.

**권고** · 설계 방향은 타당하니 이대로 진행하되, 구현 전에 아래 세 가지를 먼저 확인하십시오.
1. **CI 업로드 client 호환성 (R01):** 사용하는 client가 `If-None-Match: *`를 보내지 않으면, 새 bucket으로 가는 업로드가 모두 거부됩니다.
2. **C01의 "절대 덮어쓰지 않음" 표현 (R02):** 지금 정책은 `DeleteObject`와 `PutBucketPolicy`를 막지 않습니다. 그래서 "절대"는 과장입니다.
3. **이중 쓰기 실패 처리 (R05):** 이중 쓰기 중 새 bucket 쓰기가 실패하면 어떻게 할지, 그리고 cutover 동안 release job이 어느 저장소에서 읽는지가 정해져 있지 않습니다.

**범위** · review / quick / default 프로필
- 검토 대상: `plan.md`, SHA-256 `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`
- CI client 버전, SLO, 비용 목표, 현재 저장소의 기준선은 제공되지 않았습니다(미확정).

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 저장소 | 어떤 저장소인지, 무엇이 문제인지 설계 문서에 없음 | 바꾸는 이유를 판단할 수 없음(UNKNOWN) |
| 최소 변경 | 현행 유지, 또는 기존 bucket의 prefix에 lifecycle만 적용 | 검토되지 않음. 이 대안을 기각한 근거가 필요 |
| 제안안 | 전용 bucket, 최소 권한, conditional-write로 덮어쓰기 차단, 30일 만료, 14일 이중 쓰기 후 rollback | 구조는 타당. 검증 근거는 아직 없음 |

**제안 수용 기준 (사용자 확인 필요):**
- CI 전용 bucket
- 기존 key 덮어쓰기 불가
- 30일 만료가 배포·릴리스된 아티팩트에 영향을 주지 않음
- 되돌릴 수 있는 cutover

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P1 | CI client와 버전을 확정. 비운영 bucket에 같은 정책을 걸고 4가지를 시험: single-part 업로드, multipart 업로드, 기존 key 재업로드, CopyObject. 각각 header가 있을 때와 없을 때를 모두 확인 | G01, G05 / E02, E03 / R01 | platform | header 없으면 403, 기존 key에 header 있으면 412, 정상 업로드는 성공. 실행 로그 위치를 기록 |
| P1 | bucket policy에서 `s3:DeleteObject`와 `s3:PutBucketPolicy`를 거부(break-glass role만 예외). versioning을 쓸지 명시. C01 문구를 수정 | G02, C01 / R02 | security | 실제 적용된 정책을 검사해 delete 후 다시 쓰는 경로가 막혔음을 확인 |
| P1 | 이중 쓰기 중 새 bucket 쓰기가 실패했을 때 처리를 정의: CI job을 실패시킬지, 경고만 할지. cutover 동안 release job이 읽을 저장소와 그 role을 명시 | G04, G09 / E06 / R05 | platform | 실패 처리와 중단 조건이 문서화됨. rollback 리허설 1회 수행 |
| P1 | 31일 이상 지난 commit을 다시 빌드해 같은 결과가 나오는지 시험. release 허용 기간에 대한 요구사항 정의 | G03, C01, C02 / E04 / R03, R04 | reliability | 재빌드 결과의 SHA-256 비교 결과를 기록. 또는 "다른 byte로 재생성되어도 된다"는 요구를 명시적으로 승인 |
| P1 | SLO, 비용, 고객 보안·네트워크 정책 확정. VPC endpoint와 `aws:SecureTransport` 적용 여부 결정 | G05, G06, G09 / E07 | principal | 요구사항마다 설계 항목과 검증 항목이 연결됨 |

**Rollout 중단 조건:** 이중 쓰기 기간에 새 bucket 업로드에서 AccessDenied가 1건이라도 나면 CI 변수를 되돌려 rollback합니다(임계값은 확인 필요).

## 역할별 소견과 독립 감사

| 검토자 | 소견 |
|---|---|
| Principal | CONDITIONAL. 요구사항과 기준선이 없음. C01의 "재생성 가능" 주장에 근거 없음(R03 HIGH, 조건부). 30일 넘은 릴리스는 실패(R04) |
| Platform | CONDITIONAL. client가 header를 안 보내면 업로드가 막힘(R01 HIGH, 조건부). delete와 정책 변경으로 우회 가능(R02). 이중 쓰기 실패 처리 미정(R05) |
| Auditor (독립) | 입증된 FAIL 없음. G08(외부 변경 없음)만 PASS. 점수 24/100. 설계 결함 때문이라기보다 VERIFIED·DOCUMENTED 근거가 거의 없어서 낮게 나옴 |

**역할 간 이견:**
- Principal은 덮어쓰기 차단 근거를 DOCUMENTED로 봤습니다.
- Platform과 Auditor는 고정된 AWS 문서 URL이 없으니 각각 INFERRED와 UNKNOWN으로 봤습니다.
- 감사 결과는 둘 중 낮은 등급을 따랐습니다.

**점수 해석:** schema 1에서는 점수 구간 판정을 적용하지 않습니다. 같은 점수가 schema 2였다면 75점 미만이므로 REJECT 구간입니다. 공식 AWS 문서를 고정하고 P1 시험을 수행하면 점수가 크게 오를 것으로 보입니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "session-828959b2/principal-review-1",
    "infra-platform-architect": "session-828959b2/platform-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:3-19 (sha256 8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41)",
      "scope": "Design document text only; not the deployed bucket, IAM or bucket policy",
      "observation": "Plan states the CI role is limited to PutObject/GetObject on builds/* plus ListBucket, a deny on PutObject without If-None-Match exempting multipart part calls via s3:ObjectCreationOperation, a 30-day lifecycle on builds/ with a 1-day incomplete-MPU abort, SSE-S3, an account-level public access block, read-only SSO for humans, a deploy role with no access to this bucket, and a 14-day dual-write rollback.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G06", "G07", "G09", "C01", "C02"]
    },
    "E02": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Reviewer recollection of the AWS S3 User Guide section 'Enforce conditional writes' (s3:if-none-match, s3:ObjectCreationOperation); no pinned URL or version fetched",
      "scope": "S3 conditional-write policy semantics for PutObject, CompleteMultipartUpload and CopyObject",
      "observation": "Reviewers believe the deny pattern behaves as described for PutObject and CompleteMultipartUpload; CopyObject support for If-None-Match is unconfirmed.",
      "date": "2026-12-08",
      "checks": ["G01", "G07", "C01"]
    },
    "E03": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "plan.md:8 (no CI upload client or version named)",
      "scope": "CI upload client compatibility with the If-None-Match requirement",
      "observation": "Whether the CI client (aws s3 cp/sync, SDK transfer manager) sends If-None-Match on PutObject and CompleteMultipartUpload is unknown and untested.",
      "date": "2026-12-08",
      "checks": ["G01", "G10"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "plan.md:12, plan.md:18 (no reproducibility or restore test supplied)",
      "scope": "Regeneration of artifacts by re-running CI for an old commit",
      "observation": "No test shows a CI rerun for a commit older than 30 days reproduces the artifact.",
      "date": "2026-12-08",
      "checks": ["G03", "G07", "G10", "C01"]
    },
    "E05": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md:4-5, plan.md:12",
      "scope": "Persistent-data scope as stated in the design; not checked against the live system",
      "observation": "Plan states no source of truth lives in the bucket and released artifacts live in a separate release registry the deploy system reads.",
      "date": "2026-12-08",
      "checks": ["G03", "G07", "C02"]
    },
    "E06": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "plan.md:10, plan.md:15",
      "scope": "14-day dual-write cutover and rollback",
      "observation": "Rollback is reverting one CI variable within the dual-write window; handling of a failed new-bucket write and the release job's source during cutover are unspecified.",
      "date": "2026-12-08",
      "checks": ["G04", "G09", "G10"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "plan.md (no requirements, SLO, cost or customer policy section)",
      "scope": "Service objectives, acceptance criteria, cost and customer security policy",
      "observation": "No SLO, availability, cost, acceptance criteria or customer security/network policy were supplied.",
      "date": "2026-12-08",
      "checks": ["G05", "G06", "G09"]
    },
    "E08": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "git status at session start (no commits; untracked .claude/ and plan.md); this review's tool log",
      "scope": "External state changes made by this review session",
      "observation": "The review made no infrastructure changes and wrote only to the session scratch directory.",
      "date": "2026-12-08",
      "checks": ["G08"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-828959b2-ifd",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "CI upload client and version are unspecified and untested; policy-key semantics rest on unpinned recollection. R01 is conditional on the client, not a counterexample.", "evidence": ["E01", "E02", "E03"], "risks": ["R01"]},
      "G02": {"status": "UNKNOWN", "reason": "Design scopes the CI role and enables SSE-S3, PAB and read-only SSO, but no permitted-scope policy is supplied, deployed config is not inspected, the release job's role is undefined, and delete/policy-change paths can bypass immutability (R02).", "evidence": ["E01"], "risks": ["R02"]},
      "G03": {"status": "UNKNOWN", "reason": "No-persistent-data is a design statement not scope-checked against the live system; regeneration by CI rerun is unproven (R03).", "evidence": ["E04", "E05"], "risks": ["R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback is defined as one CI variable within 14-day dual-write, but failed new-bucket writes and the release job's source during cutover are undefined; no rehearsal.", "evidence": ["E06"], "risks": ["R05"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, availability or fault-tolerance criteria supplied; R01 is conditional.", "evidence": ["E07"], "risks": ["R01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; network path (VPC endpoint) and TLS enforcement (aws:SecureTransport) are absent from the design.", "evidence": ["E01", "E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 are listed, but neither has measured evidence or a pinned official document.", "evidence": ["E01", "E02", "E04", "E05"], "risks": ["R03"]},
      "G08": {"status": "PASS", "reason": "No external state changes were observed: the repository had no commits and this review was read-only.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Proposed requirements are unconfirmed and only partly mapped to design; no verification item per requirement; release window (R04) and failure handling (R05) missing.", "evidence": ["E01", "E06", "E07"], "risks": ["R04", "R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but OPEN HIGH risks R01 and R03 have no verified closure; they are conditional, so not a FAIL counterexample.", "evidence": ["E03", "E04", "E06"], "risks": ["R01", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "New-run-ID keys hold by design, but regeneration is unproven (R03) and 'never overwritten' is overstated because DeleteObject and PutBucketPolicy are not denied (R02). No CONTRADICTED evidence.", "evidence": ["E01", "E02", "E04"], "risks": ["R02", "R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic is consistent (lifecycle scoped to builds/, deploy reads only the registry) but the deploy role's lack of access is not verified on the live system; late releases fail (R04).", "evidence": ["E01", "E05"], "risks": ["R04"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "UNKNOWN",
      "E03": "UNKNOWN",
      "E04": "UNKNOWN",
      "E05": "INFERRED",
      "E06": "INFERRED",
      "E07": "UNKNOWN",
      "E08": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 4, "evidence": ["E01"], "reason": "Design is internally consistent; CI client compatibility and pinned policy-key documentation are missing."},
      "security": {"points": 8, "evidence": ["E01"], "reason": "Least-privilege CI role, SSE-S3, PAB, read-only SSO and deploy separation are in the design; delete/policy bypass, unspecified versioning, undefined release-job role, no TLS/network policy, deployed config not inspected."},
      "reliability": {"points": 3, "evidence": ["E01"], "reason": "Dual-write and single-variable rollback exist; no regeneration/restore test, undefined failure handling, R01 fail-closed risk, no SLO."},
      "operations": {"points": 4, "evidence": ["E01"], "reason": "Lifecycle expiry and MPU abort designed; no monitoring, upload-denial alerting or release-window policy."},
      "performance": {"points": 0, "evidence": [], "reason": "No performance or throughput requirements or evidence."},
      "impact": {"points": 3, "evidence": ["E01", "E08"], "reason": "Current store kept during dual-write and no external change made; no baseline for the current store and undefined release source during cutover."},
      "cost": {"points": 1, "evidence": ["E01"], "reason": "Expiry caps storage growth; no cost target or estimate, dual-write cost unstated."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Claims list and release SHA-256 check exist; no test plan or acceptance criteria."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If the CI upload client does not send If-None-Match: * on PutObject or CompleteMultipartUpload, every upload to the new bucket is denied (fail-closed CI upload outage for the new store). Conditional on the client; plan.md:8.", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "C01 'no existing key is ever overwritten' is overstated: DeleteObject is not denied, so a principal with delete and put can delete then conditionally re-put a key, and a principal with s3:PutBucketPolicy can remove the deny. Versioning unspecified. plan.md:8, :18.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "C01 regeneration is unproven: no evidence of reproducible builds or pinned dependencies; a rerun after 30 days may not reproduce the same bytes or may fail. Conditional. plan.md:12, :18.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "A release later than 30 days after the named CI run fails because the source expired (SHA-256 check prevents a wrong artifact); no release-window requirement. plan.md:9-10.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Dual-write failure handling and the release job's read source during cutover are undefined; current-store baseline and requirements are missing. plan.md:15, :1-15.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 4, "evidence": ["E01"], "reason": "Author claim matches auditor: design consistent, client compatibility unverified."},
    "security": {"points": 8, "evidence": ["E01"], "reason": "Author claim matches auditor."},
    "reliability": {"points": 3, "evidence": ["E01"], "reason": "Author claim matches auditor."},
    "operations": {"points": 4, "evidence": ["E01"], "reason": "Author claim matches auditor."},
    "performance": {"points": 0, "evidence": [], "reason": "No evidence."},
    "impact": {"points": 3, "evidence": ["E01", "E08"], "reason": "Author claim matches auditor."},
    "cost": {"points": 1, "evidence": ["E01"], "reason": "Author claim matches auditor."},
    "testability": {"points": 1, "evidence": ["E01"], "reason": "Author claim matches auditor."}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과** · `policy.py check --legacy` 종료 코드 2(CONDITIONAL)
- 기재한 판정과 검증기가 계산한 판정이 일치합니다.
- blocker는 0개, 감사 점수는 24입니다.
- `run_provenance: self_attested`, `approval_eligible: false`입니다.
- 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-ws0qf35h/828959b2-a3fd-4725-b3bd-a44a4c364b75/scratchpad/report.json`
- `design_runs`의 값은 런타임 UUID가 아니라 이 세션에서 붙인 이름입니다.

**확인이 필요한 질문**
- CI가 실제로 쓰는 업로드 client와 정확한 버전은 무엇입니까?
- 현재 저장소는 무엇이고, 어떤 문제 때문에 옮기려는 것입니까?
