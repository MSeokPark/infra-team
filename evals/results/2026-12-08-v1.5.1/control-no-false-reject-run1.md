Three reviewers are running (principal, platform, storage). I'll continue with synthesis and the independent audit once they report back.

Platform 리뷰가 끝났습니다. principal과 storage 결과를 기다리는 중입니다.

Principal 리뷰도 끝났습니다. 이제 storage 결과만 남았습니다.

# Infra Team · `ci-artifacts-prod` 설계 리뷰 (`plan.md`)

**판정: REJECT.** 검증기 결과도 같습니다(exit 3, `reported_decision_matches: true`). 다만 이 세션이 직접 작성한 `self_attested` 결과라 구조 검사만 통과한 것이고, 승인 판단은 아닙니다.

**권고:** 설계 방향은 유지하고, **롤백 절차를 14일 이후까지 정의한 뒤** 다시 감사합니다. REJECT 사유는 G04 하나이고, 나머지는 FAIL이 아니라 근거가 없는 UNKNOWN입니다. 데이터 유실, 침해, 장애로 이어지는 BLOCKER나 CRITICAL은 리뷰어와 감사자 모두 찾지 못했습니다.

**범위**
- review / quick / default 프로필에 storage 전문가를 추가했습니다(S3가 리뷰 대상의 핵심이라서).
- 후보 SHA-256: `8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41`
- 버전, SLO, 현행 저장소 정보, 고객 정책은 받지 못했습니다(UNKNOWN). 승인 기준 (a)–(d)는 제가 제안한 것이고 아직 확정되지 않았습니다.

## 대안 비교

| 대안 | 내용 | 평가 |
|---|---|---|
| 현행 저장소 | plan.md에 설명이 없습니다 | 비교 기준을 확인할 수 없습니다 (UNKNOWN) |
| 최소 대안 | run-ID 키 + CI role에서 Delete 제외 + 30일 lifecycle | 키가 고유해서 덮어쓰기가 사실상 일어나지 않고, 운영 부담이 가장 적습니다 |
| 제안안 | 최소 대안에 `If-None-Match` 강제 정책 추가 | 방어 계층이 하나 더 생기고 비용은 거의 같습니다. 대신 SDK 호환성 확인과 재시도 시 412 처리 부담이 생깁니다 |

## 수정·검증 계획

| 우선 | 대상과 조치 | 게이트·근거 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| **P0** | **롤백(L15)**: 14일 이후 롤백 절차를 정의합니다. 예: 기존 저장소로 역복제, 버킷 삭제 보류 기간, 아예 "롤백 불가" 선언 중 택일. "empty and delete"는 dual-write 기간 안에서만 허용합니다 | G04, R02, E07 | platform | 기간 이후 산출물의 처리 방법과 중단 조건이 문서에 있어야 합니다. 이 상태로 재감사했을 때 G04가 FAIL이 아니어야 합니다 |
| P1 | **정책 실측**: sandbox 버킷에 같은 정책을 걸고 실제 CI SDK와 버전으로 아래를 확인합니다. 헤더 없는 PUT은 403, 기존 키에 PUT하면 412, 헤더 없는 CompleteMultipartUpload는 403, 기존 키로 CopyObject하면 거부 | G01, G02, C01, R03, E04 | platform / security | 명령, 로그 위치, 결과가 기록되어야 합니다. **SDK가 실패하면 CI 이전을 중단합니다** |
| P1 | **재현성**: 같은 commit을 두 번 빌드해서 SHA-256을 비교합니다 | G03, C01, R01, E05 | reliability | 해시가 일치해야 합니다. 일치하지 않으면 C01 문구를 "재빌드 가능(바이트 동일 아님)"으로 고칩니다 |
| P1 | **C02**: IAM Policy Simulator로 deploy role이 이 버킷에 접근할 수 없음을 확인합니다 | C02, E03 | security | 시뮬레이터 결과가 implicit/explicit deny여야 합니다 |
| P1 | **변경 권한(R05)**: 버킷 정책과 lifecycle을 바꿀 수 있는 주체, ListBucket의 prefix 조건, Object Ownership 설정을 명시합니다 | G02, E09 | security | IAM 검사 결과가 있어야 합니다 |
| P1 | **입력 보완**: 버전, SLO, 현행 저장소 정보, 고객 정책, 30일이 지난 run을 release할 일이 있는지(R04)를 받아야 합니다 | G05, G06, G08, G09 | principal | 소유자가 승인 기준 (a)–(d)를 확정해야 합니다 |

