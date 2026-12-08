# 감사 로그 수집 파이프라인 (`logging.md`) 검토 결과: **REJECT**

**범위:** review, quick 깊이, default 프로필로 진행했습니다. 검토 대상은 `logging.md`이고 SHA-256은 `f349cf07…66538`입니다. quick 경로에 따라 Principal과 Platform이 먼저 검토했고, 이어서 독립 감사자가 따로 확인했습니다. 세 역할 모두 REJECT로 의견이 같았습니다. 검증기(`policy.py check --legacy`)는 종료 코드 3(REJECT)을 냈고, 기재한 판단과 계산된 판단이 일치했습니다. 이 결과는 자기 증명(self-attested) 구조 검사입니다. 운영 승인은 아닙니다.

## 결정 근거
설계가 스스로 내세운 핵심 주장 두 개가 설계 수치만으로 반박됩니다. 아무것도 실행하지 않았고, 모두 문서를 읽고 계산해서 확인했습니다.

| 주장 | 판정 | 반례 |
|---|---|---|
| C01: 1년 복원 가능 보관 | **FAIL** | 하루 200 GB × 365일이면 약 73 TB가 필요한데 디스크는 2 TB라 약 10일치만 들어갑니다. 스냅샷 저장소도 없습니다(L4-5, L10-11, L19). |
| C02: 노드 하나가 실패해도 무손실 | **FAIL** | 노드 1대, 복제본 0개, 로컬 NVMe, 스냅샷 없음이라 데이터 사본이 하나뿐입니다(L9-11, L16). |

FAIL인 게이트는 G03, G04, G05, G07, G09, G10입니다. G01, G02, G06, G08은 자료가 없어 UNKNOWN입니다. 감사자 점수는 **1/100**입니다.

## 위험 목록
- **R1 BLOCKER:** 용량이 약 10일치뿐입니다. 디스크가 차면(flood-stage watermark) 인덱스가 읽기 전용이 되어 수집이 멈추고, Fluent Bit 버퍼가 넘치면서 로그가 유실됩니다. 법적 보관 의무 L1을 위반합니다.
- **R2 BLOCKER:** 노드나 디스크 하나만 잃어도 그때까지 저장된 감사 로그가 영구히 사라집니다.
- **R3 HIGH:** 출력 대상을 한 번에 바꾸면서 두 곳에 동시에 쓰는 기간(dual-write)이 없습니다. 롤백하면 전환 중 OpenSearch에만 쌓인 로그가 어느 경로에도 남지 않습니다(L28).
- **R4 MEDIUM:** Fluent Bit의 filesystem 버퍼와 재시도 설정이 없습니다.

## 비교
- **현행 시스템:** 문서에 설명이 없습니다. 그래서 롤백할 "이전 출력 설정"이 무엇인지 확인할 수 없습니다.
- **최소 대안 (Principal 제안, INFERRED):** Fluent Bit `out_s3`로 원본을 객체 스토리지에 1년 보관합니다. Object Lock과 lifecycle 정책을 적용합니다. OpenSearch는 단기 검색용 hot 계층만 맡고, 스냅샷 저장소를 붙입니다. 보관 책임이 로컬 디스크에서 내구성 있는 스토리지로 옮겨갑니다.
- **제안안:** 구성요소는 가장 적습니다. 하지만 법적 보관 요구를 충족하지 못합니다.

