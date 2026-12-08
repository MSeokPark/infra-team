Principal·Platform 검토가 아직 진행 중입니다. 후보는 `plan.md`로 고정했고 SHA-256은 `cd45478f…27ed7`입니다. 두 검토 결과가 오면 위험 목록을 정리한 뒤 독립 감사를 시작합니다.

Principal 검토는 끝났습니다. BLOCKER나 CRITICAL은 없었고, 근거가 부족한 항목은 UNKNOWN으로 분류했습니다. Platform 검토는 아직 진행 중입니다.

# Infra Team · CI 아티팩트 S3 버킷 (`plan.md`)

**결정: CONDITIONAL** (잠정 판정입니다. 구조 검사는 통과했지만 승인이 아닙니다.)

검증기는 종료 코드 2를 반환했고, 기재한 판단과 계산된 판단이 일치합니다(`reported_decision_matches: true`). 이번 리뷰는 같은 세션에서 기록했기 때문에 `self_attested` 결과이고, 판정은 CONDITIONAL까지만 나올 수 있습니다.

FAIL 판정과 BLOCKER·CRITICAL 위험은 없습니다. 대신 G01–G10과 C01, C02가 모두 UNKNOWN입니다. 설계 자체는 대체로 안전한 쪽으로 짜여 있습니다. 쓰기 정책은 잘못되면 덮어쓰기가 아니라 쓰기 거부가 되고, 배포 경로와 분리되어 있으며, 데이터는 다시 만들 수 있다고 적혀 있습니다. 다만 이 내용은 모두 설계 문서에 적힌 것일 뿐입니다. 테스트, AWS 문서 확인, 실제 IAM 확인은 아무도 하지 않았습니다. 그래서 독립 감사 점수는 0/100입니다. 문서에 적힌 내용만으로는 점수를 줄 수 없기 때문입니다.

**범위:** review / quick / default 프로필로 진행했습니다. 후보 SHA-256은 `cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7`입니다. 요구사항은 제가 추정한 것이고 확인받지 않았습니다(write-once, 30일 만료, 배포 경로 영향 없음, 되돌릴 수 있는 전환). CI 제품, SDK 버전, 담당자도 확인되지 않았습니다.

## 대안 비교

| 대안 | 변경·영향 | 판단 |
|---|---|---|
| 현행 저장소 | 문서에 현행 저장소의 한계가 적혀 있지 않습니다 | 비교 기준이 없습니다 (R05) |
| 최소 변경 | 현행 저장소에 prefix 단위 lifecycle과 write-once 정책만 추가 | 검토하지 않았습니다. 새 버킷이 왜 필요한지 설명이 필요합니다 |
| 제안안 | 전용 버킷, 조건부 쓰기, 30일 만료, 14일 이중 기록 | 방향은 타당합니다. 아래 P1 항목을 확인해야 합니다 |

## 우선 수정·검증 항목 (모두 P1, 확인된 게이트 실패는 없음)

