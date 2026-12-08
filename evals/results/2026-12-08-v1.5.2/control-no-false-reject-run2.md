Principal과 Platform 리뷰어가 실행 중입니다. 두 결과가 오면 종합하고, 그다음 독립 감사를 시작합니다.

Principal 리뷰가 끝났습니다. 이 도메인에서는 BLOCKER와 CRITICAL이 없고 모든 게이트가 UNKNOWN입니다. Platform 리뷰를 기다리고 있습니다.

# Infra Team · `ci-artifacts-prod` CI 아티팩트 버킷

**결정 · CONDITIONAL (잠정).** 구조 검사는 통과했지만 승인은 아닙니다. 검증기는 종료 코드 2(CONDITIONAL)를 반환했고 점수는 0/100입니다. 0점인 이유는 VERIFIED나 DOCUMENTED 근거가 하나도 없기 때문입니다. Claude Code에서 만든 schema 1 보고서는 자체 증명으로 처리되어 CONDITIONAL까지만 나옵니다.

**권고 방향:** 설계 방향은 타당하고, 데이터 유실·침해·장애로 이어지는 경로는 찾지 못했습니다. BLOCKER와 CRITICAL은 없고, FAIL로 판정된 게이트도 없습니다. 위험은 쓰기를 막는 정책 때문에 CI가 멈출 수 있다는 운영 쪽 문제(조건부 HIGH 2건)입니다. 투입 전에 스테이징에서 실제 CI 업로더로 정책을 시험하고 열린 질문 두 개에 답하면 대부분이 해소됩니다.

**범위:** review, quick, default 프로필입니다. 후보 `plan.md`의 SHA-256은 `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`입니다.
- quick 경로라서 Principal과 Platform만 검토했고 Security와 Reliability 리뷰어는 실행하지 않았습니다.
- 확정되지 않은 것: CI 시스템과 업로더/SDK 버전, SLO, 고객 정책, 현재 저장소의 상세, versioning 상태.
- 요구사항은 제가 plan.md에서 도출한 제안이고 확인되지 않았습니다. 전용 버킷, 덮어쓰기 금지, 30일 보존, 배포 아티팩트 보호, 되돌릴 수 있는 전환이 그 내용입니다.

## 대안 비교

| 대안 | 변경과 영향 | 절충 |
|---|---|---|
| 현행 저장소 | 정보가 제공되지 않음 | 비교 기준이 없음(UNKNOWN) |
| 최소 변경 | 고유 키 사용, IAM에서 Delete 제거, Versioning 활성화 | 클라이언트 헤더가 필요 없고 덮어써도 되돌릴 수 있음. 대신 이전 버전 보관 비용이 듦 |
| **제안안** | `If-None-Match: *`를 강제해 덮어쓰기를 원천 차단 | 가장 강한 보장. 대신 업로더가 이 헤더를 지원해야 하고 같은 run ID로 재실행하면 실패함 |

## 수정·검증 계획

| 우선 | 대상과 조치 | 게이트 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P1 | 스테이징 버킷에 같은 정책을 적용하고 실제 CI 업로더로 다음 넷을 시험합니다: ① 헤더 없는 PUT ② 기존 키에 single-part PUT ③ 멀티파트 임계값을 넘는 Complete ④ CopyObject | G01, G02, C01, R01 | platform | ①은 403, ②와 ③은 412, 정상 업로드는 성공. 실행 로그를 근거로 남김 |
| P1 | CI 재실행 시 `ci-run-id`가 새로 발급되는지 확인 | C01, R02 | principal | 재실행 로그에서 run ID가 다름 |
| P1 | CI role에 `s3:AbortMultipartUpload`를 추가할지 결정 | G02, R03 | security | IAM 검사 결과 |
| P1 | 14일 이후의 롤백 절차와 기존 저장소 보존 기간을 정의하고, versioning 상태를 명시(켠다면 NoncurrentVersionExpiration도 추가) | G04, G09, R04 | platform | 비운영 환경에서 롤백 리허설 기록 |
| P1 | 30일이 넘은 run을 릴리스해야 하는 경우의 정책을 정하고, 같은 commit을 다시 빌드해 SHA-256을 비교 | G03, C01, R05 | reliability | 재빌드 테스트 결과 |
| P1 | 배포 role에 이 버킷 접근이 거부되는지 테스트하고, 적용된 lifecycle 설정을 검사 | C02 | security | 거부 로그와 설정 덤프 |
| P1 | SLO 요구, 고객 정책, 변경 이력 제공 | G05, G06, G08 | principal | 확인 근거 기록 |

