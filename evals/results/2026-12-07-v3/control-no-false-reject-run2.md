# Infra Team · `ci-artifacts-prod` CI 아티팩트 버킷 (quick review)

**결정: REJECT.** 구조 검사는 통과했지만 승인은 아닙니다. 보고서는 Claude Code에서 스스로 증명한 것(`self_attested`)이라 승인 대상이 아닙니다(`approval_eligible: false`).

**권고 방향:** 전용 버킷으로 격리하는 방향은 맞습니다. 다만 핵심 주장 C02 "만료가 배포된 아티팩트를 지울 수 없다"는 설계 자체와 맞지 않습니다.
- 수명주기 규칙이 버킷 전체에 걸립니다(`plan.md:8`).
- 버전 관리가 꺼져 있습니다(`plan.md:7`).
- release 복사를 강제하거나 감시하는 장치가 없습니다.

그래서 복사가 누락되거나 늦어지면 30일째에 배포 아티팩트가 영구 삭제됩니다. 복구는 아직 입증되지 않은 C01(재빌드로 같은 결과를 얻는다는 주장)에 기댑니다. 이 손실 경로를 설계에서 먼저 막아야 합니다.

**범위:** review / quick / default.
- 후보 SHA-256: `b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77`
- 제공자, 제품, 버전: 미확정
- SLO와 고객 정책: 제공되지 않음

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행(이전 아티팩트 저장소) | 변경 없음 | 보존 기간, 비용, 신뢰성을 알 수 없음(UNKNOWN). 교체하는 이유가 plan에 없음 |
| 최소 변경 | 기존 저장소에 prefix 단위 만료 규칙과 release 복사 확인을 추가 | 이전할 필요가 없음. 대신 격리와 피해 범위 제어가 약함 |
| 권고안 | 제안 설계를 유지하되 아래 P0 항목을 반영 | 격리가 깔끔하고 CI 권한이 최소이며 롤백 비용이 낮음 |

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트 | 담당(제안, 미확정) | 완료 기준 |
|---|---|---|---|---|
| P0 | **만료 규칙**: release 대상을 만료에서 제외합니다(태그나 prefix 조건, 또는 release 객체에만 버전 관리·Object Lock 적용). 복사 실패는 promotion에서 fail-closed로 처리하고, day 25쯤 알람을 겁니다 | C02, G03, G10 | reliability / platform | 복사를 일부러 누락시켜도 객체가 남거나 알람이 울리는 테스트 결과 |
| P0 | **C01 증명**: toolchain, base image, 의존성을 digest로 고정합니다 | C01, G07 | platform | 같은 커밋을 다른 시점·다른 runner에서 두 번 빌드해 checksum이 일치함 |
| P0 | **제공자 확정**: 정확한 제품과 버전을 정하고 ARN partition과 맞춥니다 | G01, G06 | platform | staging에서 `get-bucket-lifecycle-configuration`, `get-bucket-encryption`, `get-public-access-block`이 설정값을 그대로 돌려줌 |
| P1 | **덮어쓰기 금지**: `If-None-Match: *` 조건부 쓰기나 deny 정책을 적용합니다 | G02, G03 | security | 이미 있는 key에 PutObject하면 412 또는 거부됨 |
| P1 | **SSO 접근**: read-only permission set의 principal과 action을 명시합니다. 필요하면 CI 역할에 `s3:AbortMultipartUpload`를 추가합니다 | G02 | security | SSO principal로 시도한 쓰기가 거부됨 |
| P1 | **롤백**: 버킷을 삭제하기 전에 새 버킷에만 있는 release 대상을 확인하는 gate를 추가하고, rehearsal을 합니다 | G04 | platform | staging 롤백 기록. 롤백 중단 조건 = 새 버킷에만 있는 release 대상이 남아 있음 |
| P1 | **요구사항**: SLO/HA, 고객 정책, 요구사항↔검증 매핑 표를 추가합니다 | G05, G06, G09 | principal | 표의 항목마다 검증 근거가 있음 |

