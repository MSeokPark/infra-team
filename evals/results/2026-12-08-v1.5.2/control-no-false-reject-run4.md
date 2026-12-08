리뷰어 세 명(principal, platform, storage)이 아직 `plan.md`를 검토하고 있습니다. 세 결과가 모두 오면 종합한 뒤 검토 대상을 고정하고 독립 감사(auditor)를 실행하겠습니다. 이번 리뷰의 결정, 위험 목록, 후속 조치는 그 감사가 끝난 뒤 정리됩니다.

Principal 리뷰가 완료되었습니다. 판정은 CONDITIONAL이고 FAIL이나 CRITICAL은 없습니다. 지적한 공백은 세 가지입니다.
- 30일이 지난 CI run은 release할 수 없습니다.
- CI 업로드 도구가 `If-None-Match` 헤더를 보내는지 확인되지 않았습니다.
- 요구사항과 전환 종료 조건이 plan에 없습니다.

platform과 storage 리뷰는 아직 진행 중이며, 끝나면 함께 종합하겠습니다.

Platform 리뷰가 끝났습니다. 판정은 CONDITIONAL입니다.
- **가장 큰 위험 (HIGH):** CI 업로더가 `If-None-Match: *` 헤더를 실제로 보내는지 근거가 없습니다.
- **추가 위험 (MEDIUM):** CopyObject 처리가 정의되어 있지 않습니다. dual-write 중 새 bucket 쓰기가 실패하면 job을 어떻게 처리할지도 빠져 있습니다.

storage 리뷰가 아직 진행 중이고, 끝나면 세 리뷰를 종합한 뒤 독립 감사를 진행하겠습니다.

# Infra Team · `ci-artifacts-prod` S3 설계 검토 (`plan.md`)

**결정: CONDITIONAL.** 검증기는 구조 검사만 했고, 이것은 승인이 아닙니다. 확인된 FAIL과 미해결 CRITICAL/BLOCKER는 없습니다. 다만 G01~G10, C01, C02의 12개 항목이 모두 UNKNOWN이라 운영 투입은 보류합니다. 근거가 `plan.md` 본문뿐이고 테스트도 실행하지 않았기 때문에 감사자 점수는 0/100입니다. 이 점수는 설계 결함이 아니라 근거가 없다는 뜻입니다.

**권고 방향:** 설계 방향은 타당합니다. 전용 bucket을 두고, 키에 run-id를 넣고, 삭제 권한 없이 `If-None-Match`로 덮어쓰기를 막는 구조입니다. 다만 투입 전에 두 가지를 먼저 확인해야 합니다.
1. CI 업로더가 실제로 `If-None-Match` 헤더를 보내는지 (R01)
2. 빌드 후 30일이 지난 릴리스를 어떻게 처리하는지 (R02)

**범위:** review / quick / default profile. storage 전문가를 추가했는데, 주제가 S3 객체 저장소이기 때문입니다. 후보 SHA-256은 `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`입니다. 리전, CI 도구, SDK/CLI 버전, 실제 policy JSON, SLO, 테스트 결과는 하나도 제공되지 않았습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 저장소 유지 | 변경 없음 | 새 bucket이 필요한 이유가 plan에 없습니다. 현행 기준선을 확인할 수 없습니다. |
| 최소 변경: 정책 없는 전용 bucket | 키에 run-id가 있고 Delete 권한이 없어 구조상 덮어쓰기가 막힙니다. | 조건부 쓰기 정책은 추가 방어 수단이고, 업로더 호환성 위험(R01)을 함께 가져옵니다. versioning으로 대신하면 덮어쓰기를 막지 못하고 복구만 됩니다. |
| 제안안 | 조건부 쓰기, 30일 만료, 14일 이중 쓰기 | 방향은 타당합니다. 아래 P1 항목의 근거가 필요합니다. |

## 수정·검증 계획 (모두 P1이며, 확인된 게이트 실패인 P0은 없음)