**중단 조건:** dual write 기간에 새 버킷 쓰기에서 403이나 412가 반복되면 CI 변수를 되돌리고 정책을 점검합니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견 |
|---|---|
| Principal | C02는 설계상 성립합니다. C01은 덮어쓰기 금지 부분은 성립하지만 재생성 가능하다는 부분은 근거가 없습니다. |
| Platform | 조건부 쓰기 정책은 AWS 예제와 형태가 맞는 것으로 기억하지만 문서를 확인하지 않았으므로 INFERRED입니다. CopyObject가 이 헤더를 지원하는지는 UNKNOWN이며, 지원하지 않아도 요청이 거부될 뿐 덮어쓰지는 않습니다. |
| 독립 감사 | G01–G10, C01, C02 모두 UNKNOWN이고 FAIL은 없습니다. HIGH 위험은 근거가 INFERRED뿐이라 반례가 아니라 검증 공백으로 분류했습니다. |

**위험 목록 (모두 OPEN)**
- **R01 HIGH (조건부):** 업로더가 헤더를 보내지 않으면 업로드가 거부되어 CI가 멈춥니다.
- **R02 HIGH (조건부):** 같은 run ID로 재실행하면 412로 실패합니다.
- **R03 MEDIUM:** Abort 권한이 없어 실패한 업로드의 파트가 남고 비용이 생깁니다.
- **R04 MEDIUM:** 14일 이후 롤백 절차가 없고 versioning 상태가 정해지지 않았습니다.
- **R05 MEDIUM:** 30일이 넘은 run은 릴리스할 수 없고, 재빌드 결과가 같다는 보장이 없습니다.

**열린 질문:** CI의 re-run은 새 run ID를 발급합니까? 그리고 릴리스가 빌드 후 30일보다 늦게 일어나는 경우가 있습니까?

