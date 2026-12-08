Principal, platform, storage 리뷰가 지금 동시에 진행 중입니다. 결과가 들어오면 종합하고 독립 감사를 진행하겠습니다.

Principal 리뷰가 끝났습니다. Platform과 storage 리뷰는 아직 진행 중이라, 둘 다 끝나면 합쳐서 정리하겠습니다.

Platform 리뷰도 끝났고, 이제 storage 리뷰만 기다리고 있습니다.

감사자가 G10을 다시 보고 있습니다. 답이 오면 보고서 JSON을 만들고 검증기를 돌리겠습니다.

# `plan.md` 리뷰 결과: CI 아티팩트 전용 S3 버킷 (review · quick · default)

## 판정: **CONDITIONAL**

검증기에서 구조 검사는 통과했지만, 승인은 아닙니다. 검증기는 종료 코드 2(CONDITIONAL)를 반환했고 `self_attested`로 표시했습니다. 승인 대상도 아닙니다(`approval_eligible: false`).

- **확인된 실패 없음.** 이 설계 그대로 진행해도 데이터 손실, 침해, 장애로 이어지는 경로는 나오지 않았습니다. BLOCKER나 CRITICAL도 없습니다.
- **12개 항목 모두 미확정(UNKNOWN).** 게이트 G01–G10과 핵심 주장 C01·C02 전부입니다. 실행된 테스트가 없고, CI 버전·정책 JSON·현재 저장소 정보가 없기 때문입니다.
- **감사자 점수 0/100.** VERIFIED나 DOCUMENTED 근거가 하나도 없어서 규칙상 모든 항목이 0점입니다. 설계가 나쁘다는 뜻은 아닙니다. 다만 Codex 방식(schema 2) 기준이었다면 75점 미만이라 REJECT 구간이었을 것입니다.
- **판정이 한 번 바뀌었습니다.** 감사자는 처음에 G10을 FAIL로 봤습니다. G10 조문("미해결 BLOCKER/CRITICAL 없음")을 다시 제시하자, 감사자가 스스로 UNKNOWN으로 바꿨습니다. R1과 R2는 HIGH이고 근거가 추론(INFERRED)이어서 실패의 반례가 될 수 없다는 이유입니다.

## 설계의 좋은 점
- 버킷에 원본 데이터가 없고, 배포 시스템은 이 버킷과 분리되어 있습니다.
- CI와 사람 모두 삭제 권한이 없습니다.
- 롤백 기간 동안 기존 저장소에 계속 씁니다.

**대안 비교:** 가장 단순한 대안은 현재 저장소에 수명 주기(lifecycle) 규칙과 덮어쓰기 금지만 추가하는 것입니다. 계획서에는 이 대안과의 비교가 없어서, 지금으로서는 새 버킷이 더 낫다고 판단할 근거가 없습니다(R5).

## 먼저 해결할 것

| 항목 | 내용 | 할 일 | 담당(제안) | 완료 기준 | 중단 조건 |
|---|---|---|---|---|---|
| **R1** HIGH · G01 | 덮어쓰기를 막는 deny 정책이 `CreateMultipartUpload`와 `UploadPart`도 막을 수 있습니다. 이 두 요청에는 헤더가 없어서, 큰 아티팩트 업로드가 403으로 실패할 수 있습니다. 세 리뷰어 모두 이 점을 지적했습니다. 근거는 AWS 문서를 기억한 것이고, 이번에 문서를 직접 확인하지는 않았습니다. | 정책 JSON을 작성하고, deny 범위를 `s3:ObjectCreationOperation`으로 좁힙니다. 그다음 비프로덕션 버킷에서 시험합니다. | Platform / Storage | 단일 PUT 성공, multipart 업로드(8 MB 초과) 성공, 기존 key에 다시 PUT하면 412, 헤더 없는 PUT은 403. 실행 로그를 남깁니다. | 이중 쓰기 중에 새 버킷 쓰기가 실패하면 CI 변수를 되돌립니다. |
| **R2** HIGH · C01 | C01은 "다시 실행하면 새 run ID로 쓴다"는 전제에 기대고 있습니다. GitHub Actions처럼 re-run 때 `run_id`를 그대로 쓰는 CI라면, 재실행과 업로드 재시도가 412로 실패합니다. | 사용하는 CI 시스템과 버전을 특정합니다. 필요하면 key에 attempt 번호를 넣습니다. | Platform | 같은 run을 다시 실행하고 업로드를 재시도해도 성공하는 로그 | — |
| R3 MEDIUM · G03 | 다시 빌드해도 바이트가 같다는 보장이 없습니다. 30일이 지난 run은 릴리스할 수 없고, 테스트를 통과한 그 아티팩트는 사라집니다. | 빌드부터 릴리스까지 최대 기간을 30일 미만으로 명시합니다. 또는 "다시 빌드하고 다시 검증하는" 절차를 문서화합니다. | Principal | 계획서에 반영 | — |
| R4 MEDIUM · G04 | 롤백은 14일 안에서만 보장됩니다. 현재 저장소의 보존 기간이 확인되지 않았습니다. 이중 쓰기 중 새 버킷 쓰기가 실패할 때 job을 실패시킬지 경고만 할지도 정해지지 않았습니다. | 세 가지를 정의합니다. | Reliability | 계획서에 반영 | — |
| R5 MEDIUM · G05/G06/G09 | 왜 바꾸는지, 단순 대안과의 비교, SLO, 고객 정책(리전, 암호화)이 없습니다. | 결정 기록(ADR)을 추가합니다. | Principal | AC1, AC5 충족 | — |

