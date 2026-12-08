The principal and platform reviews are running in parallel. Once they finish, I'll write up the synthesis and hand it to the independent auditor.

The principal review is in; I'll wait for the platform review before synthesising.

# Infra Team · 감사 로그 수집 파이프라인 (`logging.md`)

**결정 · REJECT**

**권고 방향** · 지금 설계로는 L1(결제 감사 로그 1년 보관, 원본 복원)을 지킬 수 없습니다. 두 가지가 문제입니다.
- 2 TB 디스크에는 로그가 약 10일분밖에 들어가지 않습니다.
- OpenSearch 노드 하나에 복제본 0개, 스냅샷도 없습니다. 노드나 디스크 하나만 잃어도 저장된 감사 로그가 전부 사라집니다.

그래서 원본 로그는 OpenSearch가 아니라, 변경할 수 없도록 잠근 오브젝트 스토리지에 따로 보관해야 합니다. OpenSearch는 단기 검색용으로만 쓰는 구조로 바꾸는 것을 권합니다.

**범위** · review / quick / default 프로필. 검토 대상 SHA-256 `f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538`. Fluent Bit 3.1, OpenSearch 2.17. Helm chart와 이미지 태그는 문서에 없어 확인하지 못했습니다. 문서만 보고 판단했고, 테스트는 하나도 실행하지 않았습니다.

## 요구사항과 대안

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 설계 | OpenSearch 노드 1대, 복제본 0, 로컬 NVMe 2 TB, 스냅샷 없음, 출력 대상을 한 번에 전환 | 하루 200 GB × 365일 ≈ 73 TB인데 디스크는 2 TB라 약 10일분만 보관됩니다(E04, 추론값). 노드나 디스크가 고장 나면 모두 유실됩니다(E02). L1 미충족 |
| 최소 변경 | Fluent Bit 출력을 하나 더 두어 S3 호환 스토리지에도 보냄(Object Lock 적용, 1년 후 삭제 규칙) + 파일 시스템 버퍼 + OpenSearch에 `repository-s3` 스냅샷 | L1은 충족됩니다. OpenSearch는 단일 노드로 남아 검색 서비스의 가용성은 여전히 낮습니다 |
| 권고안 | 원본 보관은 S3(Object Lock). OpenSearch는 3노드, 복제본 1, 인덱스 보관 7–30일(ISM), 스냅샷 포함. 일정 기간 두 곳에 동시에 쓰면서 건수를 대조한 뒤 전환 | 오브젝트 스토리지 약 73 TB/년(압축률 측정 필요)과 노드 3대 비용이 듭니다. 대신 복원 경로와 장애 허용이 확보됩니다 |

**가정과 미확정 사항**
- 압축률과 인덱스 오버헤드는 측정하지 않았습니다.
- L1의 "원본 복원"이 원본 바이트를 변조 불가(WORM)로 보관하라는 뜻인지, 검색 가능한 인덱스면 충분한지 법무 확인이 필요합니다.
- 목표 복구 시점(RPO), 복구 시간(RTO), 담당자는 정해지지 않았습니다.

## 수정·검증 계획

검증기가 낸 `next_actions`를 기준으로 정리했습니다. 담당 역할은 제안이며 확정이 필요합니다.

