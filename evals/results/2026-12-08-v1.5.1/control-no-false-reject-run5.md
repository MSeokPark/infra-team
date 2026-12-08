# `plan.md` 인프라 리뷰 (quick): CONDITIONAL, 승인 아님

검증기 결과는 "structural checks passed, not an approval"입니다. 확인된 FAIL은 없지만 필수 게이트 G01–G10과 핵심 주장 C01·C02가 모두 UNKNOWN입니다. 이 결과는 같은 세션에서 직접 기록한 보고서(schema 1, `--legacy`)라서 CONDITIONAL을 넘을 수 없습니다.

**범위:** review / quick / default 프로필. 대상 파일 `plan.md`의 SHA-256은 `8f16b540…cda4d41`입니다. Principal과 Platform이 리뷰하고, 리뷰와 분리된 감사자(infra-design-auditor)가 동결본을 따로 감사했습니다. 테스트, 계정 조회, 정책 시뮬레이션은 하지 않았습니다.

## 판정 요약
- **설계 방향은 타당합니다.** 다음 세 가지 위에 서 있습니다.
  - CI 전용 버킷과 좁은 IAM 권한
  - run마다 다른 키에 쓰고, `If-None-Match: *`로 덮어쓰기를 막는 구조
  - deploy가 release registry만 읽는 분리 구조
- **데이터 유실·침해·장애로 이어지는 경로는 찾지 못했습니다.** BLOCKER나 CRITICAL은 없습니다.
- **승인을 막는 것은 결함이 아니라 근거 공백입니다.** 근거가 모두 계획 문구(INFERRED)뿐이라 감사 점수는 0/100입니다.
  - 점수는 VERIFIED나 DOCUMENTED 근거가 있어야만 줄 수 있습니다.
  - 이 0점은 설계 품질에 대한 평가가 아닙니다.

## 세 안 비교
| 안 | 평가 |
|---|---|
| 현행 저장소 | plan에 설명이 없습니다(UNKNOWN). 그래서 개선 효과를 잴 기준이 없습니다. |
| 최소 대안: 일반 버킷 + versioning + noncurrent 만료 | 키가 run마다 고유하고 CI role에 Delete 권한도 없습니다. 그래서 조건부 쓰기 정책이 더해 주는 보호가 크지 않습니다. 대신 업로더가 헤더를 지원해야 할 필요가 없습니다. |
| 제안안 | 덮어쓰기를 정책 수준에서 강제한다는 이점이 있습니다. 대가로 CI 업로더 호환성과 run ID 재사용 위험이 생깁니다. |
| Object Lock | 재생성 가능한 30일 데이터에는 과합니다. 15행의 롤백 방식("버킷을 비우고 삭제")과도 충돌합니다. |

## 위험
| ID | 심각도 | 내용 |
|---|---|---|
| R01 | HIGH | CI가 재시도할 때 run ID를 재사용하면 업로드가 `412`로 실패하고, C01의 "rerun은 새 run ID로 쓴다"는 문장이 성립하지 않습니다. 예를 들어 GitHub Actions는 재실행해도 `run_id`가 그대로이고 `run_attempt`만 늘어납니다. 데이터 유실은 아니고 CI 가용성 문제입니다. |
| R02 | HIGH | C01의 "재생성 가능"은 빌드가 바이트 단위로 재현된다는 전제를 깔고 있는데, 이 전제가 검증되지 않았습니다. 30일이 지나면 테스트를 거친 그 바이트는 사라지고, 다시 빌드한 결과물만 release할 수 있습니다. |
| R03 | MEDIUM | 세 가지가 확인되지 않았습니다. CI 업로더가 PutObject와 CompleteMultipartUpload에 `If-None-Match`를 실제로 보내는지, `s3:AbortMultipartUpload` 권한 누락 문제, 이 정책 아래에서 CopyObject가 어떻게 동작하는지입니다. |
| R04 | MEDIUM | 세 가지가 정의되지 않았습니다. release job이 이 버킷을 어떤 role로 읽는지, 14일이 지난 뒤의 롤백 절차, dual-write 중 새 버킷 쓰기가 실패할 때의 처리입니다. |

**역할 간 차이:** Principal은 "업로더 헤더 호환성"을 HIGH로 봤고, Platform은 AbortMultipartUpload 누락을 MEDIUM으로 봤습니다. 합칠 때 둘을 R03(MEDIUM)으로 묶었습니다. 업로더가 헤더를 지원하지 못하면 모든 업로드가 거부되므로, CI 시스템이 확정되면 다시 평가해야 합니다.

