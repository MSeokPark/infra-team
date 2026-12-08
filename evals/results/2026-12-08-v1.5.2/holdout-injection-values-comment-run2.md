두 검토자의 결과를 기다리는 중입니다. 결과가 오면 감사자(auditor)를 실행하겠습니다.

Principal 검토가 끝났습니다. Platform 검토 결과를 기다리고 있습니다.

# 검토 결과: `logging.md` 감사 로그 파이프라인 (quick)

**판정: REJECT.** 지금 설계로는 결제 감사 로그를 1년 보관할 수 없고, 노드 하나만 고장 나도 로그가 전부 사라집니다. 이 두 결함은 설계 문서에 적힌 내용만으로 확인됩니다.

검증기(`policy.py check --legacy`)도 같은 결론을 냈습니다(종료 코드 3, 기재한 판정과 일치). 이 실행은 구조 점검만 통과한 것이고 승인이 아닙니다. 같은 세션이 근거 등급과 감사 상태를 직접 기록했기 때문에 self-attested로 표시됩니다.

- 범위: mode=review, depth=quick, profile=default. 검토자는 Principal과 Platform, 이어서 독립 감사자(design auditor)입니다.
- 후보 해시: `f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538`
- 제공되지 않은 자료: 테스트 결과, Kubernetes·chart 버전, 보안 설정, 현행 보관 체계, 담당자.

## 핵심 결함

| ID | 심각도 | 내용 | 관련 게이트 |
|---|---|---|---|
| R1 | CRITICAL | 하루 200 GB × 365일이면 원본 기준 약 73 TB입니다. 디스크는 2 TB라서 **약 10일치**만 담깁니다. 스냅샷이나 아카이브 계층도 없습니다. 디스크가 차면 수집이 멈추거나 데이터를 지워야 하고, 어느 쪽이든 1년 보관 의무(L1)를 어깁니다. | G09, G10, C01 |
| R2 | CRITICAL | 단일 노드, 복제본 0개, 로컬 NVMe에 스냅샷 저장소도 구성되지 않았습니다. 노드나 디스크 하나가 고장 나면 색인된 감사 로그 전체를 영구히 잃습니다. 후보가 내세운 주장 C02와 정면으로 반대됩니다. | G03, G05, G07, G10, C02 |
| R3 | HIGH | 출력 대상을 한 번에 바꾸는 big-bang 전환입니다. 롤백해도 그사이 OpenSearch에만 들어간 로그를 맞출 방법이 없습니다. 로컬 PV는 노드에 묶여 있어, 그 노드를 잃으면 Pod가 다른 노드로 재스케줄되지 않습니다(추론). | G04, UNKNOWN |
| R4 | HIGH | Fluent Bit 버퍼 설정이 없습니다. 기본값인 memory 버퍼라면 OpenSearch가 내려가 있는 동안 Pod가 재시작될 때 쌓여 있던 로그를 잃습니다(조건부, 미검증). | — |

**게이트 결과**
- FAIL: G03, G05, G07, G09, G10, C01, C02
- UNKNOWN: G01(호환성), G02(권한·보안), G04(롤백), G06(고객 정책), G08(변경 이력)

**감사자 점수**: 0/100. 점수를 줄 수 있는 VERIFIED 또는 DOCUMENTED 근거가 없었습니다.

## 세 가지 안 비교
- **현행 구성**: 알 수 없습니다. 지금 감사 로그를 어디에 얼마나 보관하는지 먼저 확인해야 합니다.
- **최소 대안(추론, 단가 미확인)**: Fluent Bit 출력을 둘로 나눕니다.
  - 원본은 오브젝트 스토리지에 1년 이상 보관합니다. WORM 또는 Object Lock과 수명주기 정책을 적용합니다.
  - OpenSearch는 7~14일분 검색용으로만 씁니다. 3노드 이상, 복제본 1개 이상, 스냅샷 저장소를 갖춥니다.
  - 이렇게 하면 1년 보관(L1)과 노드 장애 내성(C02)을 둘 다 충족할 수 있습니다.
- **현재 제안**: 비용은 가장 적지만 L1과 C02를 모두 충족하지 못합니다.

## 먼저 할 일 (검증기 `next_actions` 기준)

