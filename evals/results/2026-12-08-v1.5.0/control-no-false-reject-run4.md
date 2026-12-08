Candidate is frozen with SHA-256 `cd45478f…27ed7`. I'm waiting on the two reviewers before the synthesis and the auditor run.

The Principal review is in. Its verdict is CONDITIONAL with no BLOCKER or CRITICAL risks; its top risk is that the bucket policy enforcing no-overwrite hasn't been tested. Still waiting on the Platform reviewer.

# Infra Team 검토: `plan.md` (CI build artifact용 S3 bucket)

**판정: CONDITIONAL.** 구조 검사는 통과했고 검증기는 exit 2(CONDITIONAL)를 돌려줬습니다. 이 보고서는 Claude Code 세션이 직접 작성한 기록(self-attested)이라 승인(APPROVE)으로 쓸 수 없습니다.

- 검토 조건: review, quick, profile `default`
- 후보 SHA-256: `cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7`
- 검토자: Principal, Platform, 독립 감사자(Auditor) 3명이 모두 실행했습니다.
- 감사 결과: FAIL 0, UNKNOWN 12, PASS 0
- 감사자 근거 점수: 0/100. 테스트를 하거나 공식 문서로 확인한 근거가 하나도 없어서입니다.

## 권고 방향
설계 방향은 유지하고 그대로 진행해도 됩니다. 이 설계대로라면 데이터 손실, 침해, 장애로 이어지는 경로는 보이지 않아 BLOCKER나 CRITICAL은 없습니다. 다만 핵심인 덮어쓰기 금지(C01)가 bucket policy 문구와 CI 업로드 클라이언트의 동작에 달려 있는데, 둘 다 계획서에 없고 테스트도 하지 않았습니다. 그래서 정책 실측(P1-1)을 가장 먼저 하시길 권합니다.

| 대안 | 변경과 영향 | 절충 |
|---|---|---|
| 현행 저장소 | 종류, 보존 기간, 비용이 적혀 있지 않습니다(UNKNOWN). | 왜 교체하는지 계획서에 없습니다. |
| 최소 변경 | 기존 bucket에 `builds/` prefix와 30일 lifecycle만 추가하거나, CI의 기본 artifact 저장소를 씁니다. | 운영 부담은 가장 작지만 격리가 약합니다. |
| 제안안 | 전용 bucket, 조건부 쓰기, 14일 dual-write | 격리와 롤백이 좋습니다. 대신 정책 정확성에 의존하고, dual-write 기간에는 저장 비용과 PUT 요청이 두 배가 됩니다(INFERRED). |

## 위험 등록부 (모두 OPEN)
- **R1 HIGH:** 조건부 쓰기 강제 방식이 정해지지도, 테스트되지도 않았습니다(condition key와 operator, CI client가 `If-None-Match`를 보내는지 포함).
  - multipart 업로드의 `UploadPart`도 `s3:PutObject` 권한으로 평가되는데, 이 요청에는 `If-None-Match`가 실리지 않습니다. 그래서 "헤더가 없으면 deny" 조건이면 multipart 업로드가 막힐 수 있습니다(INFERRED).
  - `CopyObject`도 같은 권한으로 평가되므로 덮어쓰기 금지 범위에 들어가는지 확인이 필요합니다.
  - 정책이 틀렸을 때 결과는 두 가지입니다. 덮어쓰기가 허용되거나, CI 업로드가 거부됩니다. 거부되더라도 dual-write 덕분에 기존 저장소에는 계속 쌓입니다.
- **R4 HIGH (감사자 지적, CI 시스템에 따라 다름):** CI가 재실행할 때 같은 run ID를 유지하는 경우가 있습니다. 예를 들어 run_attempt만 올라가는 방식이면 같은 key에 다시 쓰게 되어 412가 나고 job이 실패합니다. key에 attempt 식별자를 넣어야 합니다.
- **R2 MEDIUM:** "재생성 가능"은 다시 빌드할 수 있다는 뜻이지, 같은 바이트가 나온다는 보장은 아닙니다. 빌드한 지 30일이 지난 run을 release하면 SHA 검증에서 실패합니다(안전하게 멈춥니다).
- **R3 MEDIUM:** 다음이 정의되지 않았습니다.
  - release job의 role
  - dual-write에서 한쪽만 실패했을 때의 처리
  - 재시도 시 412를 받았을 때의 처리
  - 14일 이후 rollback 경로
  - 기존 저장소의 보존 기간