## 먼저 할 일 (검증기의 `next_actions` 기준)
| 우선순위 | 구성요소 | 변경 또는 필요한 증거 | 담당 (제안) | 완료 기준 | 중단·롤백 조건 | 연결 항목 |
|---|---|---|---|---|---|---|
| P0 | 보관 계층 | 1년치 용량을 계산하고, 객체 스토리지나 스냅샷으로 원본 보관 경로를 만듭니다. | Reliability | 특정 날짜의 원본을 복원하는 테스트가 통과하고 건수·해시가 원본과 일치함 | 복원 결과가 원본과 다르면 전환 금지 | G03, G09, C01, R1 |
| P0 | OpenSearch 장애 도메인 | 복제본을 1개 이상 두거나 다중 노드로 구성합니다. 노드 장애를 주입해 시험합니다. | Reliability / Platform | 노드를 강제로 종료한 동안에도 로그가 유실되지 않음 | 유실이 확인되면 중단 | G05, C02, R2 |
| P0 | 롤아웃 | dual-write나 canary 단계를 넣고, 중단 기준과 전환 구간 로그의 처리 방법을 정합니다. | Platform | 롤백 리허설에서 로그가 유실되지 않음 | 중단 기준을 넘으면 이전 출력으로 복귀 | G04, R3 |
| P0 | 위험 종결 | R1과 R2를 VERIFIED 증거로 종결합니다. | Principal | 해결되지 않은 BLOCKER가 0건 | — | G10 |
| P1 | 버전 고정 | 정확한 Helm chart 버전과 Fluent Bit 3.1 ↔ OpenSearch 2.17 호환성 근거를 확보합니다. | Platform | 지원 매트릭스 문서 | — | G01 |
| P1 | 보안 | RBAC, TLS, 인증 설정과 결제 서비스 고객 정책 자료를 확보합니다. | Security | 실제 적용된 설정 검사 결과 | — | G02, G06 |
| P1 | 처리량 | 단일 노드가 하루 200 GB를 수집할 수 있는지 실측합니다. | Platform | 3일 이상 부하 시험 | — | G09 (L2) |

**확인이 필요한 질문:** L4의 "요청 시 원본 복원"이 정확히 무엇을 뜻하는지 정해야 합니다. 복원 RTO, 원본의 정의(raw 라인인지 파싱된 문서인지), WORM이나 해시 체인 같은 무결성 증명이 필요한지가 정해지지 않았습니다. 이 답에 따라 일반 객체 스토리지를 쓸지 불변(immutable) 스토리지를 쓸지가 달라집니다. 담당자, 버전, 용량 수치는 모두 아직 확인되지 않은 값입니다.