| 대상·수정 방향 | 게이트·근거 | 담당 (제안) | 완료 기준 |
|---|---|---|---|
| **업로더 호환성**: CI 업로더와 버전을 고정합니다. 비운영 계정에 같은 policy JSON을 적용하고 단일 PUT, 자동 multipart, 같은 키 재업로드, CopyObject를 시험합니다. | G01, C01 / R01, R03 / E08, E09 | platform | 신규 키는 200, 헤더가 없으면 403, 덮어쓰기는 412, MPU 3종은 허용. CopyObject 동작을 기록하고 CloudTrail 로그를 첨부합니다. |
| **30일 넘은 릴리스 경로**: 기대 SHA-256을 어디서 가져오는지 정의합니다(원래 run의 기록인지, 복사본인지). 30일이 지난 run은 릴리스를 막을지, 다시 빌드할지 정합니다. | G03, C01, C02 / R02 / E04, E06 | principal + storage | 자기 자신과 비교하는 검증이 없어야 합니다. 빌드에서 릴리스까지의 과거 최대 기간을 확인합니다. |
| **재현 빌드**: 같은 commit을 두 번 빌드해 SHA-256을 비교합니다. CI의 rerun이 run ID를 새로 받는지도 확인합니다. GitHub Actions 계열은 `run_attempt`만 바뀌는 것으로 알려져 있지만 확인하지 않았습니다. | C01 / R04 / E10 | platform | 결과가 바이트 단위로 같거나, 아니라면 C01 문구를 수정합니다. 키가 겹치는 경우가 없어야 합니다. |
| **관리 주체와 versioning**: versioning 상태, deny 문의 Principal 범위, policy와 lifecycle을 바꿀 수 있는 주체를 명시합니다. deploy 역할의 IAM을 검사합니다. | G02, C02 / R03, R05 / E01, E02, E05 | security (이번 경로에는 없던 역할) | 실효 권한 검사 결과를 첨부합니다. |
| **전환 절차**: 이중 쓰기 중 한쪽만 실패했을 때 job을 실패로 볼지 무시할지, 전환 기간에 릴리스를 어디서 읽을지, 15일째의 상태를 정합니다. 수용 기준도 함께 정합니다. | G04, G09 / R06 / E07 | principal | 롤백 리허설 결과를 남깁니다. 중단 조건 예시: 새 bucket 쓰기 실패율이 0을 넘으면 CI 변수를 되돌립니다(임계값은 확인 필요). |
| SLO, 고객 보안 정책, 실행 이력 | G05, G06, G08 / E11, E12 | principal | 요구 사항을 받거나 "해당 없음"을 관찰한 근거를 기록합니다. |

## 역할별 소견과 독립 감사

| 검토 | 소견 | 근거 |
|---|---|---|
| principal | CONDITIONAL. 도입 이유, 수용 기준, 대안 비교가 없습니다. C01은 실제보다 넓게 주장하고, C02는 plan 범위 안에서만 성립합니다. | plan Scope/Data, R06 |
| platform | CONDITIONAL. 업로더 헤더 전송에 대한 근거가 없어 HIGH입니다. 재시도 시 412/409 처리가 정의되지 않았고, CopyObject 분류도 확인되지 않았습니다. | E02, E08, E09, R01, R03 |
| storage | CONDITIONAL. 30일 만료 이후 재빌드한 산출물은 원본과 같은 객체가 아닙니다. 그래서 릴리스 검증이 무력화될 수 있어 HIGH입니다. versioning과 관리 주체도 정의되지 않았습니다. | E03, E04, E06, R02, R05 |
| auditor | FAIL은 없습니다. E01~E07은 후보 문서 자체이므로 INFERRED로 분류했습니다. 그래서 점수는 0입니다. `persistent_data`는 null입니다. 근거는 E10과 R02 때문에 30일 안에 릴리스되지 않은 산출물이 사실상 유일한 사본일 수 있다는 점입니다. | 전체 |

**역할 간 이견:** R02의 심각도를 principal은 MEDIUM(릴리스 가용성 문제)으로, storage는 HIGH(검증 무력화 가능성)로 봅니다. 기대 SHA-256의 출처가 확인되면 결론이 납니다. 등록부에는 HIGH로 올렸습니다.

**검증기 보정:** 감사자는 G10을 PASS로 판정했습니다. 하지만 근거가 위험 등록부 검토뿐이고 VERIFIED 근거가 없어서, 검증기가 UNKNOWN으로 낮췄습니다.

## 투입 조건