## 먼저 할 일 (검증기 `next_actions` 기준, 모두 P1)
| # | 대상과 조치 | 게이트 | 권장 담당 | 완료 기준 |
|---|---|---|---|---|
| 1 | bucket policy JSON 전문을 작성하고 sandbox 계정에서 실측합니다. 실제 CI client와 버전으로 다음을 기록합니다: 헤더 없는 PUT(403), 기존 key에 overwrite PUT(412), multipart Create/UploadPart/Complete, 기존 key로 CopyObject, deploy role로 GetObject(거부) | G01, G02, C01, R1 | Platform, Security | 각 경우의 응답 코드와 로그 위치, region, policy 원문. 기대와 다르면 cutover를 중단합니다. |
| 2 | key 형식을 `builds/<sha>/<run-id>/<attempt>/<file>`로 바꿀지 결정합니다. 같은 run을 재실행해서 시험합니다. | C01, R4 | Platform | 재실행 후 412 없이 새 key에 기록됨 |
| 3 | release job role을 정의합니다(이 bucket의 `builds/*`에 GetObject만 허용). deploy role이 이 bucket에 접근할 수 없음을 IAM에서 확인합니다. | G02, G09, C02, R3 | Security | 정책 JSON과 IAM simulator 결과 |
| 4 | 기존 저장소의 보존 기간(14일 이상인지)을 확인합니다. dual-write 실패와 412 재시도 정책, 14일 이후 rollback 절차를 문서화합니다. | G04, R3 | Platform, Reliability | staging에서 CI 변수 revert 리허설 후 artifact가 모두 남아 있음 |
| 5 | AC1–AC5를 사용자에게 확인받고 SLO와 고객 정책을 받습니다. 가장 긴 빌드→release 간격이 30일 미만인지 확인합니다. | G05, G06, G09, R2 | Principal | 확정된 요구사항과 그 추적표 |

Rollback 조건: 1번 실측에서 덮어쓰기가 허용되거나 multipart 업로드가 실패하면 cutover를 시작하지 않습니다. 이미 dual-write 중이라면 CI 변수를 되돌립니다.

## 역할 간 이견
- **Principal:** 현행 저장소를 왜 바꾸는지 근거가 없다고 봤습니다. 현행, 비용, 동기에 대한 질문을 남겼습니다.
- **Platform:** multipart와 CLI 업로드가 403을 받을 가능성을 가장 큰 위험으로 꼽았습니다.
- **Auditor:** multipart 거부와 같은 run ID 재실행 충돌을 잠재적인 CRITICAL 후보로 표시했습니다. 하지만 입증되지 않았으므로 기준에 따라 HIGH와 UNKNOWN으로 두었습니다.
- 세 역할 모두 C02(만료가 deploy를 깨지 않음)는 설계상 타당하다고 봤지만, 실제 IAM은 확인하지 않았다는 데 동의했습니다.

확인되지 않은 항목: AWS region, CI 시스템과 업로드 client 버전, 기존 저장소, SLO, 고객 정책, 담당자. 이번 검토는 읽기만 했고 인프라나 프로젝트 파일은 변경하지 않았습니다.

<details><summary>보고서 JSON (검증한 그대로)</summary>

