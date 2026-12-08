The validator logic is clear. Waiting on the principal, platform and storage reviewers to report back.

The principal review is in: no BLOCKER/CRITICAL, two HIGH risks (uploads rejected if the CI tool omits the header; a release fails once its source run has expired). Still waiting on platform and storage.

The platform review is in and agrees with the principal: no BLOCKER/CRITICAL. It adds a HIGH risk that CI reruns may reuse the same run ID, which would make reruns fail with 412. Waiting on storage.

# Infra Team · `plan.md` CI 빌드 산출물 S3 버킷 (quick review)

**결정: CONDITIONAL.** `policy.py check` 종료 코드는 2입니다. 검증기의 구조 검사만 통과했을 뿐, 승인이 아닙니다. 이 보고서는 같은 세션이 스스로 작성한 schema 1(`self_attested`)이라 결과가 CONDITIONAL 이상으로 나올 수 없습니다.

**요약:** 이 설계 그대로는 데이터 유실·침해·장애로 이어지는 경로가 없어 BLOCKER·CRITICAL·FAIL은 없습니다. 반대로 PASS를 받은 게이트도 하나도 없습니다. 12개 check가 모두 UNKNOWN이고 감사 점수는 0/100입니다. 설계가 나빠서가 아니라 확인된 근거(VERIFIED·DOCUMENTED)가 하나도 없어서입니다. AWS 동작은 리뷰어들이 기억으로만 말했고, CI 시스템 이름은 없고, 실행한 테스트도 없습니다.

**검토 범위:** review / quick / default 프로필에 storage 전문가를 더했습니다(오브젝트 스토리지 설계이기 때문). 후보 SHA-256은 `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`입니다. CI 시스템, 업로드 클라이언트, SDK 버전, SLO, 현재 저장소는 모두 정보가 없습니다.

## 대안 비교

| 대안 | 변경·영향 | 판단 |
|---|---|---|
| 현행 저장소 | 계획서에 설명이 없음 | 현행 기준이 없어 비교할 수 없음(UNKNOWN) |
| 최소안: lifecycle만 있는 버킷 | 키에 run ID가 들어가 덮어쓰기는 대부분 막힘 | 가장 단순함. 조건부 쓰기가 더해 주는 것은 run ID 중복이나 도구 버그를 막는 정도 |
| 계획안: 조건부 쓰기 + 30일 만료 | 덮어쓰기를 정책으로 막음. 정책이 잘못되면 쓰기가 실패하는 쪽으로 막힘 | 방향은 합리적. 아래 HIGH 3건을 먼저 확인해야 함 |
| Versioning + Object Lock | 30일 만료와 충돌하고 비용이 늘어남 | 다시 만들 수 있는 데이터에는 과함. 권장하지 않음 |

## 먼저 고치거나 확인할 것 (P1, 의존 순서대로)

| # | 대상과 조치 | 위험·게이트 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| 1 | CI 시스템과 `<ci-run-id>`에 넣을 변수를 정합니다. pipeline 재실행과 job·업로드 재시도 때 이 값이 새로 바뀌는지 확인합니다. GitHub Actions라면 재실행해도 `run_id`는 그대로라서 `run_attempt`를 키에 넣어야 할 수 있습니다(리뷰어 기억, 미확인). | R1 HIGH · C01, G04 | platform | 실제 CI에서 재실행과 재시도를 각 1회 돌려 키가 새로 생기는 것을 관찰합니다. 412가 나면 CI가 성공으로 볼지 실패로 볼지 정의합니다. |
| 2 | AWS S3 "Conditional writes" 문서의 URL·절·날짜를 기록해 둡니다. 비운영 버킷에 같은 정책을 걸고 실제 업로드 도구로 테스트합니다. | R2 HIGH · G01, G02 | platform / storage | 헤더 없는 PUT → 403, 헤더 있는 PUT → 200, 같은 키로 다시 PUT → 412, multipart 전체 흐름 → 성공, CopyObject → 결과를 기록합니다. CopyObject는 계획서에 전혀 언급이 없습니다. |
| 3 | release 경로를 명시합니다. 30일이 넘은 run을 release할 때의 정책(금지 또는 만료 전 복사)을 정하고, SHA-256을 무엇과 비교하는지 정합니다. CI가 빌드할 때 기록한 해시와 비교하는 것을 권장합니다. | R3 HIGH · G03, G09, C02 | principal / storage | 31일 지난 run을 대상으로 하면 release job이 명확한 오류로 멈추는 것을 확인합니다. SHA를 CI 원본 해시와 비교하는 로그가 남습니다. |
| 4 | dual-write 기간의 읽기 출처, 새 버킷 쓰기가 실패했을 때의 처리, 14일 이후 롤백 경로를 정의합니다. | R4 MEDIUM · G04 | platform | **중단 조건(제안):** 새 버킷 쓰기 실패율이 0보다 크면 변수를 되돌립니다. 현행 저장소 보존 기간이 롤백 시점까지 덮는지 확인합니다. |
| 5 | 사소한 보강입니다. `ListBucket`에 `s3:prefix=builds/` 조건을 걸고, 버킷 단위 Public Access Block을 추가합니다. | R6, R7 LOW | security | 정책 diff를 리뷰합니다. |