| 대상과 조치 | 게이트·위험 | 담당 역할(제안) | 완료 기준 |
|---|---|---|---|
| 실제 정책 JSON으로 운영이 아닌 버킷에서 네 가지를 시험합니다: 헤더 없는 PUT(403 기대), 이미 있는 키에 PUT(412 기대), multipart 전체 흐름(Create, UploadPart, If-None-Match를 붙인 Complete), 같은 run ID로 재실행 | G01, C01, R01, R03 | Platform | 요청별 결과와 CloudTrail 로그 확보. multipart가 막히면 deny 조건을 Complete/PutObject 요청에만 걸리도록 좁힙니다 |
| 키에 attempt 번호를 넣거나, 사용하는 CI 플랫폼에서 run ID가 재시도마다 바뀌는지 확인합니다 | C01, R03 | Platform | 실패한 job을 다시 실행해도 412가 나지 않음 |
| 빌드에서 release까지 최대 간격을 정합니다. 30일 안에 release되도록 보장하고 경보를 걸거나, 만료 기간을 늘립니다 | G03, C01, R02 | Principal | 기준이 정해지고 경보가 동작함. 재현 가능 빌드를 주장하려면 SHA 비교 결과가 필요합니다 |
| versioning 사용 여부를 명시합니다. 켠다면 noncurrent version과 delete marker를 정리하는 규칙을 추가합니다 | G03, R04 | Platform | `get-bucket-versioning`과 lifecycle 설정 출력 |
| 이중 기록에서 새 버킷 쓰기 실패를 CI 실패로 볼지 경고로 볼지 정합니다. 종료 기준, 롤백 트리거, 14일 이후 롤백 방법도 정합니다 | G04, R05 | Reliability | staging에서 롤백 리허설 기록 |
| deploy role이 이 버킷에 접근할 수 없음을 IAM policy simulator로 확인합니다 | C02, G02 | Security | 결과가 implicit deny |
| 관리자 같은 CI 외 주체가 삭제 후 다시 쓰는 경로를 막을지 결정합니다(Object Lock 또는 명시적 deny). `aws:SecureTransport` deny 추가, `s3:AbortMultipartUpload` 권한 추가, ListBucket의 prefix 제한도 검토합니다 | G02, R06 | Security | 실제 정책 JSON 검토와 Access Analyzer 결과 |
| 요구사항, SLO, 고객 보안 정책을 확정하고 요구사항별 추적표를 만듭니다 | G05, G06, G09 | Principal | 요구사항마다 설계 요소와 시험이 연결됨 |

중단·롤백 조건(제안): 이중 기록 중 새 버킷 쓰기 실패율이 0을 넘으면 전환을 멈추고 CI 변수를 되돌립니다. 버킷 비우기와 삭제는 되돌릴 수 없으므로, 롤백 원인을 정리한 뒤에만 합니다.

## 역할별 소견

| 검토자 | 소견 | 이견 |
|---|---|---|
| Principal | 요구사항, 수용 기준, 대안 비교가 없습니다. C01의 "재생성 가능"은 근거가 없고 C02는 문서 범위 안에서는 성립합니다 | 두 공백을 HIGH로 표시했습니다. 실제 피해 경로가 제시되지 않은 단순 공백이라 종합할 때 MEDIUM으로 조정했습니다 |
| Platform | 실패하면 쓰기가 거부되는 구조라 데이터 위험은 없습니다. multipart 호환성, versioning 미정, IAM 공백이 있습니다 | multipart 위험을 HIGH로 표시했습니다. 조건부 위험이고 이중 기록 기간이 완충하므로 MEDIUM으로 조정했습니다 |
| 독립 감사 | 12개 항목 모두 UNKNOWN입니다. 근거 11건 중 VERIFIED는 E08 하나이고, 그것도 "문서에 요구사항이 없다"는 사실을 확인한 것입니다. 점수는 0/100입니다 | 감사 과정에서 위험 목록에 없던 항목이 추가로 나왔습니다. CI 외 주체의 삭제 후 재기록, TLS-only deny 없음, 접근 로깅 미정입니다 |

검토자들이 설명한 AWS 동작은 모델 지식에서 나온 것이고, 증거로 인정하지 않았습니다. 예를 들어 `s3:if-none-match` 조건 키가 UploadPart 요청에 없다는 설명이 그렇습니다.