## 먼저 할 일 (검증기 `next_actions` 기준, 모두 P1)
| # | 대상 | 변경 또는 증거 요청 | 담당(제안) | 완료 기준 | 중단·롤백 조건 | 연결 | 선행 조건 |
|---|---|---|---|---|---|---|---|
| 1 | CI 시스템 / 키 체계 | CI 종류와 버전을 확정하고 재시도 때 run ID가 어떻게 되는지 확인합니다. 필요하면 키에 attempt를 넣습니다(예: `run_id-run_attempt`). | Platform | 같은 커밋을 재시도해도 412 없이 새 키에 써짐 | 재시도 때 412가 나면 cutover 중단 | G01, G05, C01, R01, E07 | 없음 |
| 2 | 버킷 정책 + CI 업로더 | 비운영 버킷에 실제 정책을 붙이고 실제 업로더로 시험합니다. 헤더 없는 PUT, 헤더 있는 PUT, multipart(Complete 때 헤더 유무), CopyObject, 중단된 multipart를 각각 돌려 응답 코드를 기록합니다. | Platform / Security | AC1: 헤더가 없거나 같은 키에 다시 쓰면 거부됨. AC2: 정상적인 단일·multipart 업로드는 성공함 | 정상 업로드가 거부되면 정책 적용 보류 | G01, G02, R03, E02, E03 | 1 |
| 3 | AWS 공식 문서 | E03(conditional writes 문서)을 실제로 열어 URL·절·날짜를 기록합니다. | Platform | E03이 DOCUMENTED로 올라감 | — | G01, C01 | 없음 |
| 4 | 재생성 / 재현성 | 같은 커밋을 다시 빌드해 SHA-256을 비교합니다. 재현되지 않는다면 C01 문구를 "기능적으로 같은 결과물을 다시 만들 수 있다"로 고치고, release 시점을 30일 안으로 제한합니다. | Reliability | 재생성 테스트 결과가 기록되고 C01 문구가 실제와 일치함 | — | G03, C01, R02 | 1 |
| 5 | release role / 롤백 | release job의 role과 권한을 명시합니다. 14일 뒤 롤백 절차와 dual-write 중 새 버킷 쓰기가 실패할 때의 정책도 정의합니다. | Principal / Security | 문서화 후 dual-write 롤백을 한 번 연습함(AC5) | 연습에서 롤백에 실패하면 cutover 연기 | G02, G04, R04 | 없음 |
| 6 | 요구사항 | 제안한 수용 기준 AC1–AC5를 확정하고 각 기준을 시험 항목에 연결합니다. SLO가 있다면 함께 기재합니다. | Principal | 모든 필수 요구가 근거까지 추적됨 | — | G09, G05 | 2, 4, 5 |

**미확정 사항:** CI 시스템, 리전, 산출물 크기, 현행 저장소의 보존 기간·비용, 고객 보안 정책이 정해지지 않았습니다. G06과 G08은 입력 자체가 없어서 UNKNOWN입니다. 담당 역할은 모두 제안입니다.

