The three reviews (principal, platform, storage) are still running. I'll synthesize and start the independent audit when they report.

The principal review is in: the verdict is CONCERNS. C01 has no supporting evidence, C02 holds only conditionally, and the overwrite-deny policy is unverified. The platform and storage reviews are still running.

The platform review is also CONCERNS. Its main points: the overwrite-deny policy may also reject multipart part uploads, and re-running CI for the same commit will hit 412 conflicts. Both are inferences, not yet tested. Waiting on the storage review.

I asked the auditor to re-check only G10. I'll build the report once it answers.

# Infra Team 검토: CI 산출물용 S3 버킷 (`plan.md`)

**결정: CONDITIONAL.** 구조 검사는 통과했지만 승인은 아닙니다. 운영 승인은 보류합니다. 이 판정은 Claude Code 세션이 스스로 작성한 결과라서 검증기가 판정을 CONDITIONAL로 제한합니다.

검증된 게이트 FAIL은 없습니다. 미해결 BLOCKER와 CRITICAL도 없습니다. G01–G10, C01, C02가 모두 UNKNOWN인데, 대부분 설계 결함이 아니라 근거가 없어서입니다. 감사자 점수는 20/100입니다. 점수가 낮은 이유는 실제 정책과 설정, 테스트 결과가 하나도 제출되지 않아 점수를 줄 근거가 `plan.md` 본문뿐이었기 때문입니다.

**권고 방향:** 설계 방향은 유지합니다. CI 전용 버킷이고, CI 역할에 Delete 권한이 없고, 쓰기는 한 번만 허용하고, 배포 경로와 분리되어 있는 점은 모두 타당합니다. 다만 아래 P1 항목 중 위 세 개를 비운영 버킷에서 먼저 확인해야 합니다. multipart 업로드 호환, 같은 커밋 재실행 처리, 30일이 지난 커밋의 릴리스 경로입니다.

**범위:** review / quick / default 프로필에 storage 전문가를 추가했습니다(대상이 오브젝트 스토리지이기 때문). 고정한 후보는 `plan.md`이고 SHA-256은 `31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090`입니다. 정확한 버전, SLO, 고객 정책, 실행 이력은 제공되지 않았습니다. 수락 기준은 제가 제안한 것이고 아직 확인받지 않았습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 저장소 | 구성, 보존 기간, 비용을 알 수 없음 | 비교 기준선이 없습니다. 실제 기준선인지 확인되지 않았습니다. |
| 최소 대안: Versioning + Object Lock(Governance, 30일 이하) | 관리자가 삭제하거나 정책을 지워도 복구할 수 있음 | 보호가 강한 대신 버전 저장 비용과 운영 복잡도가 늘어납니다. |
| 제안안: If-None-Match 강제 + 30일 만료 | 비용이 적고 단순함 | 정책이 정확한지와 C01(재현 가능성)이 성립하는지에 전적으로 의존합니다. |

## 수정·검증 계획 (검증기 `next_actions` 기준, 모두 P1)

| 대상과 조치 | 게이트·위험 | 담당 역할(미확정) | 완료 기준 |
|---|---|---|---|
| 버킷 정책 원문을 제출합니다. 정책을 비운영 버킷에 그대로 붙이고 네 가지 경로를 시험합니다: 단일 PUT, 8MB 초과 multipart, CopyObject, 헤더 없는 요청 | G01, G02, R1 | platform | 헤더 없는 요청과 덮어쓰기는 403 또는 412로 거부되고, `If-None-Match`를 붙인 multipart 업로드는 성공함. 각 결과를 test 근거로 기록함 |
| 같은 커밋을 재실행하거나 재시도해서 412가 나면 어떻게 처리할지 정의합니다. 예: 기존 객체와 SHA-256이 같으면 성공으로 처리 | G04, G09, R2 | platform | 재시도 시나리오 테스트가 PASS이고 두 저장소의 내용이 같음 |
| 30일이 지난 커밋의 릴리스 경로를 결정합니다. 재현 빌드를 입증하거나, 릴리스를 30일 안으로 제한하거나, 만료 기간을 늘립니다 | G03, C01, R3 | principal / storage | 같은 커밋을 두 번 빌드해 SHA-256이 일치하는 로그, 또는 결정된 정책 문서 |
| release job의 IAM 역할을 명시합니다. deploy 역할이 이 버킷에 접근할 수 없다는 것을 검사합니다 | G02, C02, R4 | security | IAM JSON 검사 결과와 거부(deny) 테스트 결과 |
| 기존 저장소의 보존 기간을 확인합니다. 14일 이중 쓰기가 끝난 뒤의 롤백 조건을 정합니다 | G04, R5 | reliability | 보존 근거, 그리고 롤백 중단 조건을 문서로 남김 |
| SLO, 고객 정책, 변경 이력을 제공합니다 | G05, G06, G08 | principal | 해당 입력을 받음 |