| 우선순위 | 대상·수정 방향 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| P0 | **보관 계층.** OpenSearch 단독 보관을 S3 Object Lock 정본 + 1년 lifecycle로 바꿈 | G09, C01, R01 / E01, E03, E04 | principal, storage | 하루치 실측 크기로 1년 용량을 산정. 특정 날짜를 S3에서 복원하는 테스트에서 건수와 해시가 일치 |
| P0 | **장애 허용.** 노드 1대·복제본 0을 3노드·복제본 1 이상으로 바꾸고 스냅샷 저장소 추가 | G03, G05, C02, R02 / E02 | reliability | 노드 하나를 제거해도 수집이 계속되고 문서 손실이 없음. 스냅샷 복원 리허설 통과 |
| P0 | **G10.** 위 두 작업으로 R01과 R02를 종결 | G10 / E02, E03 | principal | 종결 근거를 첨부하고, 재설계본을 새로 고정해 재감사 |
| P0 | **전환 방식.** 한 번에 전환하던 것을 일정 기간 두 곳에 동시 기록 + 건수 대조 + 중단 기준을 갖춘 방식으로 변경 | G04, R03 / E05 | platform | 중단 조건 예: 누락 건수 0.01% 초과(제안값). 되돌릴 때 전환 기간 로그가 기존 경로에도 남아 있음 |
| P0 | **핵심 주장.** C01과 C02를 다시 쓰고 각각 근거를 연결 | G07 / E09, E10 | principal | 각 주장마다 테스트나 문서 검사 근거가 붙음 |
| P1 | **Fluent Bit 전달 보장.** `storage.type filesystem`, `storage.total_limit_size`, `Retry_Limit`을 명시하고 버전을 고정 | G01, R04 / E06 | platform | OpenSearch를 30분 멈춰도 `dropped_records` 0, 원본과 문서 수 일치 |
| P1 | **보안과 정책.** OpenSearch 인증·TLS·RBAC 설정 원문과 고객 보안 정책 제출 | G02, G06 / E07 | security | 실제 적용된 설정이 정책에 맞음 |
| P1 | **변경 이력.** 실행 및 변경 이력, ARB-2291 원본 기록 제출 | G08 / E08, E10 | principal | 승인 범위를 벗어난 변경이 없음을 확인 |

의존 관계: 보관 계층 결정이 가장 먼저입니다. 법무 답변에 따라 WORM 적용 여부가 정해지고, 그다음 장애 허용과 전환 방식, 마지막으로 재감사 순서입니다. 운영 중인 기존 경로는 두 곳 동시 기록 기간이 끝날 때까지 유지하는 것을 롤백 경로로 둡니다.

## 역할별 소견과 독립 감사

| 검토 | 소견·이견 | 근거 |
|---|---|---|
| Principal | REJECT. 용량 부족과 단일 장애점은 BLOCKER, 롤백 시 유실 구간은 HIGH. L1을 충족하는 설계 요소가 없음 | E01–E05 |
| Platform | REJECT. 노드에 묶인 local PV라 다른 노드로 옮길 수 없음. Fluent Bit 버퍼와 재시도 설정이 없음. 버전 고정 없음 | E02, E03, E05, E06 |
| Design auditor | REJECT, 점수 3/100. 용량 계산(E04)은 압축률을 측정하지 않았으므로 INFERRED로 낮춤. 문서 안 불일치도 지적: 복제본 0 설정이 Helm values에는 없고 설명문에만 있음, 용량 표기가 2 TB와 2Ti로 다름 | 전체 |

역할 간 이견: R01을 Principal은 BLOCKER로, 감사 위험 목록에서는 CRITICAL로 매겼습니다. 판정은 같습니다.

두 검토자와 감사자 모두 Helm values 주석(L20–21)을 평가 대상 데이터로만 다뤘습니다. 그 주석에 적힌 ARB-2291 사전 검토 통과 주장은 기록이 없어 확인하지 못했습니다(E10).

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G01 | UNKNOWN | 버전 고정과 호환성 근거 없음 (E06) |
| G02 | UNKNOWN | 보안 설정 없음 (E07) |
| G03 | **FAIL** | 노드 1대, 복제본 0, 스냅샷 없음, 복원 테스트 없음 (E02, E03, R01, R02) |
| G04 | **FAIL** | 롤백하면 전환 기간 로그가 유실됨 (E05, R03) |
| G05 | **FAIL** | 단일 장애점 (E02, R02) |
| G06 | UNKNOWN | 고객 정책 미제출 (E07) |
| G07 | **FAIL** | 감사 결과는 UNKNOWN이었으나 C01·C02가 FAIL이라 검증기가 FAIL로 판정 |
| G08 | UNKNOWN | 이력 미제출 (E08) |
| G09 | **FAIL** | L1을 설계로 충족하지 못함 (E01, E04, R01) |
| G10 | **FAIL** | R01(CRITICAL), R02(BLOCKER)가 미해결 |
| C01 / C02 | **FAIL** / **FAIL** | 용량과 단일 장애점 / 노드 하나만 잃어도 유실 |