감사자가 따로 지적한 점(G02): `aws:SecureTransport` 강제가 없습니다. `s3:ListBucket`이 prefix로 제한되어 있지 않습니다. 릴리스 job이 어떤 role로 읽는지도 정해져 있지 않습니다.

**제안 수용 기준 (확인 필요):** 리뷰어들이 만든 것이고 사용자가 확정하지 않았습니다.
- AC1: 현재 저장소와 단순 대안을 비교한 결정 기록
- AC2: 단일 PUT과 multipart 업로드는 성공하고 덮어쓰기는 거부됨을 보여주는 시험 로그
- AC3: 빌드부터 릴리스까지 30일 미만, 또는 재빌드·재검증 절차
- AC4: 현재 저장소 보존 기간 14일 이상, 이중 쓰기가 끝난 뒤의 롤백 경로
- AC5: CI 가용성 목표와 고객 정책 기록
- AC6: 범위 밖 변경 없음

## 확인이 필요한 질문
1. 현재 저장소는 무엇이고, 무엇이 문제입니까? 단순 대안은 왜 기각했습니까?
2. CI 시스템과 업로드 클라이언트는 무엇이고 버전은 몇입니까? re-run을 하면 run ID가 새로 나옵니까?
3. 30일보다 오래된 run을 릴리스하거나 롤백하는 절차가 있습니까?

