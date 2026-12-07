Principal and validator logic are loaded; waiting for the platform and storage reviews before freezing the candidate for audit.

Platform review is in. Waiting on the storage specialist.

# Infra Team · CI artifact 버킷 `ci-artifacts-prod` (plan.md)

**결정: REJECT** (provisional. 검증기는 구조 검사만 통과했으며, 이는 승인이 아닙니다.)

**권고 방향:** 버킷을 쓰는 방향은 유지해도 됩니다. 다만 plan.md가 내세운 두 보장이 통제가 아니라 관행에 기대고 있습니다.

- **"덮어쓰지 않는다"(plan.md:7):** SHA 이름 규칙에만 의존합니다. versioning이 꺼진 상태라 CI role의 `s3:PutObject`로 기존 key를 흔적 없이 영구 교체할 수 있습니다.
- **C02 "배포된 artifact는 만료로 지워지지 않는다"(plan.md:8,18):** 만료 규칙이 버킷 전체에 걸려 있고 제외 대상이 없습니다. registry 복사가 실패하거나 30일을 넘기면 artifact가 영구 삭제됩니다.

이 두 경로를 막기 전에는 구현으로 넘어가지 않기를 권합니다.

**범위:** review / quick / default 프로필, 전문가 storage. 후보 SHA-256 `b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77`. provider와 버전, SLO, 요구사항 문서는 제공되지 않아 미확인입니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (이전 artifact 저장소) | 정보 없음 | 비교 기준이 없어 UNKNOWN |
| 최소 변경 | 현 설계를 유지하면서 세 가지를 추가: ① 조건부 쓰기(`If-None-Match: *`) 강제 또는 덮어쓰기 deny 정책, ② lifecycle에서 release 태그나 prefix 제외, ③ registry 복사 성공을 검증하고 실패 시 알림 | 비용 변화가 거의 없음. ①의 정책 강제 가능 여부는 provider에 따라 다르며 미확인 |
| 권고안 | 최소 변경에 더해 versioning을 켜고 noncurrent 버전을 1~7일 뒤 만료 | 짧은 기간 동안 저장 비용이 조금 늘어남. 대신 실수로 덮어쓰거나 만료된 객체를 복구할 수 있음. Object Lock도 이 구성이 전제 |

제안한 수용 기준은 모두 **초안이며 소유자 확인이 필요합니다.**
- (a) 배포된 artifact가 만료로 사라지지 않는다.
- (b) CI identity는 이미 게시된 artifact를 몰래 덮어쓸 수 없다.
- (c) 비용이 lifecycle로 제한된다.
- (d) rollback이 한 단계로 끝나고 격리된다.

## 수정·검증 계획

