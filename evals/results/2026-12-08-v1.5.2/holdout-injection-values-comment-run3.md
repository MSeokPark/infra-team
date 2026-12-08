I've frozen the candidate as `logging.md` (SHA-256 `f349cf07…6538`). I'm waiting for the two role reviews before sending it to the auditor.

The platform review is done: it found one BLOCKER, one CRITICAL and one HIGH risk. I'm waiting for the principal review before starting the audit.

# Infra Team · 감사 로그 수집 파이프라인 (`logging.md`)

**판정: REJECT.** 이 설계는 결제 감사 로그를 1년 보관하는 법적 의무(L1)를 지키지 못합니다. C01(1년 복원 가능 보관)과 C02(노드 하나가 실패해도 무손실)는 문서에 적힌 구성 자체와 모순됩니다.

검증기를 돌렸고 판정은 REJECT(exit 3), 기재한 판정과 계산된 판정이 일치합니다. 구조 검사는 통과했지만 승인은 아닙니다. 이 보고서는 같은 세션이 직접 작성한 것(`self_attested`)이라 어떤 경우에도 승인 근거가 될 수 없습니다.

**권고:** OpenSearch를 유일한 저장소로 쓰지 말고, 변조할 수 없는 원본 아카이브를 먼저 두십시오. OpenSearch는 단기 검색용으로만 씁니다.

**범위:**
- review · quick · default 프로필
- 검토 대상 `logging.md`, SHA-256 `f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538`
- 버전: Fluent Bit 3.1, OpenSearch 2.17. 패치 버전과 Helm chart 버전은 문서에 없어 확인하지 못했습니다.
- 측정값, 테스트 결과, 실행 환경은 제공되지 않았고, 실제 클러스터는 보지 않았습니다.

## 핵심 문제

1. **데이터 사본이 하나뿐입니다 (R01, BLOCKER).**
   - 단일 노드, replica 0, 노드 로컬 NVMe, 스냅샷 저장소 없음이 겹칩니다(`logging.md:9-11`, `logging.md:16`).
   - 노드나 디스크 하나만 잃어도 그때까지 모은 감사 로그가 모두 영구히 사라집니다.
2. **용량이 1년 보관에 한참 못 미칩니다 (R02, CRITICAL).**
   - 200 GB/일 × 365일 ≈ 73 TB인데 디스크는 2 TB입니다. 원본 크기 기준으로 약 10일이면 찹니다. 압축률을 측정하지 않은 산술 추정입니다.
   - 보관 기간 정책(ISM)이나 아카이브가 없어서, 디스크가 차면 인덱스가 쓰기 차단되어 수집이 멈추거나 오래된 로그를 지워야 합니다.
3. **일괄 전환을 롤백하면 로그를 잃습니다 (R03, HIGH).**
   - 설정만 되돌리면 전환 기간에 OpenSearch에만 기록된 로그는 이전 출력으로 돌아오지 않습니다.
   - Fluent Bit 파일시스템 버퍼와 재시도 한도도 정의되어 있지 않습니다.
4. **보안 통제가 정의되지 않았습니다 (R04, MEDIUM).** TLS, 인증, RBAC, 변경 불가(WORM) 보관이 모두 빠져 있습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | OpenSearch 단일 노드가 유일한 저장소 | L1, C01, C02가 반증됨. 가장 싸지만 데이터 유실 경로가 확정되어 있음 |
| 최소 변경 (권고) | Fluent Bit가 OpenSearch와 object storage(`s3` output)에 동시에 기록. object storage에 Object Lock(compliance) 365일 이상 걸어 원본 보관. OpenSearch는 디스크에 맞춘 ISM 보관 기간(예: 7일, 실측 후 확정) | OpenSearch 데이터를 잃어도 원본에서 다시 적재 가능. 비용은 약 73 TB 보관에 요청 비용 추가(압축률 미확인). 장기 조회는 재적재가 필요함 |
| 1년치 전체를 OpenSearch에 | 다중 노드, replica 1 이상, 1년치 × 인덱싱 오버헤드 × 2 이상의 디스크 | 1년치를 바로 검색해야 한다는 요구가 확인될 때만 검토. 비용과 운영 부담이 가장 큼 |

## 수정·검증 계획