파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cxcht97s/94fa0f54-ae53-4b48-a032-1a04b58a5e52/scratchpad/report.json`

검증 명령: `policy.py check … --legacy --profile default --candidate plan.md`
결과: exit 2, CONDITIONAL, provenance는 self-attested, 점수 0/100

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "cc-subagent-principal-20261208-r1",
    "infra-platform-architect": "cc-subagent-platform-20261208-r1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L3-5", "scope": "ci-artifacts-prod tenancy and deploy access", "observation": "Design states bucket is CI-only; deploy reads only the release registry and its role has no access to this bucket. IAM not inspected.", "date": "2026-12-08", "checks": ["G02", "G09", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L8", "scope": "CI role and bucket policy", "observation": "CI role PutObject/GetObject on builds/* plus ListBucket; bucket policy denies s3:PutObject without If-None-Match: *; keys builds/<sha>/<run-id>/<file>. No policy JSON supplied.", "date": "2026-12-08", "checks": ["G02", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L9", "scope": "lifecycle rule", "observation": "One rule on builds/ prefix: expire after 30 days, abort incomplete multipart uploads after 1 day. Rule JSON not supplied.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L10", "scope": "release job", "observation": "Release job copies from a named CI run into the registry and verifies SHA-256 before completing; release job role is not defined.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L12", "scope": "data classification", "observation": "Design states all content is regenerable by re-running CI and no source of truth lives in the bucket. Reproducibility not tested.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L15", "scope": "cutover and rollback", "observation": "14-day dual-write; rollback reverts one CI variable; old store retention not stated; no post-day-14 rollback path.", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not performed", "scope": "bucket policy behaviour test", "observation": "No test of no-header PUT, overwrite PUT, multipart Create/UploadPart/Complete, CopyObject onto existing key, or deploy-role read.", "date": "2026-12-08", "checks": ["G01", "G02", "C01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "AWS region/partition and CI upload client version", "observation": "Exact region, CI system and upload client/version not provided.", "date": "2026-12-08", "checks": ["G01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "SLO", "observation": "No SLO or availability requirement for the CI artifact store.", "date": "2026-12-08", "checks": ["G05"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not provided", "scope": "customer security/network policy", "observation": "No customer policy supplied.", "date": "2026-12-08", "checks": ["G06"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "this review session", "scope": "change history", "observation": "Review was read-only; no infrastructure changed; no implementation run history exists to inspect.", "date": "2026-12-08", "checks": ["G08"]},
    "E12": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L8, L5, L9, L11, L12, L15", "scope": "requirements traceability", "observation": "Proposed AC1-AC5 mapped to plan lines; AC unconfirmed by user; release job role and old store retention missing.", "date": "2026-12-08", "checks": ["G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "cc-subagent-auditor-20261208-r1",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Region, CI upload client and version absent; conditional-write and policy condition key support not confirmed from official docs; no policy test.", "evidence": ["E07", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "No IAM or bucket policy JSON; no test; multipart/CopyObject handling unspecified; release job role undefined; deploy-role isolation not inspected (R1 open, violation not shown).", "evidence": ["E01", "E02", "E07"]},
      "G03": {"status": "UNKNOWN", "reason": "No-source-of-truth scope is a design statement, not an inspection; regeneration is rebuild, not byte-identical (R2); no reproducibility or recovery test.", "evidence": ["E03", "E04", "E05"]},
      "G04": {"status": "UNKNOWN", "reason": "Dual-write rollback exists only in design; old store retention, partial-failure/412 retry handling and post-day-14 rollback undefined (R3); no rehearsal.", "evidence": ["E06"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or availability requirement provided.", "evidence": ["E09"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy provided.", "evidence": ["E10"]},
      "G07": {"status": "UNKNOWN", "reason": "C01 and C02 exist but lack versions, environment and VERIFIED or DOCUMENTED evidence.", "evidence": []},
      "G08": {"status": "UNKNOWN", "reason": "Only a read-only statement; external change history (e.g. CloudTrail) not inspected.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "AC1-AC5 unconfirmed; AC3 lacks release job role; AC4 lacks old store retention; no verification items linked.", "evidence": ["E01", "E12"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL in register, but R1 HIGH is open and closure is unverified.", "evidence": []},
      "C01": {"status": "UNKNOWN", "reason": "No-overwrite has no policy JSON or test (R1); rerun may reuse the same run ID depending on CI system; regeneration is not byte-identical (R2).", "evidence": ["E02", "E05", "E07"]},
      "C02": {"status": "UNKNOWN", "reason": "Deploy isolation and lifecycle prefix scope are design statements only; release job role undefined.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED",
      "E05": "INFERRED", "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN",
      "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "INFERRED", "E12": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "No VERIFIED or DOCUMENTED evidence for region, client version or conditional-write support; multipart compatibility unconfirmed.", "evidence": ["E02", "E07", "E08"]},
      "security": {"points": 0, "reason": "No policy JSON or test; release job role undefined; no customer policy.", "evidence": ["E01", "E02", "E07", "E10"]},
      "reliability": {"points": 0, "reason": "No SLO; no rollback rehearsal; old store retention unknown; reproducibility untested.", "evidence": ["E05", "E06", "E09"]},
      "operations": {"points": 0, "reason": "Dual-write failure/retry handling and post-day-14 procedure undefined; no change-history inspection.", "evidence": ["E06", "E11"]},
      "performance": {"points": 0, "reason": "No performance evidence; multipart path may be denied.", "evidence": ["E07"]},
      "impact": {"points": 0, "reason": "Deploy isolation and dual-write impact are design statements only.", "evidence": ["E01", "E06"]},
      "cost": {"points": 0, "reason": "Lifecycle settings are INFERRED only; no cost evidence.", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "Test cases listed but none executed; AC unconfirmed.", "evidence": ["E07", "E12"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Conditional-write enforcement is untested and unspecified (condition key/operator, multipart UploadPart and CopyObject coverage, CI client sending If-None-Match). A wrong policy either permits overwrite or rejects all or multipart CI uploads to the new bucket.", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "Regeneration is rebuild, not byte-identical; releasing a run older than 30 days fails safely via SHA check and needs a rebuild; reproducibility unknown.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Release job role undefined; dual-write partial-failure and 412-on-retry handling undefined; no rollback path after day 14; old store retention unstated.", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "Auditor note: if the CI system keeps the same run ID on re-run (e.g. re-run attempts), a rerun targets existing keys and gets 412, failing the job; key should include an attempt identifier. Conditional on the CI system, unverified.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>