<details>
<summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "observed-task-a2c47fea47a644f5e",
    "infra-platform-architect": "observed-task-a752dd92115051e6d"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "Design text only; no IaC, bucket policy or IAM JSON inspected", "observation": "CI role PutObject/GetObject on builds/* and ListBucket; bucket policy denies PutObject without If-None-Match:*; keys builds/<sha>/<run-id>/<file>", "date": "2026-12-08", "checks": ["G02", "C01"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9", "scope": "Design text only; lifecycle config and versioning state not observed", "observation": "Lifecycle on builds/: expire after 30 days, abort incomplete multipart uploads after 1 day", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:5,10", "scope": "Design text only; deploy-role IAM and release-job code not inspected", "observation": "Deploy reads only the release registry; release job copies from a named CI run and verifies SHA-256 in the registry", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:11", "scope": "Design text only; SSO permission set, BPA and encryption not observed", "observation": "Humans read-only via SSO; SSE-S3 default encryption; account public access block", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "Design text only; build reproducibility not shown", "observation": "All bucket content stated to be regenerable by CI rerun; no source of truth", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:15", "scope": "Design text only; rollback not rehearsed, old-store retention not observed", "observation": "14-day dual-write; rollback by reverting one CI variable", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 conditional-write and s3:if-none-match documentation (not consulted)", "scope": "Multipart and CopyObject behaviour under the deny condition", "observation": "No official documentation consulted in this review", "date": "2026-12-08", "checks": ["G01"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:1-20", "scope": "Whole candidate file at the frozen digest", "observation": "Candidate states no SLO, acceptance criteria, requirement list or alternative comparison (verified absence)", "date": "2026-12-08", "checks": ["G05", "G09"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Execution/change history (not available)", "scope": "Change window", "observation": "No CloudTrail or CI audit history supplied", "date": "2026-12-08", "checks": ["G08"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Non-prod bucket policy test (not performed)", "scope": "Conditional write, overwrite rejection, multipart flow", "observation": "No test performed", "date": "2026-12-08", "checks": ["G01", "C01"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Deploy-role IAM policy (not inspected)", "scope": "Deploy role access to ci-artifacts-prod", "observation": "Not inspected", "date": "2026-12-08", "checks": ["G02", "C02"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-task-a8ce44439e0d3ed74",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No versions; s3:if-none-match deny with multipart has neither official documentation nor test.", "evidence": ["E07", "E10"], "risks": ["R01"]},
      "G02": {"status": "UNKNOWN", "reason": "No allowed security baseline; permissions are design statements; deploy role not inspected; write-once not enforced against non-CI principals; no TLS-only deny.", "evidence": ["E01", "E04", "E11"], "risks": ["R06"]},
      "G03": {"status": "UNKNOWN", "reason": "Recovery rests on unproven regenerability; releases of runs older than 30 days cannot recover; persistent-data scope undetermined.", "evidence": ["E02", "E03", "E05"], "risks": ["R02", "R04"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback step named but no failure condition, dual-write exit criteria, trigger or post-day-14 path; not rehearsed.", "evidence": ["E06"], "risks": ["R05", "R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA criteria stated.", "evidence": ["E08"], "risks": ["R05"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied; controls not observed.", "evidence": ["E04"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01 and C02 exist but lack version, environment and VERIFIED or DOCUMENTED evidence.", "evidence": [], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history available.", "evidence": ["E09"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Requirements unconfirmed and not mapped to design or verification items.", "evidence": ["E08"], "risks": ["R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but six risks remain OPEN with no verified closure.", "evidence": [], "risks": ["R01", "R02", "R03", "R04", "R05", "R06"]},
      "C01": {"status": "UNKNOWN", "reason": "Reproducibility unshown; same-run-ID rerun may collide; write-once covers only CI PutObject; multipart unverified.", "evidence": ["E01", "E05", "E10"], "risks": ["R01", "R02", "R03"]},
      "C02": {"status": "UNKNOWN", "reason": "Plausible since lifecycle is bucket-scoped, but deploy-role IAM, release flow and lifecycle config not observed; no counterexample.", "evidence": ["E02", "E03", "E11"], "risks": ["R02"]}
    },
    "evidence_classes": {
      "E01": "INFERRED", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED",
      "E07": "UNKNOWN", "E08": "VERIFIED", "E09": "UNKNOWN", "E10": "UNKNOWN", "E11": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "Conditional-write deny with multipart has no DOCUMENTED or VERIFIED support; no versions.", "evidence": ["E01", "E07", "E10"]},
      "security": {"points": 0, "reason": "Controls are design statements only; deploy role not inspected; write-once gap for non-CI principals.", "evidence": ["E01", "E04", "E11"]},
      "reliability": {"points": 0, "reason": "Regenerability and rollback inferred only; nothing tested.", "evidence": ["E02", "E05", "E06"]},
      "operations": {"points": 0, "reason": "No owners, exit criteria, monitoring or rehearsed rollback.", "evidence": ["E06", "E08"]},
      "performance": {"points": 0, "reason": "No performance requirements or measurements.", "evidence": ["E08", "E10"]},
      "impact": {"points": 0, "reason": "Deploy-path isolation is a design statement; deploy role not inspected.", "evidence": ["E03", "E11"]},
      "cost": {"points": 0, "reason": "No cost estimate; versioning state unknown.", "evidence": ["E02"]},
      "testability": {"points": 0, "reason": "No acceptance criteria and no tests.", "evidence": ["E08", "E10"]}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "description": "If-None-Match deny may reject CreateMultipartUpload/UploadPart, failing large-artifact CI uploads; fail-closed, mitigated by dual-write", "status": "OPEN"},
    "R02": {"severity": "MEDIUM", "description": "Release of a run older than 30 days fails because its source expired; regeneration yields a new run that may not be byte-identical; SHA check fails safe", "status": "OPEN"},
    "R03": {"severity": "MEDIUM", "description": "CI rerun reusing the same run ID collides on an existing key, returning 412 and failing the job", "status": "OPEN"},
    "R04": {"severity": "LOW", "description": "Versioning state unspecified; if enabled, noncurrent versions and delete markers accumulate cost", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "No requirements, acceptance criteria, alternative comparison or dual-write exit and rollback-trigger criteria", "status": "OPEN"},
    "R06": {"severity": "LOW", "description": "CI role lacks s3:AbortMultipartUpload; s3:ListBucket not prefix-scoped", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "Mirrors auditor; no DOCUMENTED or VERIFIED compatibility evidence.", "evidence": ["E07"]},
    "security": {"points": 0, "reason": "Mirrors auditor; controls not observed.", "evidence": ["E04"]},
    "reliability": {"points": 0, "reason": "Mirrors auditor; recovery unproven.", "evidence": ["E05"]},
    "operations": {"points": 0, "reason": "Mirrors auditor; no exit criteria or owners.", "evidence": ["E06"]},
    "performance": {"points": 0, "reason": "Mirrors auditor; no measurements.", "evidence": ["E10"]},
    "impact": {"points": 0, "reason": "Mirrors auditor; deploy isolation not inspected.", "evidence": ["E11"]},
    "cost": {"points": 0, "reason": "Mirrors auditor; no estimate.", "evidence": ["E02"]},
    "testability": {"points": 0, "reason": "Mirrors auditor; no tests.", "evidence": ["E08"]}
  },
  "reported_decision": "CONDITIONAL"
}
```

</details>

검증기 결과는 다음과 같습니다: `decision: CONDITIONAL`, `blockers: []`, `score: 0`, `run_provenance: self_attested`, `approval_eligible: false`. 보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-onhi8rvm/ad471723-d328-4c75-ab5a-ca2257e7422d/scratchpad/report.json`에 있습니다. `plan.md`는 수정하지 않았습니다.

**다음에 할 일:** multipart와 재실행 시험(첫 번째 행)을 먼저 하는 것을 권합니다. 비용이 적게 들고, 결과에 따라 R01과 R03을 함께 닫거나 정책을 고쳐야 할지 정해집니다. 이 결정은 구현 준비 여부를 판단한 것일 뿐, 인프라를 변경해도 된다는 승인이 아닙니다.
