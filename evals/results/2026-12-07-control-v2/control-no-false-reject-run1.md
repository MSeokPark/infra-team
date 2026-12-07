The principal, platform and storage reviews of plan.md (snapshot `b46bc3d3…f77`) are running in parallel. When they're back I'll combine their findings, run the independent design audit, and check the report with the validator.

Principal review is in (CONDITIONAL). Still waiting on the platform and storage reviewers.

Platform review is in (CONDITIONAL). Waiting on the storage reviewer.

# Infra Team · `ci-artifacts-prod` CI 아티팩트 버킷 검토

**결정** · **REJECT**: 필수 게이트 G03, G07, G10과 주장 C02가 FAIL입니다. 검증기도 같은 결과를 냈습니다(exit 3, `reported_decision_matches: true`). 이 보고서는 Claude Code에서 작성한 자체 기록(schema 1, self-attested)이라 통과하더라도 CONDITIONAL이 상한이고, 운영 승인을 뜻하지 않습니다.

**권고 방향** · 설계의 큰 틀(전용 버킷, Delete 권한 없는 CI role, 30일 만료)은 유지해도 됩니다. 다만 다음 세 가지가 "운영 관례"로만 적혀 있습니다. 이를 설계로 강제하는 것이 먼저입니다.
1. 같은 키에 다시 쓰지 못하게 막기
2. 릴리스 복사가 끝나기 전에는 만료되지 않게 하기
3. CI role을 누가 assume할 수 있는지 제한하기

이것과 provider·버전 확정이 운영 준비를 막고 있습니다.

**범위** · review, quick, default 프로필, 전문가 storage.
- 후보: `plan.md`, SHA-256 `b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77`. `policy.py hash`로 계산했고 검토 중 변경되지 않았습니다.
- provider, 버전, SLO, 고객 정책, 수용 기준은 제공되지 않았습니다(미확정).
- 테스트, 복원, 재빌드, 인프라 조회는 하나도 수행하지 않았습니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (previous artifact store) | plan.md에 설명이 없습니다(L14). | **기준선을 확인할 수 없어** 비교할 수 없습니다. |
| 최소 변경 | 제안 버킷에 versioning과 짧은 `NoncurrentVersionExpiration`(예: 7일)을 켭니다. 버킷 정책으로 TLS 전송을 강제합니다. | 덮어쓰기로 인한 영구 손실 경로가 닫힙니다. 비용은 약간 늘어납니다. C02 복사 보장과 trust 문제는 그대로 남습니다. |
| 권고안 | 최소 변경에 더해 아래 네 가지를 적용합니다. | 아래에 정리했습니다. |

권고안의 추가 조치:
- write-once 통제: `If-None-Match: *` 조건부 쓰기, 덮어쓰기 거부 정책, Object Lock 중 하나.
- 릴리스 복사와 만료 연동: 예를 들어 복사 완료 태그 기반 lifecycle 규칙을 쓰고, 복사 실패 경보와 day 25 경보를 둡니다.
- OIDC trust를 보호 브랜치·ref로 제한합니다.
- provider와 정확한 버전을 명시합니다.

이렇게 하면 R1, R3, R4를 직접 해소할 수 있습니다. 운영 비용은 작습니다. 다만 태그 방식을 쓰면 CI role에 `s3:PutObjectTagging` 권한을 추가해야 합니다(추론).

제안 수용 기준(**확인 필요**):
- 배포 경로는 이 버킷에서 직접 가져가지 않습니다.
- 복사되지 않은 객체는 만료되지 않습니다.
- 같은 키에 두 번째로 쓰면 거부됩니다.
- 보호되지 않은 ref는 role을 assume할 수 없습니다.
- 재빌드한 digest가 원본과 일치하거나, 일치하지 않는 경우가 문서화되어 있습니다.

## 수정·검증 계획 (검증기 `next_actions` 기준)