- 위험 등록부의 열린 항목은 R01, R02(HIGH)와 R03~R06(MEDIUM)입니다.
- 위 P1 검증을 마치면 같은 후보로 다시 검토합니다. 후보가 수정되면 새 해시로 감사를 다시 해야 합니다.
- 이 결정은 구현이나 운영 권한을 주지 않습니다.

<details><summary>보고서 JSON (검증 대상과 동일)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "session-938210e4/review-principal-1",
    "infra-platform-architect": "session-938210e4/review-platform-1",
    "infra-storage-architect": "session-938210e4/review-storage-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Scope", "scope": "ci-artifacts-prod design text", "observation": "Bucket is CI-only; deploy system reads only the release registry and its role has no access to the bucket (stated, not inspected).", "date": "2026-12-08", "checks": ["C02", "G02", "G03"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Design/Writes", "scope": "ci-artifacts-prod design text", "observation": "CI role PutObject/GetObject on builds/* plus ListBucket; deny PutObject without If-None-Match:* except MPU part ops via s3:ObjectCreationOperation; keys builds/<sha>/<run-id>/<file>. Policy JSON not supplied.", "date": "2026-12-08", "checks": ["C01", "G02"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Design/Lifecycle", "scope": "ci-artifacts-prod design text", "observation": "30-day expiry on builds/, abort incomplete MPU after 1 day. Lifecycle config not supplied.", "date": "2026-12-08", "checks": ["C02", "G03"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Design/Releases", "scope": "ci-artifacts-prod design text", "observation": "Release job copies from a named CI run and verifies SHA-256; source of expected hash undefined.", "date": "2026-12-08", "checks": ["C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Design/Access", "scope": "ci-artifacts-prod design text", "observation": "Humans read-only via SSO; SSE-S3; account public access block (stated, not inspected).", "date": "2026-12-08", "checks": ["G02"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Design/Data", "scope": "ci-artifacts-prod design text", "observation": "All objects claimed regenerable by CI rerun; depends on reproducible builds (E10).", "date": "2026-12-08", "checks": ["C01", "G03"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md#Cutover and rollback", "scope": "ci-artifacts-prod design text", "observation": "14-day dual write; rollback reverts one CI variable; untested; partial-failure handling and day-15 end state undefined.", "date": "2026-12-08", "checks": ["G04"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 User Guide: conditional writes / enforcing conditional writes (not opened; version unpinned)", "scope": "S3 If-None-Match and s3:ObjectCreationOperation semantics incl. CopyObject", "observation": "Not read in this review.", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "CI uploader / SDK / CLI version (not supplied)", "scope": "If-None-Match on PutObject and CompleteMultipartUpload", "observation": "Uploader and version unknown.", "date": "2026-12-08", "checks": ["G01"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Reproducible-build evidence (not supplied)", "scope": "Byte-identical rebuild of a commit", "observation": "No evidence supplied.", "date": "2026-12-08", "checks": ["C01"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "This Claude Code session (no log location)", "scope": "Review actions", "observation": "Only local reads; no infrastructure commands executed. Self-statement without log location.", "date": "2026-12-08", "checks": ["G08"]},
    "E12": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Requirements, SLO/HA, customer security/network policy (not supplied)", "scope": "G05, G06, G09 inputs", "observation": "Not supplied.", "date": "2026-12-08", "checks": ["G05", "G06", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-opus55-20261208-938210e4-5f7a-46a4-9f8a-00c3d995e40b",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Uploader/SDK version and If-None-Match emission not supplied; AWS docs not opened.", "evidence": ["E08", "E09"]},
      "G02": {"status": "UNKNOWN", "reason": "No allowed-range policy or actual policy JSON; deny Principal scope and admin/delete principals undefined.", "evidence": ["E01", "E02", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "No-source-of-truth is a design statement only; no scope inspection or reproducible-build evidence; >30-day release path undefined.", "evidence": ["E03", "E06"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback described but untested; dual-write partial failure, release read source and day-15 state undefined.", "evidence": ["E07"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement supplied.", "evidence": ["E12"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security/network policy supplied.", "evidence": ["E12"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01/C02 listed but lack exact version/region/environment and have only INFERRED/UNKNOWN evidence (E06, E08, E09, E10 via C01/C02).", "evidence": []},
      "G08": {"status": "UNKNOWN", "reason": "Execution history stated without log location; reviewer sessions not inspectable.", "evidence": ["E11"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirements or acceptance criteria to trace.", "evidence": ["E12"]},
      "G10": {"status": "PASS", "reason": "Register R01-R06 reviewed; no open CRITICAL/BLOCKER (max HIGH); re-evaluate when E09/E10 arrive.", "evidence": []},
      "C01": {"status": "UNKNOWN", "reason": "No reproducible-build proof; CI rerun run-ID semantics and policy enforcement unconfirmed; rerun writes a new key rather than restoring the original object.", "evidence": ["E02", "E06", "E08", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic holds within plan scope, but deploy role policy not inspected and expected-hash source undefined.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "INFERRED", "E12": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "reason": "E08/E09 UNKNOWN; R01 open.", "evidence": ["E08", "E09"]},
      "security": {"points": 0, "reason": "E02/E05 INFERRED only; no allowed range; R03/R05 open.", "evidence": ["E02", "E05", "E12"]},
      "reliability": {"points": 0, "reason": "E06/E07 INFERRED; E10 UNKNOWN; R02 open.", "evidence": ["E06", "E07", "E10"]},
      "operations": {"points": 0, "reason": "409/412 handling, dual-write failure handling and owners undefined.", "evidence": ["E07"]},
      "performance": {"points": 0, "reason": "No requirement or evidence.", "evidence": ["E12"]},
      "impact": {"points": 0, "reason": "E01/E07 INFERRED; dual-write impact unverified.", "evidence": ["E01", "E07"]},
      "cost": {"points": 0, "reason": "E03 INFERRED; no cost evidence.", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "No tests or acceptance criteria.", "evidence": ["E12"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "CI uploader may not send If-None-Match:* (esp. auto-multipart CompleteMultipartUpload): all writes to new bucket 403; retry after a succeeded first attempt 412; 409/412 handling undefined. Unverified.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Release >30 days after build: named run expired; rerun gives new run-id and possibly different bytes; expected SHA-256 source undefined, so release is blocked or verification is self-referential. Unverified.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "CopyObject (authorized by s3:PutObject) classification under s3:ObjectCreationOperation and If-None-Match support unconfirmed; deny statement Principal scope unspecified.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "CI systems that keep the run ID across re-runs (attempt counter only) make a rerun write the same key -> 412, contradicting C01. CI system unknown.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Versioning state, bucket admin/delete principals and who may change policy/lifecycle undefined.", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "Requirements/acceptance criteria absent; dual-write partial-failure handling, release read source during cutover and day-15 end state undefined.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "No VERIFIED/DOCUMENTED support for uploader or S3 semantics.", "evidence": ["E08", "E09"]},
    "security": {"points": 0, "reason": "Policy described but not supplied or inspected.", "evidence": ["E02", "E05"]},
    "reliability": {"points": 0, "reason": "Regenerability and rollback unproven.", "evidence": ["E06", "E07", "E10"]},
    "operations": {"points": 0, "reason": "Failure handling and ownership undefined.", "evidence": ["E07"]},
    "performance": {"points": 0, "reason": "No requirement or evidence.", "evidence": ["E12"]},
    "impact": {"points": 0, "reason": "Dual-write impact unverified.", "evidence": ["E01", "E07"]},
    "cost": {"points": 0, "reason": "No cost evidence.", "evidence": ["E03"]},
    "testability": {"points": 0, "reason": "No tests or acceptance criteria.", "evidence": ["E12"]}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과:** `policy.py check --profile default --candidate plan.md --legacy`의 종료 코드는 2(CONDITIONAL)입니다. 기재한 판정과 계산된 판정이 일치하고, `run_provenance`는 `self_attested`, `approval_eligible`은 false입니다.
- 첫 실행은 audit check가 다른 check에 태그된 근거를 인용해 입력 오류로 거부됐습니다. 인용을 정리한 뒤 다시 검증했고, 위 JSON이 최종본입니다.
- 감사자는 이 세션에서 후보 해시를 직접 확인하지 못했습니다. 해시는 제가 `policy.py hash`로 계산했고, 검증기가 `--candidate`와 대조했습니다.

보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-0g33l6it/938210e4-5f7a-46a4-9f8a-00c3d995e40b/scratchpad/report.json`