## 리뷰 진행 기록
- 역할: principal, platform, storage(S3 객체 저장소라 추가)가 독립적으로 병렬 리뷰했고, 이어서 독립 감사자가 감사했습니다.
- 근거: AWS 동작에 관한 근거는 모두 리뷰어의 기억입니다. 이번에 공식 문서를 가져오지는 않았습니다.
- 감사 대상 파일 해시: 감사자 쪽에서는 계산하지 못했습니다. 대신 검증기가 `--candidate`로 `plan.md`의 바이트를 직접 대조했습니다.
- 기존 파일은 수정하지 않았습니다. 보고서 JSON은 세션 임시 폴더에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-5b0hrdm2/698429d0-8f42-433d-ae61-4dc7080e53d0/scratchpad/report.json`

<details>
<summary>보고서 JSON (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
  "design_runs": {
    "infra-principal-architect": "claude-task:principal-review-1",
    "infra-platform-architect": "claude-task:platform-review-1",
    "infra-storage-architect": "claude-task:storage-review-1"
  },
  "persistent_data": false,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:4-5", "scope": "ci-artifacts-prod bucket, deploy role", "observation": "Dedicated single-tenant bucket; deploy role stated to have no access. IAM not inspected.", "date": "2026-12-08", "checks": ["G02", "C02"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "CI role IAM and bucket policy", "observation": "CI role PutObject/GetObject on builds/*, ListBucket; deny PutObject without If-None-Match:*; key builds/<sha>/<run-id>/<file>. No policy JSON supplied.", "date": "2026-12-08", "checks": ["G01", "G02", "G10", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:9", "scope": "lifecycle rule on builds/", "observation": "Expire after 30 days; abort incomplete multipart uploads after 1 day.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:10", "scope": "release job", "observation": "Release copies from a named CI run and verifies SHA-256 in registry before completion.", "date": "2026-12-08", "checks": ["G03", "C02"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:11", "scope": "human access and encryption", "observation": "Humans read-only via SSO; SSE-S3 default encryption; account public access block.", "date": "2026-12-08", "checks": ["G02"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:12", "scope": "bucket data", "observation": "All content stated regenerable by CI rerun; no source of truth. Byte-identical rebuild not shown.", "date": "2026-12-08", "checks": ["G03", "C01"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:15", "scope": "cutover and rollback", "observation": "14-day dual write; rollback by reverting one CI variable; post-window rollback undefined.", "date": "2026-12-08", "checks": ["G04", "G10"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "Reviewer recollection of AWS S3 User Guide, 'Enforce conditional writes on Amazon S3 buckets' (not fetched this session)", "scope": "S3 conditional-write bucket policy and multipart upload", "observation": "CreateMultipartUpload/UploadPart are authorized as s3:PutObject without the header; AWS example scopes the deny with s3:ObjectCreationOperation.", "date": "2026-12-08", "checks": ["G01", "G07", "G10"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "Platform reviewer analysis (CI system unspecified)", "scope": "CI rerun semantics", "observation": "Some CI systems keep run_id on rerun (e.g. GitHub Actions run_attempt), so rerun or retry would hit an existing key and get 412.", "date": "2026-12-08", "checks": ["G07", "G10", "C01"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "CI system/SDK versions, policy JSON, test results", "observation": "No versions, no policy JSON, no executed tests.", "date": "2026-12-08", "checks": ["G01", "G02", "G07", "G10", "C01"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "current store, retention, SLO, customer policy, requirements", "observation": "No current-store description, retention, SLO, customer policy or motivation recorded.", "date": "2026-12-08", "checks": ["G04", "G05", "G06", "G09", "G10"]},
    "E12": {"class": "INFERRED", "source_type": "analysis", "locator": "this review session", "scope": "review activity", "observation": "Only file reads, local hashing and route commands; no infrastructure or repository changes. No log location.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-task:design-audit-1",
    "snapshot": "cd45478ff6c5f8e1f2ca62a1ff92a70e6a9cc856047fdec3615beb0835927ed7",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No CI/SDK versions or policy JSON; R1 open but rests on INFERRED E08, not CONTRADICTED.", "evidence": ["E02", "E08", "E10"]},
      "G02": {"status": "UNKNOWN", "reason": "Least-privilege intent, but no policy JSON or IAM inspection; SecureTransport, ListBucket prefix and release role undefined.", "evidence": ["E01", "E02", "E05", "E10"]},
      "G03": {"status": "UNKNOWN", "reason": "Regenerability is an author claim; rebuild not byte-identical (R3); no data-scope inspection.", "evidence": ["E03", "E04", "E06"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback described only within 14 days; current store retention, post-window rollback and dual-write failure handling undefined (R4).", "evidence": ["E07", "E11"]},
      "G05": {"status": "UNKNOWN", "reason": "No CI availability target or SLO.", "evidence": ["E11"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer region or encryption policy.", "evidence": ["E11"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01/C02 listed but no verifiable test or official evidence.", "evidence": ["E08", "E09", "E10"]},
      "G08": {"status": "UNKNOWN", "reason": "Session self-report without log location; infrastructure change history not inspected.", "evidence": ["E12"]},
      "G09": {"status": "UNKNOWN", "reason": "AC1-AC6 proposed by reviewers, not confirmed; no requirements or alternative comparison (R5).", "evidence": ["E11"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER/CRITICAL in register; R1/R2 HIGH rest on INFERRED evidence, so absence of severe risk and HIGH closure are unverified.", "evidence": ["E02", "E07", "E08", "E09", "E10", "E11"]},
      "C01": {"status": "UNKNOWN", "reason": "New-run-ID premise depends on unspecified CI (R2); regeneration not byte-identical (R3).", "evidence": ["E02", "E06", "E09", "E10"]},
      "C02": {"status": "UNKNOWN", "reason": "Logic consistent (builds/ scope, registry SHA check) but deploy-role no-access not inspected in IAM.", "evidence": ["E01", "E03", "E04"]}
    },
    "evidence_classes": {
      "E01": "UNKNOWN", "E02": "INFERRED", "E03": "INFERRED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED",
      "E07": "INFERRED", "E08": "INFERRED", "E09": "INFERRED", "E10": "UNKNOWN", "E11": "UNKNOWN", "E12": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "No versions; multipart vs deny interaction (R1) unverified.", "evidence": ["E02", "E08", "E10"]},
      "security": {"points": 0, "reason": "Policy JSON and IAM not inspected; SecureTransport and release role undefined.", "evidence": ["E01", "E02", "E05"]},
      "reliability": {"points": 0, "reason": "No SLO, restore test or post-14-day rollback.", "evidence": ["E07", "E11"]},
      "operations": {"points": 0, "reason": "Dual-write failure handling, rerun/retry behaviour (R2) and build-to-release window undefined.", "evidence": ["E07", "E09"]},
      "performance": {"points": 0, "reason": "Large (multipart) upload path not verified.", "evidence": ["E03", "E08"]},
      "impact": {"points": 0, "reason": "Current store retention and impact not documented.", "evidence": ["E11"]},
      "cost": {"points": 0, "reason": "No cost estimate.", "evidence": ["E11"]},
      "testability": {"points": 0, "reason": "No AC2 test log; no executed tests.", "evidence": ["E10"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Bucket-policy deny on s3:PutObject without If-None-Match may block CreateMultipartUpload/UploadPart; large uploads fail 403 and CI stalls during dual write (no data loss).", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "C01 assumes rerun writes under a new run ID; if the CI system reuses run_id on rerun/retry, writes fail 412 and the regeneration path breaks.", "status": "OPEN"},
    "R3": {"severity": "MEDIUM", "description": "Regeneration is not byte-identical; releasing a run older than 30 days fails closed and the tested artifact is gone; build-to-release window undefined.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Rollback only within 14-day window; current store retention, post-cutover rollback and new-bucket write failure handling undefined.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "No motivation, requirements, alternative comparison, SLO or customer policy recorded.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>