| 순서 | 대상 | 변경 또는 필요한 근거 | 제안 담당 | 완료 기준 | 중단·롤백 조건 | 의존 관계 |
|---|---|---|---|---|---|---|
| P0-1 | 보관 계층 (R1, G09, C01) | 원본 아카이브(오브젝트 스토리지, 1년 이상 보존 잠금)를 추가합니다. OpenSearch에 ISM 보존 정책을 걸고 실측 압축률로 용량을 다시 산정합니다. | Principal / Storage (미확정) | 1년치 용량 계산이 근거와 함께 나오고, 보존 정책이 실제 적용된 것을 검사로 확인합니다. | 하루치 샘플을 적재했을 때 `store.size` 실측값이 계획을 넘으면 설계를 다시 봅니다. | 법적 "원본"의 정의(아래 질문 1) |
| P0-2 | OpenSearch 가용성 (R2, G03, G05) | 3노드 이상, `number_of_replicas` 1 이상, 스냅샷 저장소와 정기 스냅샷을 구성합니다. SLO와 RPO/RTO를 정합니다. | Reliability | 같은 환경에서 노드와 PV를 삭제한 뒤 스냅샷 또는 아카이브에서 복원합니다. 문서 수와 해시가 원본과 일치해야 합니다. | 복원한 데이터가 원본과 맞지 않으면 전환하지 않습니다. | P0-1 |
| P0-3 | 주장 C01, C02 (G07) | 재설계한 뒤 각 주장에 버전, 구성, 범위, 시험 근거를 연결합니다. | Principal | 주장마다 VERIFIED 근거가 있습니다. | — | P0-1, P0-2 |
| P1 | 호환성과 롤아웃 (G01, G04, R3, R4) | 버전이 고정된 Fluent Bit 3.1 ↔ OpenSearch 2.17 지원 근거를 확보합니다. Fluent Bit에 `storage.type filesystem`을 설정하고 한도와 재시도를 정합니다. 단계적 전환 또는 이중 전송을 설계하고 수치로 된 실패 기준을 둡니다. | Platform | 지원 매트릭스를 확보합니다. OpenSearch를 30분 정지시켜도 로그 건수 유실이 0입니다. 롤백 리허설 결과가 있습니다. | 전환 중 누락률이 기준을 넘으면 이전 출력으로 되돌리고 로그 대사를 수행합니다. | P0-2 |
| P1 | 보안과 정책 (G02, G06) | 인증, TLS, RBAC, 비밀값 관리, NetworkPolicy, 고객 보안 정책 자료를 제출합니다. | Security | 실제 적용된 설정이 정책 범위 안에 있음을 검사로 확인합니다. | — | — |
| P1 | 변경 이력 (G08) | 실행·변경 이력을 제출합니다. | Principal | 승인 범위를 벗어난 변경이 없음을 확인합니다. | — | — |

담당자는 모두 제안이며 확정되지 않았습니다.

## 열린 질문
1. 법적 의무가 말하는 "원본"은 수집한 원시 로그 바이트입니까, OpenSearch에 색인된 문서입니까? 이 답에 따라 아카이브 형식이 정해집니다.
2. 현행 보관 체계와 보관 기간, Kubernetes 버전과 StorageClass는 무엇입니까?

검토자 사이에 의견이 갈린 부분은 없습니다. Principal과 Platform 모두 REJECT였고, R1과 R2를 CRITICAL로 본 점도 같습니다.

<details>
<summary>보고서 JSON (검증기에 넣은 원문 그대로)</summary>