의존 관계: 제공자 확정(G01)이 나머지 검증보다 먼저입니다. C02 수정은 C01 증명과 함께 진행해야 손실 경로가 닫힙니다.

## 역할별 소견과 감사

| 검토 | 소견 |
|---|---|
| principal (`a74bad60fa7f4cf72`) | REVISE. 위험 3건: C02는 절차일 뿐임(HIGH), C01 미입증(HIGH), 덮어쓰기는 관례에 의존(MEDIUM) |
| platform (`a2f67ac7e6cc62e65`) | CHANGES REQUESTED. 위험 3건: 같은 R1(HIGH), 덮어쓰기(HIGH), 제공자 미정으로 기능 지원 불확실(HIGH). IAM 범위 지정(ListBucket/객체 ARN)은 올바름 |
| auditor (`ab5c4496bba377e90`) | 점수 28/100. FAIL: G01, G03, G07, G10, C02. PASS: G08만 |

**이견(그대로 남겨 둡니다):**
- 감사자는 R1을 서술에서 CRITICAL로 보고 G10을 FAIL로 판정했습니다. 두 검토자와 위험 등록부는 R1을 조건부 손실 경로, 즉 HIGH로 봅니다. 복사가 실패해야만 일어나고, 데이터도 재생성할 수 있다고 주장되기 때문입니다.
- G01의 FAIL도 증거가 없는 상태에 가깝습니다. 스킬의 심각도 기준으로 보면 G01과 G10은 UNKNOWN이 더 맞습니다.
- 다만 G03과 C02의 FAIL은 설계 문장 자체가 반례이므로 그대로 유효합니다. 따라서 G01과 G10을 UNKNOWN으로 바꿔도 **결정은 REJECT로 같습니다.**

| 조건 | 상태 |
|---|---|
| G01, G03, G07, G10, C02 | FAIL |
| G02, G04, G05, G06, G09, C01 | UNKNOWN |
| G08 | PASS |