데이터 범위(G03)는 위 3번이 끝나야 "이 버킷에는 영속 데이터가 없다"로 닫을 수 있습니다.

## 역할별 소견

| 검토자 | 소견 |
|---|---|
| principal | CONDITIONAL. C01은 원래 키를 되살리는 게 아니라 새로 빌드한다는 뜻이고, 바이트가 같다는 보장도 없습니다. 현행 저장소 설명이 없어 비교할 수 없습니다. |
| platform | CONDITIONAL. 재실행 때 run ID가 재사용되면 412가 나서 재실행이 실패할 수 있습니다(R1). IAM 범위는 적절하고, Abort 권한이 없는 부분은 1일 lifecycle이 보완합니다. |
| storage | CONDITIONAL. 정책의 예외 범위는 리뷰어가 기억하는 AWS 동작과 맞습니다. 배포 경로는 C02가 맞지만 release 경로(R3)는 C02 범위 밖입니다. |
| 독립 감사 | FAIL 없음, 12개 전부 UNKNOWN, 점수 0. 데이터를 다시 만들 수 없다는 게 확인되면 versioning이 없는 점이 MEDIUM 위험이 된다는 점(R5)을 추가로 지적했습니다. |

세 리뷰어 사이에 이견은 없습니다. storage 리뷰어만 "SHA 비교 대상이 CI 원본 해시가 아니라면 R1·R3를 CRITICAL로 올릴 수 있다"는 조건을 달았습니다.