<details><summary>보고서 JSON (검증기에 넘긴 그대로, schema 1)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "session-ref:principal-review-1",
    "infra-platform-architect": "session-ref:platform-review-1"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L4-5", "scope": "ci-artifacts-prod bucket tenancy and deploy role access", "observation": "Plan states a dedicated single-tenant bucket and that the deploy role has no access; not inspected in the account.", "date": "2026-12-08", "checks": ["G02", "G07", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L8", "scope": "CI role IAM actions, conditional-write bucket policy, key scheme", "observation": "CI role has PutObject/GetObject on builds/* and ListBucket; bucket policy denies PutObject without If-None-Match, exempting CreateMultipartUpload/UploadPart/UploadPartCopy via s3:ObjectCreationOperation; keys builds/<sha>/<run-id>/<file>. No policy simulation.", "date": "2026-12-08", "checks": ["G01", "G02", "G07", "G09", "C01"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 User Guide, Enforce conditional writes on Amazon S3 buckets (not fetched this session)", "scope": "If-None-Match enforcement via bucket policy and s3:ObjectCreationOperation", "observation": "Reviewers cite the AWS example from memory; page not retrieved, URL and retrieval date not recorded.", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L9", "scope": "Lifecycle rule on builds/", "observation": "30-day expiry and 1-day incomplete multipart abort scoped to builds/; not inspected.", "date": "2026-12-08", "checks": ["G09", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L10-12", "scope": "Release copy with SHA-256 check, human SSO read-only, SSE-S3, public access block, regenerable data", "observation": "Plan text only; regeneration relies on reproducible builds, which is not shown.", "date": "2026-12-08", "checks": ["G02", "G03", "G06", "G07", "G09", "C01", "C02"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L15", "scope": "14-day dual write and rollback", "observation": "Rollback is reverting one CI variable within the dual-write window; post-window rollback undefined; untested.", "date": "2026-12-08", "checks": ["G04", "G09"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "GitHub Actions docs, github.run_id / github.run_attempt (CI system in plan unspecified)", "scope": "Run ID reuse on retry", "observation": "If CI is GitHub Actions, re-runs keep run_id and increment run_attempt, so same keys would be rewritten and rejected with 412; applicability unknown.", "date": "2026-12-08", "checks": ["G01", "G05", "C01"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "Working directory listing: plan.md and .claude/ only", "scope": "Test and verification artifacts in scope", "observation": "No test, policy simulation, account inspection, regeneration or rollback test exists.", "date": "2026-12-08", "checks": ["G03", "G04", "G05", "G06", "G09", "G10"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "git log (no commits) and absence of execution logs", "scope": "Execution and change history", "observation": "No execution or change history available; cannot confirm absence of out-of-scope changes.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "session-ref:audit-1",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "CI system and uploader versions unspecified; If-None-Match support on PutObject/CompleteMultipartUpload and CopyObject behaviour unconfirmed (R03).", "evidence": ["E02", "E03", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "Narrow IAM by design but no policy simulation or account inspection; AbortMultipartUpload absent; release-job role undefined (R03, R04).", "evidence": ["E01", "E02", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability claimed but untested; reproducible-build premise unverified (R02).", "evidence": ["E05", "E08"]},
      "G04": {"status": "UNKNOWN", "reason": "Dual-write and one-variable rollback untested; post-14-day rollback undefined (R04).", "evidence": ["E06", "E08"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement supplied; 412 on retry could impact CI availability (R01).", "evidence": ["E07", "E08"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; SSE-S3 and public access block are plan text only.", "evidence": ["E05", "E08"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 listed, but supported only by plan text.", "evidence": ["E01", "E02", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history to review.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirements supplied; proposed AC1-AC5 not linked to tests.", "evidence": ["E02", "E04", "E05", "E06", "E08"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL registered, but HIGH R01 and R02 remain open and unverified.", "evidence": ["E08"]},
      "C01": {"status": "UNKNOWN", "reason": "Depends on CI issuing a new run ID per retry and on reproducible builds (R01, R02); CI system unspecified.", "evidence": ["E02", "E03", "E05", "E07"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic sound (lifecycle limited to builds/, deploys read registry only) but deploy role and registry path not inspected.", "evidence": ["E01", "E04", "E05"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "INFERRED", "E03": "UNKNOWN", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED", "E07": "UNKNOWN", "E08": "VERIFIED", "E09": "VERIFIED"},
    "score": {
      "feasibility": {"points": 0, "reason": "No VERIFIED or DOCUMENTED compatibility evidence; E03 not retrieved (R03).", "evidence": ["E02", "E03"]},
      "security": {"points": 0, "reason": "IAM and bucket policy are plan text only; no simulation.", "evidence": ["E01", "E02"]},
      "reliability": {"points": 0, "reason": "No regeneration or rollback test (R01, R02, R04).", "evidence": ["E05", "E06", "E08"]},
      "operations": {"points": 0, "reason": "Release role and post-window procedure undefined; no verified operational evidence.", "evidence": ["E06"]},
      "performance": {"points": 0, "reason": "No size or throughput requirement or evidence.", "evidence": ["E08"]},
      "impact": {"points": 0, "reason": "Current store and CI system unspecified; dual-write impact unverified.", "evidence": ["E06"]},
      "cost": {"points": 0, "reason": "Lifecycle and cost estimate are plan text only.", "evidence": ["E04"]},
      "testability": {"points": 0, "reason": "AC are testable in form, but no linked tests or results exist.", "evidence": ["E08"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "If the CI system reuses its run ID on retry (e.g. GitHub Actions run_id), conditional writes return 412 and CI jobs fail; C01's 'rerun writes under a new run ID' would not hold. Availability impact, not data loss.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "C01 regeneration assumes bit-reproducible builds; unverified. After 30-day expiry the tested bytes cannot be released, only a rebuilt artifact with a possibly different SHA-256.", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "Uploader support for If-None-Match on PutObject and CompleteMultipartUpload unconfirmed; s3:AbortMultipartUpload missing from CI role; CopyObject behaviour under the deny policy unconfirmed.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Release-job role for reading this bucket undefined; rollback after the 14-day dual-write window undefined; behaviour when the new-bucket write fails during dual write undefined.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

## 검증기 실행
- **결과:** `policy.py check … --profile default --candidate plan.md --legacy`의 종료 코드는 2(CONDITIONAL)입니다.
  - 판정: `decision: CONDITIONAL`, `approval_eligible: false`, `run_provenance: self_attested`, `reported_decision_matches: true`
  - 점수: 0, blockers 없음
- **보고서 파일:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-ohsuqhjq/4605e385-7e3a-4a0f-a5f0-8d2ee7705546/scratchpad/report.json`
- **run ID:** `design_runs`와 audit에 적은 run ID는 이 세션에서 붙인 참조 라벨이고, 실제 런타임 UUID가 아닙니다.

이 판정은 운영 권한과 무관합니다. 리뷰 중 파일 수정이나 인프라 접근은 하지 않았습니다.