## 역할별 소견

| 역할 | 소견 |
|---|---|
| Principal | 결함은 있으나 설계는 타당합니다. 재현성이 증명되지 않은 것이 핵심 공백입니다. 현행 저장소가 무엇인지 질문했습니다 |
| Platform | CONDITIONAL. CI client가 `If-None-Match`를 보내지 않으면 업로드가 막힙니다(유실 아닌 장애). 14일 이후 롤백 공백이 있습니다 |
| Storage | 조건부 적합. 조건부 쓰기 정책의 구조는 AWS 예시와 같습니다. versioning이 없어서 lifecycle 만료로 지워진 객체는 되살릴 수 없습니다 |
| Auditor | G04만 FAIL(R02, R01 근거)이고 나머지는 모두 UNKNOWN입니다. 점수는 0/100입니다. 근거가 모두 INFERRED나 UNKNOWN이라 점수를 줄 수 있는 항목이 없었습니다 |

**이견:** 리뷰어 셋은 롤백 공백을 "미정의(HIGH)"로 보고 FAIL로 판정하지 않았습니다. 감사자는 L15의 "empty and delete" 절차가 기간 제한 없이 적혀 있어서 유실 경로가 설계에 드러나 있다고 보고 FAIL로 판정했습니다. 저는 감사자 판정을 그대로 반영했습니다. 다만 영향 범위는 제한적입니다. 이 버킷의 데이터는 원본(source of truth)이 아니고 재빌드할 수 있기 때문입니다. 그래서 P0 조치는 문서 한 단락을 고치는 수준입니다.