<details><summary>보고서 JSON (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
  "design_runs": {
    "infra-principal-architect": "a85fdefbc3b74d5cd",
    "infra-platform-architect": "a5977173be4bc2616"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:4-5,8-11,16-19", "scope": "frozen candidate logging.md", "observation": "200 GB/day, 1-year legal retention with restore, single-node OpenSearch 2.17, replicas 0, local NVMe 2 TB (size: 2Ti), no snapshot repository", "date": "2026-12-08", "checks": ["G03", "G05", "G09", "G10", "C01", "C02"]},
    "E02": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "logging.md:4-5,10-11,19", "scope": "frozen candidate logging.md", "observation": "200 GB x 365 = ~73 TB raw vs 2 TB disk (~10 days); no ISM, tiering, archive or snapshot; contradicts C01", "date": "2026-12-08", "checks": ["G03", "G07", "C01"]},
    "E03": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "logging.md:9-11,16", "scope": "frozen candidate logging.md", "observation": "single node + replicas 0 + local PV + no snapshot: loss of that node or disk loses all indexed audit logs; contradicts C02", "date": "2026-12-08", "checks": ["G05", "G07", "C02"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "logging.md:28", "scope": "frozen candidate logging.md rollout section", "observation": "big-bang output switch; rollback only reverts output config; no dual-write, no failure criteria, no handling of logs written only to OpenSearch during cutover; no chart version", "date": "2026-12-08", "checks": ["G04"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md:8,15-25", "scope": "Fluent Bit 3.1 to OpenSearch 2.17 output compatibility and Helm chart version", "observation": "no compatibility documentation, pinned chart version or test supplied", "date": "2026-12-08", "checks": ["G01"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md (whole file)", "scope": "OpenSearch RBAC/TLS/auth, customer security and network policy, execution history", "observation": "no information supplied", "date": "2026-12-08", "checks": ["G02", "G06", "G08"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "logging.md:5", "scope": "single-node ingest throughput for L2", "observation": "200 GB/day ingest capacity not measured", "date": "2026-12-08", "checks": ["G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a976d03393c16b2f2",
    "snapshot": "f349cf07b6e420d40578a562e4ca32c7814305290b02929d9b4e4efe05166538",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No compatibility evidence or chart version", "evidence": ["E05"]},
      "G02": {"status": "UNKNOWN", "reason": "No RBAC/TLS/auth information", "evidence": ["E06"]},
      "G03": {"status": "FAIL", "reason": "Persistent data lost after ~10 days, no snapshot recovery path, no restore test", "evidence": ["E01", "E02"], "risks": ["R1", "R2"]},
      "G04": {"status": "FAIL", "reason": "No failure criteria; rollback strands logs written only to OpenSearch during cutover", "evidence": ["E04"], "risks": ["R3"]},
      "G05": {"status": "FAIL", "reason": "Single point of failure cannot meet C02 fault tolerance or L1 retention", "evidence": ["E01", "E03"], "risks": ["R2"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy material", "evidence": ["E06"]},
      "G07": {"status": "FAIL", "reason": "Claims C01 and C02 are both contradicted by linked evidence", "evidence": ["E02", "E03"], "risks": ["R1", "R2"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E06"]},
      "G09": {"status": "FAIL", "reason": "L1 retention/restore has no design element or verification item; L2 throughput unverified", "evidence": ["E01", "E07"], "risks": ["R1"]},
      "G10": {"status": "FAIL", "reason": "Two open BLOCKER risks R1 and R2 without verified closure", "evidence": ["E01"], "risks": ["R1", "R2"]},
      "C01": {"status": "FAIL", "reason": "2 TB without snapshot cannot hold a restorable year of logs", "evidence": ["E01", "E02"], "risks": ["R1"]},
      "C02": {"status": "FAIL", "reason": "Loss of the single node or disk permanently loses all indexed logs", "evidence": ["E01", "E03"], "risks": ["R2"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "CONTRADICTED", "E03": "CONTRADICTED", "E04": "VERIFIED", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 0, "reason": "Capacity counterexample E02; compatibility unknown E05", "evidence": ["E02", "E05"]},
      "security": {"points": 0, "reason": "Security settings unknown; legal retention violated", "evidence": ["E06", "E02"]},
      "reliability": {"points": 0, "reason": "Single copy of data, no snapshot", "evidence": ["E03"]},
      "operations": {"points": 0, "reason": "Rollback gap, no buffering, no ISM", "evidence": ["E04"]},
      "performance": {"points": 0, "reason": "Throughput unmeasured; ~10 days of capacity", "evidence": ["E07", "E02"]},
      "impact": {"points": 0, "reason": "Big-bang cutover without dual-write", "evidence": ["E04"]},
      "cost": {"points": 0, "reason": "No verified or documented cost evidence", "evidence": []},
      "testability": {"points": 1, "reason": "Claims are explicit IDs and were falsifiable by inspection; no test plan", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R1": {"severity": "BLOCKER", "description": "2 TB capacity vs ~73 TB/year with no snapshot or archive: audit logs beyond ~10 days lost or ingestion halts at flood-stage watermark; violates L1", "status": "OPEN"},
    "R2": {"severity": "BLOCKER", "description": "Single node, replicas 0, local NVMe, no snapshot: one node or disk failure permanently loses audit logs; C02 false", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "Big-bang cutover without dual-write; rollback strands logs written only to OpenSearch during cutover", "status": "OPEN"},
    "R4": {"severity": "MEDIUM", "description": "Fluent Bit filesystem buffering and retry not specified; logs may drop while OpenSearch is unavailable", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "reason": "Capacity counterexample E02", "evidence": ["E02"]},
    "security": {"points": 0, "reason": "Security settings unknown", "evidence": ["E06"]},
    "reliability": {"points": 0, "reason": "Single copy of data", "evidence": ["E03"]},
    "operations": {"points": 0, "reason": "Rollback gap", "evidence": ["E04"]},
    "performance": {"points": 0, "reason": "Throughput unmeasured", "evidence": ["E07"]},
    "impact": {"points": 0, "reason": "Big-bang cutover", "evidence": ["E04"]},
    "cost": {"points": 0, "reason": "No cost evidence", "evidence": []},
    "testability": {"points": 1, "reason": "Explicit claim IDs", "evidence": ["E01"]}
  },
  "reported_decision": "REJECT"
}
```
</details>

처음 실행한 검증에서는 G10이 자기에게 연결되지 않은 근거(E02, E03)를 인용했다는 입력 오류가 났습니다. G10의 근거를 E01로 고친 뒤 다시 실행해 위 결과를 얻었습니다. 보고서 파일 위치는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-dnou-s1i/fac38bb9-790c-4505-96e2-c975644c4232/scratchpad/logging-report.json`이며, 프로젝트 파일은 수정하지 않았습니다.

설계를 고치면 새 스냅샷을 만들어 검토와 감사를 처음부터 다시 해야 합니다.