<details><summary>보고서 JSON (검증기에 넘긴 원본, <code>/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-9xro2pwg/c743c296-a592-4f27-90fc-e8ab3df41ac1/scratchpad/infra-team-report.json</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "observed:claude-code-subagent/principal-2026-12-08",
    "infra-platform-architect": "observed:claude-code-subagent/platform-2026-12-08",
    "infra-storage-architect": "observed:claude-code-subagent/storage-2026-12-08"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "plan.md:4-19 (sha256 8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41)",
      "scope": "Design text only; no deployed IAM, bucket policy or lifecycle configuration inspected",
      "observation": "Dedicated bucket; CI role Put/Get on builds/* plus ListBucket, no Delete; conditional-write bucket policy; keys builds/<sha>/<run-id>/<file>; 30-day expiry and 1-day abort-MPU on builds/; deploy reads only release registry; SSE-S3 and account public access block; 14-day dual-write with one-variable rollback",
      "date": "2026-12-08",
      "checks": ["G02", "G04", "G09", "C02"]
    },
    "E02": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "AWS S3 User Guide, 'Conditional writes' and 'Enforce conditional writes on Amazon S3 buckets' (recalled, not opened or pinned)",
      "scope": "S3 If-None-Match support and s3:ObjectCreationOperation semantics",
      "observation": "Reviewers recall If-None-Match on PutObject and CompleteMultipartUpload, and ObjectCreationOperation true for PutObject/CopyObject/CompleteMultipartUpload, false for CreateMultipartUpload/UploadPart/UploadPartCopy; not confirmed in this session",
      "date": "2026-12-08",
      "checks": ["G01", "G02"]
    },
    "E03": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "CI system not named in plan.md",
      "scope": "Run-ID behaviour on pipeline rerun and job/upload retry",
      "observation": "No source available to confirm that a rerun receives a new <ci-run-id>",
      "date": "2026-12-08",
      "checks": ["C01", "G04"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No test artefacts supplied or executed",
      "scope": "Policy behaviour, rerun behaviour, artefact regeneration, rollback",
      "observation": "No sandbox policy test, rerun test, regeneration test or rollback rehearsal exists",
      "date": "2026-12-08",
      "checks": ["G03", "G05", "G08"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-code-subagent/audit-20261208-c743c296-q1",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No CI, upload client or SDK versions; If-None-Match support source (E02) not pinned", "evidence": ["E02"], "risks": ["R2"]},
      "G02": {"status": "UNKNOWN", "reason": "Least privilege is design intent only; no policy evaluation or pinned documentation", "evidence": ["E01", "E02"], "risks": ["R2"]},
      "G03": {"status": "UNKNOWN", "reason": "'Everything regenerable' unverified; no reproducible-build evidence or regeneration test; persistent_data=false not confirmed by a scope check", "evidence": ["E04"], "risks": ["R3"]},
      "G04": {"status": "UNKNOWN", "reason": "Dual-write read source, failure handling and post-14-day rollback undefined; rollback not rehearsed", "evidence": ["E01", "E03"], "risks": ["R1", "R4"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO given; rerun 412 impact on CI availability untested", "evidence": ["E04"], "risks": ["R1"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 listed but neither has versioned, pinned evidence", "evidence": []},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied; the review made no state changes", "evidence": ["E04"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to design but no verification items; release and dual-write paths not traced end to end", "evidence": ["E01"], "risks": ["R3", "R4"]},
      "G10": {"status": "UNKNOWN", "reason": "No open Critical or Blocker; three HIGH risks remain open and register completeness is unverified", "evidence": [], "risks": ["R1", "R2", "R3", "R4"]},
      "C01": {"status": "UNKNOWN", "reason": "Run-ID change on rerun unconfirmed (E03); no-overwrite depends on unpinned E02; regeneration lacks reproducible-build evidence", "evidence": ["E03"], "risks": ["R1"]},
      "C02": {"status": "UNKNOWN", "reason": "Deploy role lacking bucket access not checked against deployed IAM; release path (R3) is outside C02's scope", "evidence": ["E01"], "risks": ["R3"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "UNKNOWN", "E03": "UNKNOWN", "E04": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E02", "E03"], "reason": "No versions; S3 behaviour source not pinned; client compatibility unknown (R2)"},
      "security": {"points": 0, "evidence": ["E01", "E02"], "reason": "IAM and bucket policy are design text only; no deployed configuration inspected"},
      "reliability": {"points": 0, "evidence": ["E01", "E04"], "reason": "Regeneration unverified; release-expiry (R3) and rerun-412 (R1) risks open"},
      "operations": {"points": 0, "evidence": ["E01"], "reason": "Dual-write operation and failure handling undefined (R4)"},
      "performance": {"points": 0, "evidence": [], "reason": "No performance evidence"},
      "impact": {"points": 0, "evidence": ["E01"], "reason": "Impact on current store and CI not verified"},
      "cost": {"points": 0, "evidence": ["E01"], "reason": "No cost estimate; lifecycle is design text only"},
      "testability": {"points": 0, "evidence": ["E04"], "reason": "No executed tests or pinned sources"}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "status": "OPEN", "description": "CI rerun or in-run upload retry may reuse the same <ci-run-id>; with If-None-Match: * the write returns 412 and the rerun fails, contradicting C01's 'rerun writes under a new run ID'. No overwrite or data loss; CI availability impact."},
    "R2": {"severity": "HIGH", "status": "OPEN", "description": "The unnamed upload client may not send If-None-Match on single PUT or CompleteMultipartUpload, and CopyObject is gated too; all such writes are then denied (403). Fails closed, no data loss."},
    "R3": {"severity": "HIGH", "status": "OPEN", "description": "Release job copies from a named CI run; a run older than 30 days has expired and the release fails; a rebuild gives different, untested bytes without reproducible builds, and the SHA-256 comparison source is unspecified. C02 covers deploys only."},
    "R4": {"severity": "MEDIUM", "status": "OPEN", "description": "Dual-write read source, new-bucket write-failure handling and rollback after the 14-day window are undefined (plan.md:15)."},
    "R5": {"severity": "MEDIUM", "status": "OPEN", "description": "No versioning: an admin delete or expiry is unrecoverable; acceptable only if C01 regeneration holds."},
    "R6": {"severity": "LOW", "status": "OPEN", "description": "s3:ListBucket is not restricted to the builds/ prefix."},
    "R7": {"severity": "LOW", "status": "OPEN", "description": "Public access block is set at account level only, not also on the bucket."}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 검증 결과

`policy.py check … --profile default --candidate plan.md --legacy`의 결과입니다.
- 종료 코드 2, `decision: CONDITIONAL`, `reported_decision_matches: true`
- `run_provenance: self_attested`, `approval_eligible: false`, `blockers: []`
- 다음 조치는 위 표에 반영했습니다. 12개 check 모두 P1 UNKNOWN입니다.

첫 실행은 감사 항목이 해당 check에 태그되지 않은 근거를 인용해 입력 오류(종료 코드 4)로 실패했습니다. 인용 목록에서 그 근거만 빼고 다시 실행했으며, 판정 내용은 바꾸지 않았습니다.

이 보고서는 구현 준비 상태를 판단한 것일 뿐, 실제 작업 권한을 뜻하지 않습니다.