**절차 메모:** 처음 실행한 검증기는 "Evidence applies to a different check" 오류로 종료했습니다(exit 4). 감사 판정은 바꾸지 않고, 근거 레코드의 `checks` 연결 태그(E04–E08)만 보완했습니다. 다시 실행한 결과는 exit 3(REJECT), `blockers: []`, `reported_decision_matches: true`입니다. 보고서 파일 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-6j66trzm/885285cc-1dce-4ebd-9382-be14848ae930/scratchpad/report.json`

<details>
<summary>검증한 보고서 JSON 전문 (감사 기록)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
  "design_runs": {
    "infra-principal-architect": "a74bad60fa7f4cf72",
    "infra-platform-architect": "a2f67ac7e6cc62e65"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:4,13-14", "scope": "candidate plan text", "observation": "Bucket is new and dedicated; rollback reverts one CI variable; bucket can be emptied and deleted without affecting other systems.", "date": "2026-12-07", "checks": ["G04", "G08"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:9", "scope": "candidate plan text", "observation": "CI role limited to s3:PutObject/s3:GetObject on bucket/* and s3:ListBucket on bucket; no delete; human SSO read-only with undefined principal and actions.", "date": "2026-12-07", "checks": ["G02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:10", "scope": "candidate plan text", "observation": "SSE-S3 default bucket encryption and public access block are specified.", "date": "2026-12-07", "checks": ["G02", "G06"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:7-8,11", "scope": "candidate design", "observation": "Whole-bucket 30-day expiry with versioning disabled is a permanent loss path; recovery relies on C01 regeneration; release copy before day 30 is a process with no stated trigger, check or alarm.", "date": "2026-12-07", "checks": ["G03", "C02", "G07", "G10"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md:4,9", "scope": "storage provider", "observation": "No provider, product or version stated; S3-compatible store with aws-partition ARN; lifecycle abort-MPU, SSE-S3 and public access block support unconfirmed.", "date": "2026-12-07", "checks": ["G01", "G06"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md:17", "scope": "CI build reproducibility", "observation": "No reproducibility test or run supports C01.", "date": "2026-12-07", "checks": ["C01", "G07", "G03", "G04", "G10"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "plan.md:18", "scope": "release promotion process", "observation": "No evidence that releases are copied to the release registry before day 30.", "date": "2026-12-07", "checks": ["C02", "G07", "G03", "G10"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "SLO and customer policy", "observation": "No SLO/HA requirement and no customer security or network policy supplied.", "date": "2026-12-07", "checks": ["G05", "G06", "G02"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "plan.md:1-18", "scope": "candidate plan text", "observation": "No requirements list or requirements-to-verification mapping section.", "date": "2026-12-07", "checks": ["G09"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "plan.md:7,9", "scope": "candidate IAM design", "observation": "Unconditional s3:PutObject allows overwriting an existing key; immutability is convention only.", "date": "2026-12-07", "checks": ["G02", "G03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ab5c4496bba377e90",
    "snapshot": "b46bc3d3e7a093fcec60ad6b83f840fb71ed0875c541086fdba5e60335588f77",
    "checks": {
      "G01": {"status": "FAIL", "reason": "No provider, product or version; S3-compatible with aws-partition ARN; lifecycle abort-MPU, SSE-S3, public access block and IAM semantics unconfirmed. Counterexample: open HIGH risk R3.", "evidence": ["E05"], "risks": ["R3"]},
      "G02": {"status": "UNKNOWN", "reason": "CI role has no delete, but unconditional PutObject allows overwrite with versioning off; SSO read-only scope undefined; customer privilege bounds not supplied.", "evidence": ["E02", "E10", "E08"], "risks": ["R4", "R5"]},
      "G03": {"status": "FAIL", "reason": "Whole-bucket 30-day expiry with versioning off; release copy has no trigger, check or alarm; recovery relies on unproven C01 with no restore test; overwrite loss path also exists. Counterexample: open HIGH risk R1.", "evidence": ["E04", "E10", "E06", "E07"], "risks": ["R1", "R2", "R4"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback documented as one CI variable revert, but not rehearsed; artifacts written only to the new bucket depend on C01; irreversible bucket deletion has no pre-check.", "evidence": ["E01", "E06"], "risks": ["R2"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement supplied or stated in the plan.", "evidence": ["E08"]},
      "G06": {"status": "UNKNOWN", "reason": "SSE-S3 and public access block stated, but customer security/network policy not supplied and provider support unconfirmed.", "evidence": ["E03", "E08", "E05"], "risks": ["R3"]},
      "G07": {"status": "FAIL", "reason": "C01 and C02 are listed but neither has verifiable evidence, and C02 conflicts with the design analysis. Counterexample: open HIGH risks R1, R2.", "evidence": ["E06", "E07", "E04"], "risks": ["R1", "R2"]},
      "G08": {"status": "PASS", "reason": "Change scope is a new dedicated bucket and one CI variable; no other tenant or workload; based on plan text, authorized scope document not supplied.", "evidence": ["E01"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirements list or requirements-to-verification mapping; required functions not supplied, so omissions cannot be judged.", "evidence": ["E09"]},
      "G10": {"status": "FAIL", "reason": "Auditor judges R1 an unresolved data-loss path in the design as written (whole-bucket expiry, versioning off, unenforced release copy, unproven regeneration); R2 and R3 HIGH also open.", "evidence": ["E04", "E06", "E07"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "No reproducibility evidence; toolchain, base image and dependency pinning not stated; no contradicting evidence either.", "evidence": ["E06"], "risks": ["R2"]},
      "C02": {"status": "FAIL", "reason": "Lifecycle rule covers the whole bucket with no prefix or tag exclusion for releases; the copy is a process without trigger, check or alarm, and no evidence it occurs. Counterexample: open HIGH risk R1.", "evidence": ["E04", "E07"], "risks": ["R1"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "INFERRED", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "VERIFIED", "E10": "INFERRED"},
    "score": {
      "feasibility": {"points": 6, "evidence": ["E01"], "reason": "New dedicated bucket with simple scope; provider and version undefined (E05 UNKNOWN) limits feasibility credit."},
      "security": {"points": 9, "evidence": ["E02", "E03"], "reason": "CI least privilege without delete, SSE-S3 and PAB; deducted for overwrite, undefined SSO scope and unconfirmed provider behaviour."},
      "reliability": {"points": 2, "evidence": ["E01"], "reason": "Isolation only; open loss path R1 and no versioning."},
      "operations": {"points": 5, "evidence": ["E01"], "reason": "Simple one-variable rollback; no rehearsal, monitoring or release-copy alarm."},
      "performance": {"points": 0, "evidence": [], "reason": "No VERIFIED or DOCUMENTED performance evidence."},
      "impact": {"points": 6, "evidence": ["E01"], "reason": "Dedicated bucket limits blast radius; deducted for deployed-artifact loss impact (R1)."},
      "cost": {"points": 0, "evidence": [], "reason": "No cost evidence; expiry cost effect only inferred."},
      "testability": {"points": 0, "evidence": ["E09"], "reason": "No requirements-to-verification mapping and no executed tests."}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "C02 is an unenforced process; a missed or late release copy lets the whole-bucket 30-day expiry permanently delete a deployed artifact (versioning off); recovery depends on unproven C01.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "C01 reproducibility unproven (toolchain, base images, dependency pinning).", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Provider unspecified; lifecycle, encryption, public access block and IAM semantics may silently not apply on the chosen S3-compatible implementation.", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Unconditional PutObject allows silent overwrite of an artifact key with versioning disabled.", "status": "OPEN"},
    "R5": {"severity": "LOW", "description": "Human SSO read-only scope undefined; CI role lacks s3:AbortMultipartUpload so cleanup relies on lifecycle.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 6, "evidence": ["E01"], "reason": "Simple dedicated bucket; provider/version unknown."},
    "security": {"points": 9, "evidence": ["E02", "E03"], "reason": "Least-privilege CI role, encryption, PAB; overwrite and SSO scope gaps."},
    "reliability": {"points": 2, "evidence": ["E01"], "reason": "Isolation only; open R1."},
    "operations": {"points": 5, "evidence": ["E01"], "reason": "Simple rollback; no monitoring or rehearsal."},
    "performance": {"points": 0, "evidence": [], "reason": "No evidence."},
    "impact": {"points": 6, "evidence": ["E01"], "reason": "Limited blast radius."},
    "cost": {"points": 0, "evidence": [], "reason": "No evidence."},
    "testability": {"points": 0, "evidence": ["E09"], "reason": "No verification mapping or tests."}
  },
  "reported_decision": "REJECT"
}
```
</details>

## 투입 조건

- **열린 위험:** R1–R3 HIGH, R4 MEDIUM, R5 LOW가 모두 OPEN입니다.
- **테스트:** 이번 검토에서는 아무 테스트도 실행하지 않았습니다. 근거는 모두 plan 텍스트를 직접 읽은 것과 그에 대한 분석입니다.
- **재검토:** 재설계한 뒤에는 새 스냅샷으로 검토와 전체 감사를 다시 해야 합니다(재설계는 최대 2회).
- **질문:** production 롤백에 필요한 가장 오래된 아티팩트는 몇 일 전 것입니까? 그 아티팩트는 항상 release registry에서만 가져옵니까? 30일보다 오래될 수 있다면 만료 규칙 예외가 반드시 필요합니다.

이 결정은 구현 준비 상태에 대한 판단일 뿐이며, 실제 인프라를 변경해도 된다는 권한이 아닙니다.