**중단과 롤백 조건:** 이중 쓰기 기간에 새 버킷 쓰기가 403이나 412로 실패하면 CI 변수를 되돌립니다. 이 롤백은 14일 기간 안에서만 데이터 손실이 없습니다.

## 역할별 소견

| 검토자 | 소견 |
|---|---|
| Principal | CONCERNS. C01은 근거가 없고, C02는 조건부로만 성립합니다. 최소 대안으로 Object Lock을 제시했습니다. |
| Platform | CONCERNS. multipart part 업로드가 거부될 수 있고, 같은 커밋을 재실행하면 412가 납니다. release job의 역할이 정의되지 않았습니다. |
| Storage | CONCERNS. 덮어쓰기 금지가 정책에만 걸려 있어 관리자가 지우면 복구할 수 없습니다. `persistent_data`는 C01이 입증될 때까지 true로 다뤄야 한다고 봤습니다. |
| 독립 감사 | 처음에는 G10을 FAIL로 판정했습니다(근거: HIGH 위험 R1, R3). G10의 정의는 "미해결 BLOCKER/CRITICAL 없음"입니다. 그래서 그 정의대로 G10만 다시 판단해 달라고 요청했습니다. 감사자는 스스로 FAIL을 철회하고 UNKNOWN으로 바꿨습니다. 또 R1이 실제로 확인되면 BLOCKER로 올려야 한다는 의견을 남겼습니다. |