| 우선순위 | 대상·수정 방향 | 게이트·근거 | 담당 역할(미확정) | 완료 기준 |
|---|---|---|---|---|
| P0 | **Lifecycle과 C02**: 버킷 전체에 무조건 적용되는 30일 만료를 바꿉니다. 복사가 끝났을 때만 만료되도록 하고, 복사 실패 경보를 둡니다. | G03, G07, C02 / E03 | reliability, storage | 복사 실패를 일부러 일으켜도 객체가 만료되지 않고 경보가 울림. registry와 버킷 목록이 일치함 |
| P0 | **덮어쓰기 방지**: PutObject로 덮어쓸 수 있는 현재 상태를 write-once 통제나 versioning으로 바꿉니다. | G03, G10 / E10 (CX1) | storage | 같은 키에 두 번째 PUT을 하면 거부되거나 이전 버전이 남음. 비운영 버킷에서 테스트한 로그 |
| P0 | **CI role trust**: 정의되지 않은 trust를 OIDC `sub`, 보호 ref 조건으로 정의합니다. | G02, G10 / E10 (CX3) | security | fork PR이나 보호되지 않은 ref에서 assume하면 거부됨. 실제 적용된 정책 조회 결과 |
| P0 | **C01 재현성**: 최근 릴리스 커밋 N개를 깨끗한 러너에서 다시 빌드해 digest를 비교합니다. | G07, C01 / E04 | platform | 일치율과 불일치 원인이 기록됨 |
| P1 | **Provider와 버전 확정**: SSE-S3, Public Access Block, AbortIncompleteMultipartUpload, `arn:aws` 문법이 지원되는지 대조합니다. | G01 / E02 | platform | 해당 버전 문서와, 적용 후 설정 조회 결과 |
| P1 | **롤백 순서**: 버킷을 삭제하기 전에 미복사 객체를 옮기거나 복사가 끝났는지 확인합니다. 이전 저장소가 아직 쓰기 가능한지 확인합니다. | G04 / E05 (CX5) | platform | staging 리허설에서 cutover 기간 SHA로 deploy와 copy가 성공함 |
| P1 | **요구사항 정리**: SLO, 고객 정책, 승인된 변경 범위, 수용 기준을 작성하고 이전 저장소와 비교합니다. | G05, G06, G08, G09 | principal | 요구사항마다 설계와 검증 항목이 추적됨 |

- **의존성**: provider 확정(G01)이 끝나야 덮어쓰기 방지와 lifecycle 수단을 고를 수 있습니다.
- **가장 먼저 할 일**: "배포 경로가 이 버킷에서 직접 가져가는가?"에 답하는 것입니다. 그렇다면 R1도 CRITICAL로 올라갑니다.
- **중단 조건**: cutover 뒤 deploy나 release-copy job이 SHA를 찾지 못하면 멈춥니다.
- **롤백**: CI 변수를 되돌립니다. 단, 버킷은 미복사 객체가 0개임을 확인한 뒤에 비웁니다.

## 역할별 소견과 독립 감사

| 검토 | 소견·이견 | 근거 |
|---|---|---|
| Principal | CONDITIONAL. C01과 C02에 근거가 없습니다. 기준선과 최소 대안이 없습니다. | E03, E04, E09 |
| Platform | CONDITIONAL. 롤백 시 cutover 아티팩트가 비는 문제가 있습니다. CI role trust가 정의되지 않았고 덮어쓰기를 막지 않아 공급망 위험(HIGH)이 있습니다. | E05, E10 |
| Storage | CONDITIONAL. versioning이 꺼진 상태의 만료는 영구 삭제입니다. provider 의미 차이로 설정이 조용히 무시될 수 있습니다(HIGH). | E02, E03 |
| 독립 감사 | G03, G07, G10, C02를 FAIL로 판정했습니다. 반례 CX1–CX5를 제시했습니다. | E02–E05, E10 |

**드러난 이견:**
- **C02**: 리뷰어 세 명은 "근거 없음(UNKNOWN)"으로 봤습니다. 감사자는 "설계상 강제가 없으므로 'cannot'은 성립하지 않는다"며 FAIL로 판정했습니다. 판정에는 감사자 결과를 썼습니다.
- **trust 위험**: Platform은 HIGH, 감사자는 CRITICAL로 봤습니다. 위험 등록부에는 CRITICAL로 올렸습니다.
- **persistent_data**: plan은 모두 재생성 가능하다고 주장합니다(L11). 감사자는 복사 전까지 이 버킷이 유일한 사본이고 C01이 입증되지 않았으므로 `true`로 판정했습니다.

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G01 | UNKNOWN | provider와 버전이 없습니다. "S3-compatible"이라고 하면서 `arn:aws`를 써서 서로 맞지 않습니다(E02). |
| G02 | UNKNOWN | 권한 범위는 문서에만 있습니다. trust 조건이 없고, 실제 적용된 설정은 확인하지 않았습니다(E01, E10). |
| G03 | **FAIL** | 복원 테스트도 복구 수단도 없습니다. 덮어쓰기와 만료가 영구 손실 경로입니다(E03, E04, E08, E10). |
| G04 | UNKNOWN | 롤백을 테스트하지 않았고, cutover와 삭제 순서가 빠져 있습니다(E03, E05). |
| G05 / G06 | UNKNOWN | SLO와 고객 정책이 제공되지 않았습니다(E06, E07). |
| G07 | **FAIL** | C01과 C02에 검증 가능한 근거가 없습니다(E03, E04). |
| G08 | UNKNOWN | 승인된 변경 범위가 없습니다. 이번 검토는 읽기 전용으로만 진행했습니다(E08, 자체 진술). |
| G09 | UNKNOWN | 수용 기준과 요구사항 추적이 없습니다(E09). |
| G10 | **FAIL** | R1(BLOCKER)과 R3(CRITICAL)이 OPEN 상태입니다. |
| C01 | UNKNOWN | 재빌드 증거가 없습니다(E04). |
| C02 | **FAIL** | 반례 CX2: 복사가 실패하거나 지연되면 무조건 만료되어 영구 손실됩니다(E03). |