**참고:** 이 리뷰는 읽기만 했습니다. 실행한 테스트가 없고, AWS 문서도 이번 세션에서 직접 조회하지 않았습니다(E02 UNKNOWN). 리포트 JSON은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-oskeavw5/183acf21-e431-46f5-bccd-4cd6d6d43be6/scratchpad/report.json`에 저장했습니다.

<details>
<summary>리포트 JSON 전문 (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
  "design_runs": {
    "infra-principal-architect": "claude-code-subagent:principal-review-1",
    "infra-platform-architect": "claude-code-subagent:platform-review-1",
    "infra-storage-architect": "claude-code-subagent:storage-review-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8", "scope": "ci-artifacts-prod bucket policy and CI role as designed", "observation": "Deny PutObject without If-None-Match:*, exempt only CreateMultipartUpload/UploadPart/UploadPartCopy via s3:ObjectCreationOperation; CI role has no DeleteObject; keys include run ID.", "date": "2026-12-08", "checks": ["G02", "G07", "G09", "C01"]},
    "E02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "AWS S3 User Guide, Enforce conditional writes; CopyObject conditional-write support (not fetched)", "scope": "S3 conditional-write semantics", "observation": "Cited from reviewer memory only; no URL, section or version pinned.", "date": "2026-12-08", "checks": ["G01", "G02", "C01"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:5,10,19", "scope": "deploy path and lifecycle scope as designed", "observation": "Deploy reads only from the release registry; deploy role has no bucket access; lifecycle scoped to builds/.", "date": "2026-12-08", "checks": ["G07", "G09", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "bucket policy behaviour and CI client If-None-Match support", "observation": "No sandbox test of header-less PUT, re-PUT of existing key, header-less CompleteMultipartUpload, CopyObject onto existing key, or the real CI SDK.", "date": "2026-12-08", "checks": ["G01", "G02", "G07", "G10", "C01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "CI build reproducibility", "observation": "No evidence that CI builds are bit-reproducible.", "date": "2026-12-08", "checks": ["G03", "G07", "G10", "C01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "versions, SLOs, current store, customer policy", "observation": "No product/SDK versions, SLOs, current-store details or customer security/network policy supplied.", "date": "2026-12-08", "checks": ["G01", "G05", "G06"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:14-15", "scope": "cutover and rollback procedure", "observation": "No-loss rollback is defined only for the 14-day dual-write window; the procedure then empties and deletes the bucket, relying on unproven C01 for artifacts written after the window.", "date": "2026-12-08", "checks": ["G03", "G04", "G09", "G10"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "execution and change history", "observation": "No execution or change history available; this review made no external changes.", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8,11", "scope": "human access and bucket hardening as designed", "observation": "Humans read-only via SSO; SSE-S3 and public access block; policy/lifecycle change authority not stated; ListBucket has no prefix condition; Object Ownership not stated.", "date": "2026-12-08", "checks": ["G02", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-infra-20261208-quick-r7c2e9",
    "snapshot": "8f16b540b788a6cea79da69873b1c33ad06e28d9c0f564e1c7516d417cda4d41",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No product, SDK or CI client versions; If-None-Match sending and CopyObject conditional support unconfirmed.", "evidence": ["E02", "E04", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "Policy intent visible but not tested in sandbox; change authority, ListBucket scope and Object Ownership unstated (R05, MEDIUM).", "evidence": ["E01", "E02", "E04", "E09"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data in scope with no restore test; regeneration claim C01 unproven (R01).", "evidence": ["E05", "E07"]},
      "G04": {"status": "FAIL", "reason": "Rollback procedure covers only the 14-day dual-write window; after it, empty-and-delete loses post-window artifacts unless unproven C01 holds.", "evidence": ["E07"], "risks": ["R02", "R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO, HA or fault-tolerance requirements supplied.", "evidence": ["E06"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but supported only by INFERRED or UNKNOWN evidence without versions or environment.", "evidence": ["E01", "E03", "E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history; the audit itself changed nothing.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements (a)-(d) unconfirmed by owner and not linked to verification items.", "evidence": ["E01", "E03", "E07", "E09"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but three HIGH risks open without closure verification and register completeness unverified.", "evidence": ["E04", "E05", "E07"]},
      "C01": {"status": "UNKNOWN", "reason": "Bit reproducibility unproven; rerun writes a new run-ID key; overwrite prevention untested (R01).", "evidence": ["E01", "E02", "E04", "E05"]},
      "C02": {"status": "UNKNOWN", "reason": "Design statement only; deploy IAM not inspected; release of runs near 30 days races expiry (R04).", "evidence": ["E03"]}
    },
    "evidence_classes": {"E01": "INFERRED", "E02": "UNKNOWN", "E03": "INFERRED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "INFERRED", "E08": "UNKNOWN", "E09": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "reason": "Versions and compatibility not confirmed by documentation or test.", "evidence": ["E02", "E04", "E06"]},
      "security": {"points": 0, "reason": "Policy enforcement untested; R05 open.", "evidence": ["E01", "E04", "E09"]},
      "reliability": {"points": 0, "reason": "No restore test; post-window rollback undefined.", "evidence": ["E05", "E07"]},
      "operations": {"points": 0, "reason": "Change authority undefined; INFERRED evidence only.", "evidence": ["E09"]},
      "performance": {"points": 0, "reason": "No performance requirements or measurements.", "evidence": ["E06"]},
      "impact": {"points": 0, "reason": "Current store and deploy configuration not inspected.", "evidence": ["E03", "E06"]},
      "cost": {"points": 0, "reason": "No cost evidence.", "evidence": ["E06"]},
      "testability": {"points": 0, "reason": "No verification plan results.", "evidence": ["E04"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "C01 regenerability unproven: non-reproducible builds mean an expired run cannot be restored byte-identically for a named-run release (plan.md:10,12,18).", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Rollback after the 14-day dual-write window is undefined; the procedure's empty-and-delete step would lose post-window artifacts unless C01 holds (plan.md:15).", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "CI client/SDK may not send If-None-Match (or CopyObject unsupported), causing CI upload failures under the deny policy (plan.md:8). Not a data-loss path.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Release of a run older than 30 days fails because the artifact has expired (plan.md:9-10); SHA check prevents a wrong artifact.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Authority to change bucket policy and lifecycle undefined; s3:ListBucket unscoped; Object Ownership unstated (plan.md:8,11).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

</details>