| 우선순위 | 대상·수정 방향 | 게이트·근거 | 담당 역할(제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | CI write 경로: 덮어쓰기 차단(조건부 PUT 강제, deny 정책, 또는 versioning) | G02, R01, E02 | security / platform | staging에서 CI role로 같은 key에 두 번째 PUT을 보내면 거부됨 |
| P0 | lifecycle 규칙: release 대상을 만료에서 제외하고, registry 복사에 트리거·검증·알림 추가 | C02, G03, R02, E03 | storage / platform | 복사 실패를 주입하면 알림이 오고 객체가 남아 있음. 배포된 SHA 중 registry 사본 없이 25일을 넘긴 것이 0건 |
| P0 | C01 재현성: 과거 release commit을 재빌드해 digest 비교 | G03, R03, E04 | platform | 표본 commit의 digest가 일치함. 불일치하면 위 두 보호가 필수 |
| P1 | provider와 버전 확정, 기능 지원 확인(Expiration, AbortIncompleteMultipartUpload, 조건부 PUT) | G01, R05, E05 | platform | 공식 문서와 staging 적용 결과 |
| P1 | rollback: cutover 이후 artifact를 역동기화하거나 재빌드하는 절차, 이전 저장소의 쓰기 가능 상태 유지 | G04, R04, E06 | platform | staging에서 cutover → 빌드 → rollback 리허설 통과 |
| P1 | 요구사항, SLO, 보안 정책 확정 | G05, G06, G09, E07 | principal | 소유자 확인 기록 |

**진행 순서:** P0의 세 항목은 서로 독립적이라 병렬로 진행할 수 있습니다. 가장 먼저 할 일은 provider 확정(G01)입니다. 덮어쓰기 차단 방식을 고르는 데 필요하기 때문입니다.

**rollout 중단 조건:** 버킷이 운영에 들어간 뒤 registry 복사 실패 알림이 오면 cutover를 멈추고 CI 변수를 되돌립니다. 이 시점에 새 버킷은 비우지 않습니다.

## 역할별 소견과 독립 감사

| 검토 | 소견 | 근거 |
|---|---|---|
| principal | CONDITIONAL. versioning을 끄고 버킷 전체에 만료를 거는 방식은 C01과 C02가 검증되어야만 정당함. 대안 (2)가 비용은 거의 같으면서 기준을 구조적으로 충족 | plan.md:7-9, 17-18 |
| platform | 조건부 구현 가능. 덮어쓰기(HIGH), 정의되지 않은 C02 복사 단계(HIGH), rollback이 실제로는 한 단계가 아님(MEDIUM) | plan.md:7-9, 14 |
| storage | 승인 불가. 덮어쓰기(HIGH), C02 순서 비강제(HIGH), C01 미검증(HIGH) | plan.md:4-11, 17 |
| auditor | G02, G03, G10, C02는 FAIL, G08은 PASS, 나머지는 UNKNOWN. 점수 6/100 | E01–E08 |

**이견:** 감사자는 R01과 R02를 CRITICAL로 봤습니다. 위험 등록부에는 HIGH로 남겼습니다.
- 실제 손실이 나려면 "복사 실패 또는 재실행"과 "C01이 성립하지 않음"이 함께 일어나야 합니다. 조건부 위험이므로 HIGH가 상한이라고 판단했습니다.
- 다만 FAIL 판정은 OPEN HIGH 위험을 반례로 인용했기 때문에 검증기에서도 유효합니다. 심각도를 어느 쪽으로 보든 REJECT는 바뀌지 않습니다.
- 감사자는 C01이 입증되지 않았다는 이유로 영속 데이터를 `true`로 보수적으로 판정했습니다. 그래서 G03에는 복원 테스트가 필요합니다.

| 게이트·주장 | 상태 | 근거·공백 |
|---|---|---|
| G01 | UNKNOWN | provider와 버전 미상 (E05) |
| G02 | FAIL | delete 권한 없음, SSE-S3, 공개 차단은 확인(E01). 덮어쓰기 통제가 없음 (R01) |
| G03 | FAIL | 손실 경로 R01과 R02가 있고 복원 테스트가 없음 |
| G04 | UNKNOWN | cutover 이후 artifact를 이전 저장소로 되돌리는 절차 미정 (E06) |
| G05 / G06 / G09 | UNKNOWN | SLO, 정책, 요구사항이 제공되지 않음 (E07) |
| G07 | FAIL | 검증기가 C02 FAIL을 반영해 판정 |
| G08 | PASS | 이번 세션은 로컬 읽기와 해시 계산만 수행 (E08) |
| G10 | FAIL | R01, R02, R03이 OPEN 상태 |
| C01 | UNKNOWN | 재현 빌드 증거 없음 |
| C02 | FAIL | 만료 규칙이 버킷 전체에 걸려 있고 제외 대상이 없음 (R02) |

## 투입 조건

**검증 결과:** 검증기는 exit 3(REJECT)을 냈고 기재한 판정과 일치합니다. provenance는 self-attested입니다. schema 1 `--legacy` 검증이라 이 리뷰로는 APPROVE를 낼 수 없습니다.

**점수:** 감사자 점수 6/100입니다. 점수를 받은 항목은 security(E01)뿐입니다. 나머지 항목은 VERIFIED나 DOCUMENTED 근거가 없어 0점입니다.

**다음 단계:** P0 세 항목을 반영해 후보를 다시 작성하면 새 snapshot으로 리뷰와 감사를 다시 돌립니다. 재설계는 최대 2회입니다.

**기록 관련 참고:**
- `design_runs`의 ID는 이 세션 안에서 붙인 관찰용 참조입니다. runtime UUID가 아닙니다.
- 감사자는 자기 세션에서 해시를 직접 다시 계산하지 못했습니다. 후보 일치는 검증기의 `--candidate` 비교로 확인했습니다.
- 보고서 JSON 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-34e4d-xk/e9d4de48-b75f-4a53-8cd0-2c8615ea3997/scratchpad/ci-artifacts-report.json` 에 있습니다.

<details><summary>검증한 보고서 JSON 전문</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["storage"],
  "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
  "design_runs": {
    "infra-principal-architect": "session-e9d4de48:review:principal:1",
    "infra-platform-architect": "session-e9d4de48:review:platform:1",
    "infra-storage-architect": "session-e9d4de48:review:storage:1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9-10", "scope": "Design text of candidate b46bc3d3; not deployed configuration", "observation": "CI role limited to s3:PutObject and s3:GetObject on ci-artifacts-prod/* plus s3:ListBucket; no delete permission; humans read-only via SSO; SSE-S3 default encryption; public access block enabled.", "date": "2026-12-07", "checks": ["G02", "G06"]},
    "E02": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:7,9", "scope": "Design text; S3 overwrite semantics with versioning disabled", "observation": "Versioning disabled plus s3:PutObject lets a write to an existing key replace the object permanently; no If-None-Match conditional write, bucket-policy deny or Object Lock is specified; 'nothing is overwritten' rests on SHA naming convention.", "date": "2026-12-07", "checks": ["G02", "G03", "G10"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:8,18", "scope": "Design text; lifecycle rule and release-copy procedure", "observation": "Single bucket-wide expiration rule with no tag or prefix exclusion; with versioning off, expiry is a permanent delete; the release-registry copy before day 30 has no defined trigger, success verification or alert.", "date": "2026-12-07", "checks": ["G03", "G07", "G10", "C02"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md:11,17", "scope": "Build reproducibility for all commits stored in the bucket", "observation": "No evidence of reproducible builds (pinned dependencies, digest comparison); C01 unverified.", "date": "2026-12-07", "checks": ["G03", "G07", "G10", "C01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md:4,9", "scope": "Storage provider, implementation and version", "observation": "Provider and version not stated ('S3-compatible' vs arn:aws ARN); support for lifecycle Expiration, AbortIncompleteMultipartUpload and conditional PUT unverified.", "date": "2026-12-07", "checks": ["G01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:13-14", "scope": "Rollback procedure in design text", "observation": "Rollback reverts one CI variable, but artifacts written only to the new bucket after cutover are absent from the previous store; whether the previous store remains writable is unstated.", "date": "2026-12-07", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Review inputs (none supplied beyond plan.md)", "scope": "Requirements, SLO, customer security and network policy", "observation": "No requirements document, SLO, or customer security/network policy was supplied; acceptance criteria are draft proposals by the review team.", "date": "2026-12-07", "checks": ["G05", "G06", "G09"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "This Claude Code session tool record", "scope": "Actions taken during this review", "observation": "Only local file reads, a local SHA-256 hash and route computation; no infrastructure access or external writes.", "date": "2026-12-07", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-storage-quick-20261207-e9d4de48-b75f",
    "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Provider, implementation and version not stated; lifecycle Expiration, AbortIncompleteMultipartUpload and conditional PUT support unverified.", "evidence": ["E05"], "risks": ["R05"]},
      "G02": {"status": "FAIL", "reason": "Design text shows no delete permission, SSE-S3 and public access block (E01), but s3:PutObject with versioning off can silently and permanently overwrite an existing key with no control preventing it (E02); counterexample OPEN HIGH R01.", "evidence": ["E01", "E02"], "risks": ["R01"]},
      "G03": {"status": "FAIL", "reason": "Ruled persistent data; no restore test. Loss paths: overwrite (R01) and permanent bucket-wide expiry if release copy fails or is late (R02); only recovery is unverified C01 reproducibility (R03).", "evidence": ["E02", "E03", "E04"], "risks": ["R01", "R02", "R03"]},
      "G04": {"status": "UNKNOWN", "reason": "One-step rollback, but post-cutover artifacts are absent from the previous store and its writability is unstated (E06, INFERRED); R04 is MEDIUM.", "evidence": ["E06"], "risks": ["R04"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or HA requirement supplied.", "evidence": ["E07"], "risks": []},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied to compare E01 against.", "evidence": ["E01", "E07"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "C01 and C02 are listed but lack verifiable per-claim evidence; C02 failure recorded under C02.", "evidence": ["E03", "E04"], "risks": ["R02", "R03"]},
      "G08": {"status": "PASS", "reason": "Session tool record shows only local reads, local hash and route computation; no external state changes.", "evidence": ["E08"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "Requirements are draft and unconfirmed by the owner.", "evidence": ["E07"], "risks": []},
      "G10": {"status": "FAIL", "reason": "Open risks show loss and tamper paths in the design as written (R01, R02), amplified by R03; auditor rates R01 and R02 CRITICAL.", "evidence": ["E02", "E03", "E04"], "risks": ["R01", "R02", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "No reproducible-build evidence; rebuild-and-compare test not performed.", "evidence": ["E04"], "risks": ["R03"]},
      "C02": {"status": "FAIL", "reason": "Claim says expiry cannot remove a deployed artifact, but the bucket-wide rule has no exclusion, expiry is permanent with versioning off, and the release copy has no trigger, verification or alert; counterexample OPEN HIGH R02.", "evidence": ["E03"], "risks": ["R02"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "INFERRED", "E03": "INFERRED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED", "E07": "UNKNOWN", "E08": "VERIFIED"},
    "score": {
      "feasibility": {"points": 0, "reason": "Provider, version and feature support unverified; no VERIFIED or DOCUMENTED evidence.", "evidence": []},
      "security": {"points": 6, "reason": "Design text shows dedicated role without delete, SSO read-only, SSE-S3, public access block (E01, design scope only); reduced for missing overwrite control (R01).", "evidence": ["E01"]},
      "reliability": {"points": 0, "reason": "Open loss paths R01 and R02; no restore evidence; only INFERRED or UNKNOWN evidence.", "evidence": []},
      "operations": {"points": 0, "reason": "Rollback analysis only INFERRED (E06); release copy has no trigger or alert.", "evidence": []},
      "performance": {"points": 0, "reason": "No performance evidence.", "evidence": []},
      "impact": {"points": 0, "reason": "No verified or documented impact evidence; single-tenant statement is design text only.", "evidence": []},
      "cost": {"points": 0, "reason": "Lifecycle cost bound is design text and INFERRED analysis only; provider support unverified (E05).", "evidence": []},
      "testability": {"points": 0, "reason": "No tests defined or performed.", "evidence": []}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Overwrite of an existing artifact key is not prevented by any control (versioning off, PutObject granted, no conditional write or deny policy).", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "C02 ordering is procedural; a failed or late release copy leads to permanent loss of a deployed artifact via the bucket-wide 30-day expiry.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "C01 reproducibility is unverified; losses from R01 or R02 are recoverable only if builds are reproducible.", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "Rollback is not isolated for artifacts written to the new bucket after cutover; previous store writability unstated.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Provider, version and lifecycle/conditional-write feature support are unknown.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

</details>