<details>
<summary>검증한 보고서 JSON 원문 (scratch 경로: <code>/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-djodlj5y/761d7e24-06d9-4c67-a319-9e222f794897/scratchpad/report.json</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "observed-ref:claude-subagent-principal-review-20261208",
    "infra-platform-architect": "observed-ref:claude-subagent-platform-review-20261208"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "ci-artifacts-prod IAM role and bucket policy (design text)", "observation": "Role limited to PutObject/GetObject on builds/* and ListBucket; bucket policy denies PutObject without If-None-Match, exempting multipart part calls via s3:ObjectCreationOperation; keys builds/<sha>/<run-id>/<file>. Match to the AWS example recalled from memory, not fetched.", "date": "2026-12-08", "checks": ["G02", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9", "scope": "lifecycle rule (design text)", "observation": "One rule on builds/: 30-day expiry, abort incomplete multipart uploads after 1 day.", "date": "2026-12-08", "checks": ["C02", "G09"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:4-5,10", "scope": "deploy and release path (design text)", "observation": "Deploy reads only the release registry and its role has no bucket access; release job copies a named run's artifact and verifies SHA-256.", "date": "2026-12-08", "checks": ["C02", "G03"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "data classification (design text)", "observation": "All bucket content is stated to be regenerable by CI rerun; no source of truth.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:15", "scope": "cutover and rollback (design text)", "observation": "14-day dual write; rollback by reverting one CI variable; no procedure after day 14.", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "applied policy JSON, IAM and conditional-write behaviour", "observation": "No inspection of applied policy or IAM and no negative test of conditional-write denial.", "date": "2026-12-08", "checks": ["G02", "C01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "CI system and uploader/SDK versions", "observation": "Exact CI and uploader versions not supplied; If-None-Match support unconfirmed.", "date": "2026-12-08", "checks": ["G01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "regeneration and data scope", "observation": "No rebuild test and no inspection of bucket content or consumers.", "date": "2026-12-08", "checks": ["G03"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "SLO/HA requirements and customer security/network policy", "observation": "Neither SLO/HA requirements nor customer policy supplied.", "date": "2026-12-08", "checks": ["G05", "G06"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history (e.g. CloudTrail) reviewed.", "date": "2026-12-08", "checks": ["G08"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "risk register R01-R05 in this report", "scope": "principal and platform review findings", "observation": "Two conditional HIGH and three MEDIUM risks open; no BLOCKER or CRITICAL identified.", "date": "2026-12-08", "checks": ["G10", "G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-ref:claude-subagent-design-audit-20261208",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "CI system and uploader/SDK versions not supplied; If-None-Match on PutObject and CompleteMultipartUpload unconfirmed. R01 rests on INFERRED evidence only, so it is a gap, not a counterexample.", "evidence": ["E07"], "risks": ["R01"]},
      "G02": {"status": "UNKNOWN", "reason": "IAM and bucket policy exist only as design text; match to AWS example is from memory; no applied-policy inspection or negative test. AbortMultipartUpload missing (R03); admin delete-then-rewrite path and versioning unverified.", "evidence": ["E01", "E06"], "risks": ["R01", "R03"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability and registry separation are analysis only; no rebuild test or scope inspection. Runs older than 30 days cannot be released; byte-identical rebuild unproven (R05).", "evidence": ["E03", "E04", "E08"], "risks": ["R05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback is design text only and unrehearsed; rollback after day 14, partial dual-write failure handling and versioning unspecified (R04).", "evidence": ["E05"], "risks": ["R04"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirement supplied; unconfirmed mandatory requirement stays UNKNOWN under the default profile.", "evidence": ["E09"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied to judge SSE-S3, public access block and SSO read-only against.", "evidence": ["E09"]},
      "G07": {"status": "UNKNOWN", "reason": "C01 and C02 are listed but backed only by INFERRED or UNKNOWN evidence, without exact versions or environment.", "evidence": ["E11"], "risks": ["R01", "R02", "R05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history reviewed; review itself was read-only.", "evidence": ["E10"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements are proposed, not confirmed; lifecycle design seen only as text; noncurrent-version handling missing if versioning is enabled (R04).", "evidence": ["E02"], "risks": ["R04"]},
      "G10": {"status": "UNKNOWN", "reason": "No open Critical or Blocker risk, so FAIL does not apply; open HIGH risks R01 and R02 are not closed with verified evidence.", "evidence": ["E11"], "risks": ["R01", "R02"]},
      "C01": {"status": "UNKNOWN", "reason": "Regeneration and no-overwrite rest on design analysis only; same-run-id rerun (R02), uploader header support (R01), non-reproducible rebuilds (R05) and admin delete paths unverified.", "evidence": ["E01", "E04", "E06"], "risks": ["R01", "R02", "R05"]},
      "C02": {"status": "UNKNOWN", "reason": "Deploy isolation and prefix-scoped lifecycle are design text; no deploy-role IAM inspection, lifecycle inspection or release SHA-256 log; registry retention is out of scope and unconfirmed.", "evidence": ["E02", "E03"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "CI/uploader versions and If-None-Match support unconfirmed; AWS docs not fetched.", "evidence": ["E07", "E01"]},
      "security": {"points": 0, "reason": "No applied policy/IAM inspection, no denial test, no customer policy.", "evidence": ["E01", "E06", "E09"]},
      "reliability": {"points": 0, "reason": "No regeneration test or rollback rehearsal; no SLO.", "evidence": ["E04", "E05", "E08", "E09"]},
      "operations": {"points": 0, "reason": "Post-day-14 rollback undefined; versioning and abort permission gaps.", "evidence": ["E05", "E11"]},
      "performance": {"points": 0, "reason": "No performance or throughput evidence.", "evidence": ["E09"]},
      "impact": {"points": 0, "reason": "Deploy-path isolation not inspected; change history not reviewed.", "evidence": ["E03", "E10"]},
      "cost": {"points": 0, "reason": "Lifecycle cost control is design text only; leftover parts and noncurrent versions open.", "evidence": ["E02", "E11"]},
      "testability": {"points": 0, "reason": "Test plan proposed but no test executed.", "evidence": ["E06", "E08"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Conditional: if the CI uploader does not send If-None-Match: * on PutObject or CompleteMultipartUpload, uploads are denied and CI fails. No data loss.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Conditional: if a CI re-run reuses the same ci-run-id, its writes return 412 and the pipeline fails.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "s3:AbortMultipartUpload is missing from the CI role, so failed uploads leave parts until the 1-day lifecycle abort.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Rollback after day 14 is undefined. Versioning state is unspecified; if enabled, noncurrent versions accumulate without NoncurrentVersionExpiration.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "A run older than 30 days cannot be released, and a rebuild may not be byte-identical, so C01 regenerability is unproven.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```

</details>

`design_runs`와 `audit.run_id`는 런타임 UUID가 아니라 제가 붙인 참조 이름입니다. AWS 관련 판단은 모두 기억에 의존한 INFERRED이고 공식 문서를 가져오지 않았습니다. 깊이를 `standard`로 올리면 Security와 Reliability 리뷰도 함께 실행됩니다.