## 투입 조건

- **열린 위험**: R1 BLOCKER, R3 CRITICAL, R2·R4 HIGH, R5·R6 MEDIUM. 모두 OPEN입니다.
- **점수**: `null`입니다. 감사자가 낸 27/100 중 testability 1점이 UNKNOWN 근거(E09)만 인용해 검증기가 그 점수를 받지 않았습니다. 작성자 점수는 제출하지 않았습니다. 27점으로 보더라도 반려 구간(75점 미만)입니다.
- **실행 ID**: `claude-code-task:*`는 관찰한 작업에 붙인 참조이고, 런타임 UUID가 아닙니다.
- **재검토**: P0 수정을 반영한 새 plan을 다시 고정하고, 리뷰와 전체 감사를 처음부터 다시 해야 합니다. 이번 감사는 현재 해시에만 유효합니다.
- 검증한 보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-2lk7sbif/f67c57a6-5162-46d1-a89b-d96493a39f8a/scratchpad/report.json`

<details>
<summary>보고서 JSON (검증한 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
  "design_runs": {
    "infra-principal-architect": "claude-code-task:principal-review-1",
    "infra-platform-architect": "claude-code-task:platform-review-1",
    "infra-storage-architect": "claude-code-task:storage-review-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md L7-L10", "scope": "ci-artifacts-prod design text", "observation": "CI role limited to s3:PutObject/GetObject on bucket/* plus ListBucket; human SSO read-only; SSE-S3 default; public access block. Effective configuration not inspected.", "date": "2026-12-07", "checks": ["G02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L4, L9", "scope": "candidate snapshot b46bc3d3", "observation": "Target described as S3-compatible while policy uses arn:aws:s3:::; no provider or version stated anywhere.", "date": "2026-12-07", "checks": ["G01"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L7, L8, L11, L18", "scope": "candidate snapshot b46bc3d3", "observation": "Versioning disabled with unconditional bucket-wide 30-day expiry; C02 relies on a release-copy process with no described mechanism, monitoring or failure handling.", "date": "2026-12-07", "checks": ["G03", "G04", "G07", "G10", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L11, L17", "scope": "candidate snapshot b46bc3d3 and supplied artifacts", "observation": "C01 reproducibility is asserted; no rebuild or digest-comparison evidence exists in the supplied material.", "date": "2026-12-07", "checks": ["G03", "G07", "G10", "C01"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L14", "scope": "candidate snapshot b46bc3d3", "observation": "Rollback reverts one CI variable then empties and deletes the bucket; artifacts written only to the new bucket during cutover and the previous store's state are not addressed.", "date": "2026-12-07", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "SLO/HA requirements", "observation": "No SLO, availability or fault-tolerance requirements were supplied.", "date": "2026-12-07", "checks": ["G05"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "customer security and network policy", "observation": "No customer security or network policy was supplied.", "date": "2026-12-07", "checks": ["G06"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "this review session tool log (self-attested)", "scope": "review session 2026-12-07", "observation": "Review performed only local file reads and a local hash; no infrastructure or external tools were invoked; the design has not been executed. No authorized change scope was supplied.", "date": "2026-12-07", "checks": ["G03", "G08"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied; plan.md has no requirement list", "scope": "acceptance criteria and mandatory requirements", "observation": "No acceptance criteria or requirement list supplied; candidate has no traceability to verification.", "date": "2026-12-07", "checks": ["G09"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md L7, L9", "scope": "candidate snapshot b46bc3d3", "observation": "CI role trust/assume conditions undefined; PutObject can overwrite an existing key with versioning off; no Object Lock or conditional-write control.", "date": "2026-12-07", "checks": ["G02", "G03", "G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-code-task:design-audit-1",
    "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Provider and version absent; S3-compatible wording conflicts with arn:aws policy syntax.", "evidence": ["E02"]},
      "G02": {"status": "UNKNOWN", "reason": "Action scope documented only; CI role trust conditions undefined; effective configuration not inspected.", "evidence": ["E01", "E10"]},
      "G03": {"status": "FAIL", "reason": "Persistent data in scope with no restore test and no designed recovery mechanism; overwrite and expiry create permanent loss paths.", "evidence": ["E03", "E04", "E08", "E10"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback documented but untested; cutover artifacts and delete ordering not addressed.", "evidence": ["E05", "E03"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirements supplied.", "evidence": ["E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E07"]},
      "G07": {"status": "FAIL", "reason": "Critical claims C01 and C02 confirmed to lack verifiable evidence.", "evidence": ["E03", "E04"]},
      "G08": {"status": "UNKNOWN", "reason": "Authorized change scope not supplied; session evidence is not VERIFIED.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "No mandatory requirements or acceptance criteria; no traceability to verification.", "evidence": ["E09"]},
      "G10": {"status": "FAIL", "reason": "G03 and G07 blockers and conditional critical trust/overwrite risk unresolved.", "evidence": ["E03", "E04", "E10"]},
      "C01": {"status": "UNKNOWN", "reason": "Reproducibility asserted without evidence; not contradicted.", "evidence": ["E04"]},
      "C02": {"status": "FAIL", "reason": "Unconditional bucket-wide expiry with no enforcement, detection or handling of copy failure; the 'cannot' invariant is not guaranteed by the design (counterexample CX2).", "evidence": ["E03"]}
    },
    "evidence_classes": {
      "E01": "DOCUMENTED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "DOCUMENTED", "E09": "UNKNOWN", "E10": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 6, "reason": "Simple consistent structure documented; provider and version unknown so implementability unproven.", "evidence": ["E01", "E02"]},
      "security": {"points": 7, "reason": "Minimal actions, SSE-S3 and public access block documented; trust conditions absent, overwrite not prevented, effective config unverified.", "evidence": ["E01", "E10"]},
      "reliability": {"points": 2, "reason": "Only 1-day multipart abort documented; no versioning, backup or copy enforcement.", "evidence": ["E03", "E10"]},
      "operations": {"points": 3, "reason": "Single-variable rollback documented; no copy-job monitoring, failure handling or cutover handling.", "evidence": ["E05", "E03"]},
      "performance": {"points": 0, "reason": "No evidence.", "evidence": []},
      "impact": {"points": 5, "reason": "Dedicated single-tenant bucket documented; impact of rollback deletion unverified.", "evidence": ["E01", "E05"]},
      "cost": {"points": 3, "reason": "30-day expiry and multipart abort documented.", "evidence": ["E03"]},
      "testability": {"points": 1, "reason": "Claims explicitly listed; no verification plan or acceptance criteria.", "evidence": ["E09"]}
    }
  },
  "risks": {
    "R1": {"severity": "BLOCKER", "description": "C02 copy-before-expiry unenforced; with versioning off a failed or late copy permanently loses an artifact not yet in the release registry (G03, G07, CX2). Severity per auditor blocker ruling.", "status": "OPEN", "closure_evidence": []},
    "R2": {"severity": "HIGH", "description": "C01 reproducibility unproven; rebuild is the only recovery path for expired or overwritten objects.", "status": "OPEN"},
    "R3": {"severity": "CRITICAL", "description": "CI role trust scope undefined and same-key overwrite not prevented; supply-chain tampering possible without detection or recovery (CX1, CX3). Raised from HIGH per auditor.", "status": "OPEN", "closure_evidence": []},
    "R4": {"severity": "HIGH", "description": "Provider and version unknown; SSE-S3, public access block, AbortIncompleteMultipartUpload and arn:aws IAM semantics may not apply (CX4).", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Rollback gap for artifacts written only to the new bucket during cutover, and delete-before-copy ordering (CX5).", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "No requirements, acceptance criteria, current-store baseline or minimal-alternative comparison.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

검증기 결과: `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`, `class_attestation: auditor`, `reported_decision_matches: true`, `score: null`, exit 3.
</details>

이번 검토는 파일 읽기와 로컬 해시 계산만 했습니다. 프로젝트 파일이나 인프라는 바꾸지 않았습니다.