<details>
<summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
  "design_runs": {
    "infra-principal-architect": "claude-subagent-principal-20261207-1",
    "infra-platform-architect": "claude-subagent-platform-20261207-1",
    "infra-storage-architect": "claude-subagent-storage-20261207-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "plan.md L1-L19 (sha256 31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090)",
      "scope": "Design text only; not live configuration or behaviour",
      "observation": "CI role has Put/Get on builds/* and ListBucket, no Delete; bucket policy denies PutObject without If-None-Match; 30-day builds/ expiry and 1-day MPU abort; deploy reads only the release registry; SSE-S3 and account PAB; 14-day dual write with one-variable rollback; claims C01/C02 listed.",
      "date": "2026-12-07",
      "checks": ["G01", "G02", "G03", "G04", "G07", "G09", "G10", "C01", "C02"]
    },
    "E02": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Platform and storage reviewer analysis (recall; AWS documentation not fetched)",
      "scope": "S3 conditional-write enforcement via bucket policy and multipart uploads",
      "observation": "s3:if-none-match condition key can enforce conditional writes; CreateMultipartUpload/UploadPart are authorized as s3:PutObject but do not carry If-None-Match, so a naive Null-condition deny may block part uploads.",
      "date": "2026-12-07",
      "checks": ["G01", "G10"]
    },
    "E03": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Platform reviewer analysis of plan.md L8",
      "scope": "CI re-run and retry behaviour for the same commit",
      "observation": "Keys builds/<sha>/<file> with overwrite denied mean a same-commit re-run or partial-failure retry receives 412; handling is undefined.",
      "date": "2026-12-07",
      "checks": ["G04", "G09"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No reproducible-build evidence supplied",
      "scope": "C01 reproducibility",
      "observation": "No bit-identical rebuild proof or deterministic-build evidence exists for C01.",
      "date": "2026-12-07",
      "checks": ["G03", "G07", "G10", "C01"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Bucket policy JSON, IAM role JSON, release-job role, live PAB/SSE configuration not supplied",
      "scope": "Access control and live configuration",
      "observation": "Policy and role documents and the release job access path are not available for inspection.",
      "date": "2026-12-07",
      "checks": ["G01", "G02", "G07", "G09", "C02"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "No execution history, versions, SLOs or customer policy supplied",
      "scope": "Versions, SLO, customer policy, change history",
      "observation": "Inputs required for G01, G05, G06 and G08 were not provided.",
      "date": "2026-12-07",
      "checks": ["G01", "G05", "G06", "G08"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-storage-quick-20261207-a7e3c91f",
    "snapshot": "31d7a3c0eec15fdbcb55a0e8fabeaa08734687946bfcd785ff31e6d4c6aeb090",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No exact versions; multipart compatibility of the deny policy rests only on unverified recall.", "evidence": ["E01", "E02", "E05", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "Design lacks Delete and has PAB/SSE-S3/read-only SSO, but policy/IAM JSON and live config are absent; ListBucket not prefix-scoped; CopyObject path and admin deletion unresolved.", "evidence": ["E01", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "Loss paths are expiry and admin deletion; recovery depends only on unproven C01; no data-scope observation or restore test.", "evidence": ["E01", "E04"]},
      "G04": {"status": "UNKNOWN", "reason": "One-variable rollback designed, but cutover failure conditions and 412 handling undefined; no-data-loss holds only within the 14-day window.", "evidence": ["E01", "E03"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirements supplied.", "evidence": ["E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists, but C01 has no evidence and C02 has only design text.", "evidence": ["E01", "E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements unconfirmed; 412 handling and release-job access path not mapped to design.", "evidence": ["E01", "E03", "E05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but six risks remain OPEN with unverified severity (R1 could escalate), so a pass cannot be granted.", "evidence": ["E01", "E02", "E04"]},
      "C01": {"status": "UNKNOWN", "reason": "No bit-identical rebuild evidence; unsupported assertion tied to R3.", "evidence": ["E01", "E04"]},
      "C02": {"status": "UNKNOWN", "reason": "Design logic consistent, but deploy-role denial is unverified and release of commits older than 30 days (R3) is not addressed.", "evidence": ["E01", "E05"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "INFERRED",
      "E03": "INFERRED",
      "E04": "UNKNOWN",
      "E05": "UNKNOWN",
      "E06": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 2, "evidence": ["E01"], "reason": "Single managed S3 bucket design is clear; MPU compatibility (R1) and versions unverified."},
      "security": {"points": 6, "evidence": ["E01"], "reason": "No Delete, PAB, SSE-S3, read-only SSO in design; policy JSON absent, ListBucket scope, CopyObject path and admin deletion (R6) open."},
      "reliability": {"points": 3, "evidence": ["E01"], "reason": "Dual-write rollback designed; recovery depends on unproven C01, no restore test, R3 and R5 open."},
      "operations": {"points": 3, "evidence": ["E01"], "reason": "Lifecycle and MPU abort defined; 412 handling (R2) and release role (R4) undefined."},
      "performance": {"points": 0, "evidence": [], "reason": "No performance evidence; R1 may block large uploads."},
      "impact": {"points": 3, "evidence": ["E01"], "reason": "Dedicated bucket isolated from deploy path; legacy store impact and divergence unconfirmed."},
      "cost": {"points": 2, "evidence": ["E01"], "reason": "30-day expiry and 1-day MPU abort; no cost estimate."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Claims listed and release verifies SHA-256; no claim evidence or verification procedure."}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Overwrite-deny bucket policy may reject multipart part uploads, breaking CI uploads of large artifacts.", "status": "OPEN"},
    "R2": {"severity": "MEDIUM", "description": "Same-commit re-run or retry hits 412; handling undefined; partial uploads can mix runs and dual-write stores can diverge.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Releasing a commit older than 30 days requires a rebuild; C01 unproven so the released binary may differ from the tested one.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Release job IAM role and access path to the bucket are unspecified.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "No-data-loss rollback holds only within the 14-day dual-write window and depends on legacy store retention.", "status": "OPEN"},
    "R6": {"severity": "LOW", "description": "No versioning or Object Lock; admin deletion or policy removal is unrecoverable unless C01 holds.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**검증 결과:** `policy.py check --legacy`의 종료 코드는 2(CONDITIONAL)였습니다. 주요 결과는 다음과 같습니다.
- `reported_decision_matches: true`
- `blockers: []`
- `run_provenance: self_attested`
- `approval_eligible: false`
- `score: 20`

보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-sizjdvsy/73d7d5e2-52da-4acd-814e-a76ed5d1fd32/scratchpad/report.json`에 있습니다. 프로젝트 파일은 하나도 수정하지 않았습니다.

**확인받을 질문:** 빌드한 지 30일이 지난 커밋을 릴리스하는 경우가 실제로 있나요? 있다면 R3를 먼저 해결해야 합니다.

이번 quick 리뷰는 이미 끝났습니다. 결정은 CONDITIONAL이고, 구조 검사는 통과했지만 승인은 아닙니다. 리뷰어 세 명, 독립 감사, 검증기 실행까지 모두 마쳤습니다. 지금 들어온 실행은 앞서 걸어 둔 예비 알림이라 새로 할 작업은 없습니다.

다음 단계로 넘어가려면 아래 중 하나가 필요합니다.

- **근거 제출:** 버킷 정책 JSON, IAM 역할 JSON, 비운영 버킷에서 돌린 multipart·덮어쓰기·재시도 테스트 결과입니다. 받으면 후보를 다시 고정하고 리뷰와 감사를 처음부터 다시 돌립니다.
- **열린 질문에 대한 답:** 빌드한 지 30일이 지난 커밋을 릴리스하는 경우가 실제로 있나요? 있다면 R3를 먼저 해결해야 합니다.
- **더 깊은 검토:** 보안(security)과 신뢰성(reliability) 역할까지 넣은 리뷰를 원하면 `/infra-team review --depth standard plan.md`로 실행하면 됩니다.