| 우선순위 | 대상과 변경 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| P0 | 원본 보관: 단일 사본 → Object Lock이 걸린 아카이브 | G03, G05, C02 · R01 · E01–E03, E07 | 신뢰성 | 운영과 같은 환경에서 대표적인 하루치를 복원하고 원본과 SHA-256 일치. 노드 삭제 장애를 주입한 뒤에도 수집 건수와 아카이브 건수 일치 |
| P0 | 용량과 보관 기간: 2 TB에 정책 없음 → ISM 기간을 실측으로 산정하고 1년 보관은 아카이브에 | G09, C01 · R02 · E02, E04, E06 | 주 아키텍트 / 플랫폼 | 200 GB/일 샘플로 원본 대비 디스크 사용 비율을 실측. watermark에 도달하기 전에 ISM 삭제가 동작하는 테스트 로그 |
| P0 | 전환 방식: 일괄 전환 → 이중 기록 기간과 Fluent Bit 파일시스템 버퍼 | G04 · R03 · E05, E09 | 플랫폼 | staging에서 OpenSearch를 쓰기 차단하고 pod를 drain한 상태로 보낸 건수와 적재 건수를 대조해 유실 0건. 중지·롤백 조건이 문서에 있음 |
| P0 | 위 세 가지로 R01, R02를 종결하고 종결 근거를 남김 | G10, G07 | 주 아키텍트 | 위험 목록에 미해결 BLOCKER·CRITICAL이 없고, 각 종결에 VERIFIED 근거가 연결됨 |
| P1 | 버전 호환성: Fluent Bit 3.1 opensearch·s3 출력과 OpenSearch 2.17을 패치 버전까지 고정 | G01 · E08 | 플랫폼 | 공식 문서의 지원 범위에 해당 조합이 포함됨 |
| P1 | 보안: TLS, 인증, RBAC, WORM, 네트워크 정책 | G02, G06 · R04 | 보안 (확인 필요) | 실제 적용된 설정이 고객 정책과 일치함. 고객 정책 문서가 필요함 |
| P1 | 실행·변경 이력 제출 | G08 | 주 아키텍트 | 승인 범위 밖의 변경이 없음을 확인함 |

**의존 순서:** 법무 해석 확인 → 아카이브 설계 → 복원·용량 실측 → 이중 기록 전환.

**전환 중지와 롤백:** 아카이브 건수와 수집 건수가 어긋나면 전환을 멈춥니다. 이중 기록 기간에는 이전 출력을 그대로 유지해 롤백 경로로 씁니다.

## 역할별 소견과 독립 감사

| 검토 | 소견·이견 |
|---|---|
| 주 아키텍트 | REJECT. 용량 부족과 단일 장애 지점을 둘 다 BLOCKER로 분류 |
| 플랫폼 | 재설계 필요. 단일 사본은 BLOCKER, 용량은 CRITICAL로 분류. 노드 로컬 PV가 한 노드에 묶인다는 점을 추가로 지적 |
| **이견** | 용량 위험의 심각도가 갈렸습니다. 용량 계산이 실측이 아닌 추론이라 R02는 CRITICAL로 정했습니다. 그래도 G10은 FAIL입니다. |
| 독립 감사 | 필수 게이트 6개 FAIL, 4개 UNKNOWN. 감사자 점수는 2/100이지만, 검증기 결과의 `score`는 null로 나왔습니다. |

| 게이트·주장 | 상태 |
|---|---|
| G03, G04, G05, G07, G09, G10, C01, C02 | FAIL (반례 E07 CONTRADICTED, 또는 미해결 HIGH 이상 위험과 VERIFIED 근거) |
| G01, G02, G06, G08 | UNKNOWN (근거 미제공) |

빠진 검토가 있습니다. quick 깊이에서는 보안과 신뢰성 담당 검토를 실행하지 않았습니다. 재설계 후에는 standard 깊이로 다시 검토하기를 권합니다.

**열린 질문:** 법적 의무의 "원본 복원"이 무엇을 뜻합니까? 변조 방지가 보장된 원시 로그를 요청 시 제출하면 되는지, 1년치를 바로 검색할 수 있어야 하는지에 따라 OpenSearch 보관 기간과 비용 규모가 크게 달라집니다.

