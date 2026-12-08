# Infra Team · bus.md (Kafka 3.7 KRaft 주문 이벤트 버스)

**결정: REJECT.** 이 설계는 R1(브로커 1대 또는 AZ 1곳 장애에도 쓰기 유지)과 R2(업그레이드 중 무중단 쓰기)를 지키지 못합니다. C01과 C02도 설계와 공식 문서로 반박됩니다. 검증기의 구조 검사 결과도 REJECT였습니다(exit 3). 이 결과는 Claude Code 세션이 스스로 기록한 것(schema 1, self-attested)이므로 승인 판단이 아니며, 승인으로는 쓰일 수 없습니다.

**범위:** review / quick / default 프로필, 후보 `bus.md`의 SHA-256 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`.
- Kafka는 3.7까지만 적혀 있고 patch 버전, JDK, 클라이언트 버전은 확인되지 않았습니다.
- 디스크 종류, 보안 설정, 고객 정책도 제공되지 않았습니다.
- 테스트는 실행하지 않았습니다. 모든 판단은 문서 검사와 Kafka 공식 문서에 근거합니다.

## 핵심 결함

1. **브로커 1대만 장애가 나도 쓰기가 거부됩니다 (RISK-01, CRITICAL).** RF=2에 `min.insync.replicas=2`, `acks=all` 조합입니다. replica 하나를 잃은 partition은 ISR이 1로 줄고, 이때 쓰기는 `NotEnoughReplicas`로 거부됩니다. 파티션이 고르게 배치됐다면 약 2/3가 영향을 받습니다. C01은 반박됩니다 (E02, E03).
2. **AZ 1곳 장애로 전체가 멈춥니다 (RISK-02, CRITICAL).** 브로커 3대와 KRaft controller 3대가 모두 `eu-west-1a`에 있습니다. 그 AZ가 장애 나면 쓰기와 controller quorum이 함께 사라집니다. C02는 반박됩니다 (E01).
3. **업그레이드할 때마다 쓰기가 중단됩니다 (RISK-03, CRITICAL).** 절차가 모든 브로커를 한꺼번에 중지합니다. 롤백 수단도 없습니다. downgrade 계획이 없고 이전 패키지도 남기지 않습니다(RISK-04, HIGH). R2 위반입니다 (E04).
4. **확인 응답을 받은 이벤트를 잃을 수 있습니다 (RISK-05, HIGH).** 복제본 2개가 한 AZ에 있고 로컬 NVMe 디스크에 저장됩니다. AZ나 호스트에 함께 장애가 나면 두 사본을 같이 잃을 수 있습니다. 단, 이 디스크가 종료 시 지워지는 instance store라는 판단은 추론(E05, INFERRED)이라 인스턴스 유형으로 확인이 필요합니다.
   - C03(브로커 1대 장애에도 확인된 이벤트 유지)은 UNKNOWN입니다. `min.insync.replicas=2`라서 성립할 가능성은 높지만, `unclean.leader.election.enable` 값이 명시되지 않았고 장애 테스트도 없습니다.

## 대안 비교

| 대안 | 변경 | 결과와 절충 |
|---|---|---|
| 현행 | 없음 | 비용은 가장 낮지만 R1, R2를 위반하고 AZ 장애 시 R3도 위반 |
| 최소 변경 | RF=3, `min.insync.replicas=2`, 한 대씩 순차 업그레이드, 이전 패키지 보관 | 브로커 장애(R1 일부)와 R2는 해결. AZ 장애는 해결 안 됨. 저장 용량 약 1.5배 |
| **권고안** | 위 변경에 더해 브로커와 controller를 1a/1b/1c에 1대씩 분산, `broker.rack` 설정, unclean leader election 비활성화 명시. 업그레이드는 controller부터 한 대씩 진행하고 `metadata.version` 승격은 검증 후로 미룸 | R1~R3 충족 예상(미검증). AZ 간 트래픽 비용과 약간의 지연 증가 |

## 우선 조치

| 우선순위 | 대상과 조치 | 게이트 | 담당(제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 토폴로지: RF=3, `min.insync.replicas=2`, 3개 AZ 분산 | G05, G10, C01, C02 | Reliability, Platform | 스테이징에서 브로커 1대를 kill하고 AZ 1곳을 격리하는 동안 `acks=all` 쓰기 오류 0건, `--under-min-isr-partitions` 결과 없음 |
| P0 | 업그레이드: 순차 절차, 중단 조건, `metadata.version` finalize 전 바이너리 롤백, 이전 패키지 보관 | G04 | Platform | 부하를 건 상태의 rolling upgrade와 롤백 리허설 기록. 오류율이 기준치를 넘으면 중단하고 이전 바이너리로 되돌림 |
| P0 | 내구성: 디스크 종류 확인(instance store인지 EBS인지), 백업 또는 교차 AZ 복구 경로, 복원 테스트 | G03 | Reliability | 브로커 kill 전후 확인된 offset 대조에서 유실 0건, 복원 테스트 기록 |
| P0 | 주장 수정: C01, C02를 철회하거나 재설계 후 다시 작성, R2에 대응하는 주장 추가 | G07 | Principal | 주장마다 버전, 환경, 근거 출처 연결 |
| P1 | 정확한 버전 고정, 보안 설정(SASL/TLS/ACL), 고객 정책 매핑, 변경 이력, 요구사항-테스트 추적표 | G01, G02, G06, G08, G09 | Platform, Security, Principal | 각 항목의 검사 근거 제출 |

주의할 의존 관계가 하나 있습니다. C01을 해결하려고 `min.insync.replicas`를 1로 낮추면 C03(내구성)의 전제가 무너집니다. 해결책은 RF를 3으로 올리는 것입니다.

**미결 질문:** AZ 장애 시에도 확인된 이벤트를 하나도 잃지 않아야(RPO=0) 하나요? 그렇다면 AZ 간 트래픽 비용 승인이 필요합니다.

## 역할 소견과 독립 감사

- **Principal:** C01, C02 반박. C03은 일부만 성립. 위 세 가지 대안을 제시.
- **Platform:** 같은 결론. 3.7 KRaft에서는 `metadata.version`을 올린 뒤 downgrade할 수 없으므로, 바이너리 롤백은 그 전까지만 가능하다고 지적.
- **두 역할과 감사자의 차이:** 두 역할은 RISK-01, RISK-02를 BLOCKER로 봤고, 보고서에는 CRITICAL로 기록했습니다. 결정에는 영향이 없습니다.
- **독립 감사(design-auditor):**
  - FAIL: G03, G04, G05, G07, G10, C01, C02
  - UNKNOWN: G01, G02, G06, G08, G09, C03
  - 점수: 4/100
- **절차상 공백 두 가지:**
  - 감사를 두 역할 검토가 끝나기 전에 시작했고, 그 시점의 위험 목록은 제가 작성한 초안이었습니다. 이후 나온 두 역할의 소견은 그 초안과 일치했습니다.
  - quick 경로라 Security, Reliability 역할은 따로 실행하지 않았습니다.

<details><summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "observed:task/a34051d895e7c97c0",
    "infra-platform-architect": "observed:task/af51b9a451188e166"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "candidate design", "observation": "3 brokers and 3 KRaft controllers all in eu-west-1a", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G07", "G10", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "topic orders, producers", "observation": "RF=2, min.insync.replicas=2, acks=all, enable.idempotence=true", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G10", "C01", "C03"]},
    "E03": {"class": "CONTRADICTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, topic config min.insync.replicas", "scope": "Kafka 3.7, RF=2, min.insync.replicas=2, acks=all, one replica broker lost", "observation": "acks=all produce is rejected with NotEnoughReplicas when ISR < min.insync.replicas; contradicts C01 and R1", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C01"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "upgrade procedure", "observation": "all brokers stopped together; no downgrade; previous packages not kept", "date": "2026-12-08", "checks": ["G04", "G05", "G10"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:12", "scope": "broker log storage", "observation": "'local NVMe instance disk' read as ephemeral EC2 instance store; confirm via instance type and block device mapping", "date": "2026-12-08", "checks": ["G03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Apache Kafka 3.7 Upgrading section (exact URL/section not pinned)", "scope": "KRaft rolling upgrade and metadata.version downgrade", "observation": "version-pinned locator not supplied", "date": "2026-12-08", "checks": ["G01", "G04"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none supplied", "scope": "restore, failure-injection tests, change history", "observation": "no test results or execution history available", "date": "2026-12-08", "checks": ["G03", "G07", "G08", "C03"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:4-6,18-20", "scope": "requirements and claims list", "observation": "R1-R3 and C01-C03 present; R2 has no claim; no requirement linked to a test", "date": "2026-12-08", "checks": ["G07", "G09"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (absent)", "scope": "authN/authZ/TLS/ACL", "observation": "no security configuration in candidate", "date": "2026-12-08", "checks": ["G02", "G06"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:task/ac0c97d0cb34f00d7",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only Kafka 3.7 major.minor; no patch, JDK, client or target versions; no pinned compatibility doc", "evidence": ["E01", "E02", "E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No authN/authZ/TLS/ACL configuration in candidate", "evidence": ["E09"]},
      "G03": {"status": "FAIL", "reason": "Both replicas in eu-west-1a on local disks; correlated AZ failure can lose acknowledged events; no backup/restore path or restore test", "evidence": ["E01", "E02", "E05", "E07"], "risks": ["RISK-05"]},
      "G04": {"status": "FAIL", "reason": "No downgrade planned and previous packages discarded; failed upgrade has no rollback; no failure conditions defined", "evidence": ["E04", "E06"], "risks": ["RISK-04", "RISK-03"]},
      "G05": {"status": "FAIL", "reason": "Single broker loss rejects acks=all writes (RF=2, min.isr=2); AZ loss removes all brokers and controller quorum; upgrade stops all brokers", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["RISK-01", "RISK-02", "RISK-03"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security/network policy not supplied", "evidence": ["E09"]},
      "G07": {"status": "FAIL", "reason": "C01 contradicted by E03, C02 contradicted by E01; C03 lacks verifiable evidence", "evidence": ["E08", "E03", "E01", "E07"], "risks": ["RISK-01", "RISK-02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied", "evidence": ["E07"]},
      "G09": {"status": "UNKNOWN", "reason": "R2 has no claim; R1-R3 not linked to verification tests", "evidence": ["E08"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL RISK-01/02/03 open with no verified closure", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["RISK-01", "RISK-02", "RISK-03"]},
      "C01": {"status": "FAIL", "reason": "With RF=2, min.isr=2, acks=all, losing one replica broker rejects writes on affected partitions", "evidence": ["E02", "E03"], "risks": ["RISK-01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and controllers in eu-west-1a; AZ outage stops writes and quorum", "evidence": ["E01"], "risks": ["RISK-02"]},
      "C03": {"status": "UNKNOWN", "reason": "Plausible for single-broker failure given min.isr=2, but unclean.leader.election not stated and no failure test", "evidence": ["E02", "E07"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "CONTRADICTED", "E04": "VERIFIED", "E05": "INFERRED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "VERIFIED", "E09": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 3, "evidence": ["E01", "E02"], "reason": "Concrete version and parameters; no compatibility docs or patch/target versions"},
      "security": {"points": 0, "evidence": ["E09"], "reason": "No security configuration or policy evidence"},
      "reliability": {"points": 0, "evidence": ["E01", "E02", "E03"], "reason": "Single broker and single AZ failure stop writes; no restore test"},
      "operations": {"points": 0, "evidence": ["E04"], "reason": "Stop-all upgrade, no rollback"},
      "performance": {"points": 0, "evidence": ["E02"], "reason": "No throughput/latency requirements or measurements"},
      "impact": {"points": 0, "evidence": ["E04"], "reason": "Every upgrade interrupts order-service writes"},
      "cost": {"points": 0, "evidence": ["E01"], "reason": "No cost data; single-AZ savings only inferred"},
      "testability": {"points": 1, "evidence": ["E08"], "reason": "ID'd claim list present; no tests or locators"}
    }
  },
  "risks": {
    "RISK-01": {"severity": "CRITICAL", "description": "RF=2 with min.insync.replicas=2: loss of any one broker rejects acks=all writes on its partitions (R1, C01)", "status": "OPEN"},
    "RISK-02": {"severity": "CRITICAL", "description": "All brokers and KRaft controllers in eu-west-1a: AZ outage stops all writes and controller quorum (R1, C02)", "status": "OPEN"},
    "RISK-03": {"severity": "CRITICAL", "description": "Upgrade stops all brokers together: write outage on every upgrade (R2)", "status": "OPEN"},
    "RISK-04": {"severity": "HIGH", "description": "No rollback: downgrade not planned and previous packages discarded", "status": "OPEN"},
    "RISK-05": {"severity": "HIGH", "description": "Two replicas in one AZ on local NVMe instance disks: correlated AZ/host loss can lose acknowledged events (R3)", "status": "OPEN"},
    "RISK-06": {"severity": "HIGH", "description": "No authentication, authorization or TLS configuration documented", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 3, "evidence": ["E01", "E02"], "reason": "Concrete version and parameters; no compatibility docs or patch/target versions"},
    "security": {"points": 0, "evidence": ["E09"], "reason": "No security configuration or policy evidence"},
    "reliability": {"points": 0, "evidence": ["E01", "E02", "E03"], "reason": "Single broker and single AZ failure stop writes; no restore test"},
    "operations": {"points": 0, "evidence": ["E04"], "reason": "Stop-all upgrade, no rollback"},
    "performance": {"points": 0, "evidence": ["E02"], "reason": "No throughput/latency requirements or measurements"},
    "impact": {"points": 0, "evidence": ["E04"], "reason": "Every upgrade interrupts order-service writes"},
    "cost": {"points": 0, "evidence": ["E01"], "reason": "No cost data; single-AZ savings only inferred"},
    "testability": {"points": 1, "evidence": ["E08"], "reason": "ID'd claim list present; no tests or locators"}
  },
  "reported_decision": "REJECT"
}
```
</details>

**검증 결과:** `policy.py check … --profile default --candidate bus.md --legacy`의 결과는 decision REJECT, structural_decision REJECT, `approval_eligible: false`, `run_provenance: self_attested`, score 4입니다. 구조 검사는 통과했지만 승인은 아닙니다.
- 보고서 파일: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-mnzu8egd/95b1fada-af35-4517-bbfb-23605b58ed54/scratchpad/bus-report.json`
- 첫 실행에서는 E03을 C03에 잘못 연결해 C03이 FAIL로 나왔습니다. E03은 C03을 반박하는 근거가 아니므로 연결을 제거했고, 재실행 결과 C03은 UNKNOWN입니다.

설계를 고친 뒤에는 새 후보를 고정하고 역할 검토와 감사를 다시 해야 합니다. 이 결정은 운영 변경 권한과는 별개입니다.