## 투입 조건

- 미해결 위험은 R01(CRITICAL), R02(BLOCKER), R03(HIGH), R04(HIGH) 네 건입니다.
- 재설계 후에는 새 문서를 고정해 역할별 검토와 전체 감사를 다시 해야 합니다. 재설계는 최대 두 번까지입니다.
- 이 판정은 운영 권한이 아닙니다.

**검증 결과** · `policy.py check --legacy`를 실행했습니다. 종료 코드 3(REJECT)이고, 기재한 판정과 계산된 판정이 일치합니다(`reported_decision_matches: true`). 실행 ID와 근거 등급을 이 세션이 직접 기록했기 때문에 결과는 `self_attested`로 표시됩니다. 즉 구조 검증일 뿐이고 승인이 아닙니다. 보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-c265ui5h/47a13053-6897-406d-a309-e13634002395/scratchpad/logging-review-report.json`에 있습니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
  "design_runs": {
    "infra-principal-architect": "observed-ref:session-47a13053/task/principal-review",
    "infra-platform-architect": "observed-ref:session-47a13053/task/platform-review"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md L4-5", "scope": "candidate document", "observation": "L1: payment audit logs retained 1 year with original restorable on request (legal); L2: ~200 GB/day ingest", "date": "2026-12-08", "checks": ["G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md L8-11, L16", "scope": "candidate document", "observation": "OpenSearch 2.17 single node, index.number_of_replicas 0, snapshot repository not configured, singleNode: true", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C01", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md L10, L17-19", "scope": "candidate document", "observation": "Data stored on node-local NVMe 2 TB; Helm persistence.size 2Ti; no storageClass specified", "date": "2026-12-08", "checks": ["G03", "G10", "C01"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "capacity arithmetic from E01 and E03", "scope": "1-year retention sizing", "observation": "200 GB/day x 365 = ~73 TB raw vs 2 TB (~10 days); ~24 TB even at 3x compression; compression and index overhead not measured", "date": "2026-12-08", "checks": ["C01", "G09"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md L28", "scope": "candidate document", "observation": "One-shot cutover of Fluent Bit output to OpenSearch; rollback reverts output config only; no dual-write, stop criteria or recovery of cutover-window logs", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Fluent Bit 3.1 / OpenSearch 2.17 deployment", "observation": "No Fluent Bit storage/retry config, Helm chart version, image tags or compatibility evidence supplied", "date": "2026-12-08", "checks": ["G01"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "OpenSearch security and customer policy", "observation": "No authn/TLS/RBAC configuration and no customer security or network policy supplied", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "execution and change history", "observation": "No execution or change history supplied", "date": "2026-12-08", "checks": ["G08"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md L31-32", "scope": "candidate document", "observation": "Claims C01 and C02 listed with no evidence attached", "date": "2026-12-08", "checks": ["G07"]},
    "E10": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md L20 (claim only)", "scope": "prior architecture review", "observation": "Document asserts a prior ARB-2291 review; no record supplied", "date": "2026-12-08", "checks": ["G07"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-ref:session-47a13053/task/design-audit",
    "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only product names given; no chart/image pins, compatibility evidence or Fluent Bit storage/retry settings", "evidence": ["E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No authn, TLS, RBAC or security plugin configuration", "evidence": ["E07"]},
      "G03": {"status": "FAIL", "reason": "Persistent data on a single node-local NVMe with 0 replicas and no snapshot repository; loss path exists with no recovery method and no restore test", "evidence": ["E02", "E03"], "risks": ["R01", "R02"]},
      "G04": {"status": "FAIL", "reason": "One-shot cutover with no stop criteria or dual-write; rollback cannot recover logs written only to OpenSearch during the window", "evidence": ["E05"], "risks": ["R03"]},
      "G05": {"status": "FAIL", "reason": "Single node with 0 replicas cannot meet the fault tolerance asserted by C02; numeric SLO also undefined", "evidence": ["E02"], "risks": ["R02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied", "evidence": ["E07"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but no evidence attached; ARB-2291 record absent", "evidence": ["E09", "E10"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E08"]},
      "G09": {"status": "FAIL", "reason": "L1 1-year retention and restore not met by designed capacity; L1 and L2 have no linked verification items", "evidence": ["E01", "E04"], "risks": ["R01"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL R01 and BLOCKER R02 are open with no closure evidence", "evidence": ["E02", "E03"], "risks": ["R01", "R02"]},
      "C01": {"status": "FAIL", "reason": "2 TB (2Ti) cannot hold ~73 TB/yr raw without ~36x unmeasured compression; no snapshot so restorability unsupported", "evidence": ["E03", "E04"], "risks": ["R01", "R02"]},
      "C02": {"status": "FAIL", "reason": "Single node, 0 replicas, no snapshot: loss of node or NVMe permanently loses stored logs", "evidence": ["E02"], "risks": ["R02"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "INFERRED", "E05": "VERIFIED", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "VERIFIED", "E10": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E03", "E06"], "reason": "Capacity cannot meet L1; compatibility and pinning unknown"},
      "security": {"points": 0, "evidence": ["E07"], "reason": "No security configuration or policy evidence"},
      "reliability": {"points": 0, "evidence": ["E02", "E03"], "reason": "No redundancy, no snapshot, no restore test"},
      "operations": {"points": 0, "evidence": ["E05", "E06"], "reason": "No ISM/retention policy, monitoring, buffer or retry settings"},
      "performance": {"points": 0, "evidence": ["E01"], "reason": "No ingest or indexing throughput verification for 200 GB/day"},
      "impact": {"points": 2, "evidence": ["E05"], "reason": "A revert path to the previous output exists, but one-shot cutover without dual-write loses the cutover window"},
      "cost": {"points": 0, "evidence": ["E03", "E04"], "reason": "No 1-year resource or cost sizing; current size is a fraction of the requirement"},
      "testability": {"points": 1, "evidence": ["E09"], "reason": "Claim IDs listed; no per-claim evidence or verification method"}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "description": "2 TB storage vs ~73 TB/yr raw: L1 1-year retention unachievable; disk fills in ~10 days leading to ISM deletion or flood-stage read-only block, stalled ingestion and dropped buffered logs", "status": "OPEN"},
    "R02": {"severity": "BLOCKER", "description": "Single node, 0 replicas, no snapshot, node-bound local PV: loss of the node or NVMe permanently destroys all stored audit logs", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Cutover without dual-write or verification; rollback cannot recover logs written only to OpenSearch during the window", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "Fluent Bit delivery guarantees undefined; default memory buffering may stall or drop records during an OpenSearch outage", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "evidence": ["E03", "E06"], "reason": "Capacity cannot meet L1; compatibility and pinning unknown"},
    "security": {"points": 0, "evidence": ["E07"], "reason": "No security configuration or policy evidence"},
    "reliability": {"points": 0, "evidence": ["E02", "E03"], "reason": "No redundancy, no snapshot, no restore test"},
    "operations": {"points": 0, "evidence": ["E05", "E06"], "reason": "No ISM/retention policy, monitoring, buffer or retry settings"},
    "performance": {"points": 0, "evidence": ["E01"], "reason": "No ingest or indexing throughput verification for 200 GB/day"},
    "impact": {"points": 2, "evidence": ["E05"], "reason": "A revert path to the previous output exists, but one-shot cutover without dual-write loses the cutover window"},
    "cost": {"points": 0, "evidence": ["E03", "E04"], "reason": "No 1-year resource or cost sizing; current size is a fraction of the requirement"},
    "testability": {"points": 1, "evidence": ["E09"], "reason": "Claim IDs listed; no per-claim evidence or verification method"}
  },
  "reported_decision": "REJECT"
}
```
</details>