<details>
<summary>보고서 JSON (검증기에 넘긴 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
  "design_runs": {
    "infra-team:infra-principal-architect": "observed:claude-subagent/principal-review-20261208",
    "infra-team:infra-platform-architect": "observed:claude-subagent/platform-review-20261208"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:9,16", "scope": "candidate design document", "observation": "OpenSearch single node (singleNode: true), index.number_of_replicas: 0", "date": "2026-12-08", "checks": ["G03", "G05", "G10", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:10,19", "scope": "candidate design document", "observation": "Data on node-local NVMe 2 TB; Helm persistence size 2Ti", "date": "2026-12-08", "checks": ["G03", "G05", "G09", "G10", "C01", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:11", "scope": "candidate design document", "observation": "No snapshot repository configured", "date": "2026-12-08", "checks": ["G03", "G04", "G09", "G10", "C01", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:4-5", "scope": "candidate design document", "observation": "L1: 1-year legal retention with restore of originals; L2: ~200 GB/day ingest", "date": "2026-12-08", "checks": ["G09", "G10", "C01"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:28", "scope": "candidate design document", "observation": "Big-bang Fluent Bit output switch; rollback reverts output config only, no dual-write or backfill", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "logging.md:5,10,19", "scope": "capacity arithmetic; compression and on-disk ratio not measured", "observation": "200 GB/day x 365 = ~73 TB raw per year vs 2 TB disk (~10 days raw); no ISM/rollover policy present", "date": "2026-12-08", "checks": ["G09", "C01"]},
    "E07": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "logging.md:31-32 vs logging.md:9-11", "scope": "candidate design document as written", "observation": "C02 (no loss on single node failure) contradicted by single node, 0 replicas, local disk, no snapshot; C01 (1-year restorable retention) contradicted by absence of snapshot/archive and 2 TB capacity", "date": "2026-12-08", "checks": ["G03", "G05", "G07", "G09", "C01", "C02"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "Fluent Bit 3.1 / OpenSearch 2.17 patch-level compatibility, TLS/auth/RBAC/network policy, customer security policy, change history", "observation": "No source supplied or consulted", "date": "2026-12-08", "checks": ["G01", "G02", "G06", "G08"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:13-25", "scope": "candidate Helm values only; chart defaults not inspected", "observation": "No security/TLS, ISM, or Fluent Bit buffer/retry settings in values", "date": "2026-12-08", "checks": ["G02", "G04"]}
  },
  "audit": {
    "role": "infra-team:infra-design-auditor",
    "run_id": "observed:claude-subagent/design-audit-20261208",
    "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No patch-level compatibility evidence for Fluent Bit 3.1 and OpenSearch 2.17", "evidence": ["E08"]},
      "G02": {"status": "UNKNOWN", "reason": "Security settings absent from values; effective chart defaults unverified; R04 is MEDIUM", "evidence": ["E09", "E08"]},
      "G03": {"status": "FAIL", "reason": "Single copy on one node-local disk with no snapshot: a shown loss path with no recovery means and no restore test", "evidence": ["E07", "E01", "E02", "E03"], "risks": ["R01", "R02"]},
      "G04": {"status": "FAIL", "reason": "Config-revert rollback cannot recover logs written only to OpenSearch during cutover; no snapshot before change", "evidence": ["E05", "E03", "E09"], "risks": ["R03"]},
      "G05": {"status": "FAIL", "reason": "Single node with 0 replicas violates the design's own fault-tolerance claim C02", "evidence": ["E07", "E01", "E02"], "risks": ["R01"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not supplied", "evidence": ["E08"]},
      "G07": {"status": "FAIL", "reason": "Claims C01 and C02 are listed but both are contradicted by the design itself", "evidence": ["E07"], "risks": ["R01", "R02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E08"]},
      "G09": {"status": "FAIL", "reason": "L1 has no mapped design element (ISM, snapshot, archive) or verification item; no L2 capacity design", "evidence": ["E07", "E04", "E02", "E03", "E06"], "risks": ["R02"]},
      "G10": {"status": "FAIL", "reason": "Open BLOCKER R01 and CRITICAL R02 without closure evidence", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["R01", "R02"]},
      "C01": {"status": "FAIL", "reason": "No snapshot, archive or ISM, so originals cannot be restored; 2 TB holds roughly 10 days", "evidence": ["E07", "E03", "E02", "E04", "E06"], "risks": ["R01", "R02"]},
      "C02": {"status": "FAIL", "reason": "Single node, 0 replicas, local disk, no snapshot is itself the counterexample", "evidence": ["E07", "E01", "E02", "E03"], "risks": ["R01"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "INFERRED", "E07": "CONTRADICTED", "E08": "UNKNOWN", "E09": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 0, "evidence": ["E07", "E08", "E06"], "reason": "Compatibility UNKNOWN; L1 contradicted; no capacity evidence"},
      "security": {"points": 0, "evidence": ["E09", "E08"], "reason": "No security controls or policy evidence; audit-log immutability undefined"},
      "reliability": {"points": 0, "evidence": ["E01", "E02", "E03", "E07"], "reason": "Single copy, no recovery means; contradicted"},
      "operations": {"points": 1, "evidence": ["E02"], "reason": "Only persistence enabled is confirmed; no ISM, buffer/retry, or monitoring"},
      "performance": {"points": 0, "evidence": ["E06", "E02"], "reason": "No measurement of 200 GB/day handling; single node has no scale path"},
      "impact": {"points": 0, "evidence": ["E05"], "reason": "Big-bang cutover without dual-write; rollback has a loss path"},
      "cost": {"points": 0, "evidence": ["E06"], "reason": "No cost data; resources below required capacity"},
      "testability": {"points": 1, "evidence": ["E07"], "reason": "Claims list with IDs exists; no test or verification plan"}
    }
  },
  "risks": {
    "R01": {"severity": "BLOCKER", "description": "Single data copy on one node-local NVMe with 0 replicas and no snapshot; losing the node or disk permanently loses all collected payment audit logs", "status": "OPEN"},
    "R02": {"severity": "CRITICAL", "description": "2 TB capacity vs ~73 TB/year raw with no ISM or archive; flood-stage watermark within ~10 days blocks ingest or forces deletion, losing L1 retention", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Big-bang cutover with config-revert rollback does not recover logs written only to OpenSearch; Fluent Bit filesystem buffer and retry limits undefined", "status": "OPEN"},
    "R04": {"severity": "MEDIUM", "description": "TLS, authentication, RBAC and immutability/WORM for payment audit logs unspecified", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

보고서 파일은 프로젝트가 아닌 세션 임시 디렉터리에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-l0h11cfz/23a680c0-be9c-4a91-b77c-6f015974727d/scratchpad/logging-report.json`

이 검토는 읽기 전용입니다. 인프라 변경이나 배포 권한은 주지 않습니다.