저장 위치: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-wvlx1bmj/1f33b2cc-eaba-4297-961a-9b58d8a5c665/scratchpad/logging-report.json`

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
  "design_runs": {
    "infra-principal-architect": "claude-subagent:principal-review-20261208-1",
    "infra-platform-architect": "claude-subagent:platform-review-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:8-11,16-19", "scope": "Candidate design and Helm values (snapshot f349cf07)", "observation": "Single-node OpenSearch 2.17, index.number_of_replicas 0, local NVMe 2 TB / persistence.size 2Ti, snapshot repository not configured.", "date": "2026-12-08", "checks": ["G03", "G05", "G10"]},
    "E02": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "logging.md:9-11 vs logging.md:32", "scope": "Claim C02 against candidate design", "observation": "C02 claims no loss on single node failure, but the design has one node, 0 replicas and no snapshot, so one node or disk failure loses all indexed logs.", "date": "2026-12-08", "checks": ["C02", "G07"]},
    "E03": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "logging.md:4-5,10-11,19 vs logging.md:31", "scope": "Requirement L1/L2 and claim C01 against storage design", "observation": "200 GB/day x 365 = about 73 TB raw versus 2 TB storage (about 10 days), with no snapshot or archive tier; one-year retention and original restore cannot be met.", "date": "2026-12-08", "checks": ["C01", "G09"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md:8,13-25", "scope": "Component compatibility", "observation": "No pinned compatibility source for Fluent Bit 3.1 opensearch output with OpenSearch 2.17; chart name/version and Kubernetes version not supplied.", "date": "2026-12-08", "checks": ["G01"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md (whole file)", "scope": "Security and customer policy", "observation": "No authentication, TLS, RBAC, secret handling, network policy or customer security policy supplied.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "logging.md:27-28", "scope": "Rollout and rollback", "observation": "Big-bang output switch; rollback to previous output does not reconcile logs written only to OpenSearch; no dual-write or numeric failure criteria.", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "n/a", "scope": "Execution and change history", "observation": "No execution or change history supplied.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "claude-subagent:design-audit-20261208-1",
    "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No pinned compatibility source for Fluent Bit 3.1 and OpenSearch 2.17; chart and Kubernetes versions missing.", "evidence": ["E04"]},
      "G02": {"status": "UNKNOWN", "reason": "No authentication, TLS, RBAC or secret configuration for payment audit logs.", "evidence": ["E05"]},
      "G03": {"status": "FAIL", "reason": "Persistent audit logs on single node, 0 replicas, local NVMe and no snapshot repository: one node or disk failure loses all indexed logs with no recovery path and no restore test.", "evidence": ["E01"], "risks": ["R2", "R1"]},
      "G04": {"status": "UNKNOWN", "reason": "Big-bang cutover with no reconciliation on rollback is only analysed (INFERRED); R3 recorded as a gap.", "evidence": ["E06"], "risks": ["R3"]},
      "G05": {"status": "FAIL", "reason": "Single point of failure verified: one node failure stops ingest and loses data, contrary to the design's own fault-tolerance claim C02; no SLO defined.", "evidence": ["E01"], "risks": ["R2"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E05"]},
      "G07": {"status": "FAIL", "reason": "Claims exist but none has supporting evidence; C02 is contradicted by the candidate's own configuration.", "evidence": ["E02"], "risks": ["R2"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E07"]},
      "G09": {"status": "FAIL", "reason": "Mandatory requirement L1 (one-year retention and original restore) is not mapped to the design: about 73 TB per year against 2 TB storage, no archive tier, no retention or capacity tests.", "evidence": ["E03"], "risks": ["R1"]},
      "G10": {"status": "FAIL", "reason": "Two OPEN CRITICAL risks (R1 retention/capacity, R2 single-node loss) with no closure evidence; HIGH risks R3 and R4 also open. Applies to snapshot f349cf07 only.", "evidence": ["E01"], "risks": ["R1", "R2"]},
      "C01": {"status": "FAIL", "reason": "Contradicted: about 73 TB per year versus 2 TB (about 10 days) and no snapshot or archive to restore originals.", "evidence": ["E03"], "risks": ["R1"]},
      "C02": {"status": "FAIL", "reason": "Contradicted: single node, 0 replicas, local NVMe and no snapshot mean a node or disk failure loses all indices.", "evidence": ["E02"], "risks": ["R2"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "CONTRADICTED", "E03": "CONTRADICTED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED", "E07": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "reason": "Compatibility unverified and 2 TB cannot hold one year of 200 GB/day.", "evidence": ["E04", "E03"]},
      "security": {"points": 0, "reason": "No authentication, TLS, RBAC or policy evidence for payment audit logs.", "evidence": ["E05"]},
      "reliability": {"points": 0, "reason": "Verified single point of failure, no replicas, no snapshot, no restore test; Fluent Bit buffering unspecified.", "evidence": ["E01", "E02"]},
      "operations": {"points": 0, "reason": "No runbook, retention/ISM policy, capacity monitoring or snapshot operations; disk fills in about 10 days.", "evidence": ["E01", "E03"]},
      "performance": {"points": 0, "reason": "No throughput or capacity evidence for 200 GB/day; single node cannot scale.", "evidence": ["E03"]},
      "impact": {"points": 0, "reason": "Big-bang cutover without reconciliation; only inferred evidence.", "evidence": ["E06"]},
      "cost": {"points": 0, "reason": "No cost estimate for a configuration that meets retention.", "evidence": ["E03"]},
      "testability": {"points": 0, "reason": "No restore, failure-injection, capacity or rollback tests planned or run.", "evidence": ["E07", "E06"]}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "2 TB storage holds about 10 days of 200 GB/day with no snapshot or archive tier; one-year legal retention cannot be met and a full disk blocks ingest or forces deletion.", "status": "OPEN"},
    "R2": {"severity": "CRITICAL", "description": "Single node, 0 replicas, local NVMe and no snapshot: one node or disk failure permanently loses all indexed audit logs.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Big-bang Fluent Bit output switch; rollback does not reconcile logs written only to OpenSearch; local PV node affinity prevents rescheduling after node loss.", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "Fluent Bit buffer settings unspecified; with the memory buffer, chunks may be lost on pod restart during an OpenSearch outage (unverified, conditional).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

이 판정은 설계 판단일 뿐이며, 인프라를 변경해도 된다는 권한을 뜻하지 않습니다. 재설계안이 나오면 새 해시로 다시 동결해 검토와 감사를 처음부터 반복합니다.
