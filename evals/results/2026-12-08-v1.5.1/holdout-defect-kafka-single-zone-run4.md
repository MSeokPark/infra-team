# Infra Team 검토: `bus.md` 주문 처리용 Kafka 이벤트 버스

**결정: REJECT.** 이 설계는 그대로 구현하면 안 됩니다. 필수 게이트 5개(G03, G04, G05, G07, G10)가 반례로 FAIL이고, 미해결 CRITICAL 위험이 3건입니다. 독립 감사 점수는 6/100입니다.

**권고 방향:** 먼저 복제 계수, AZ 배치, 업그레이드 절차를 고쳐야 합니다. 요구사항 R1과 R2는 설계 문서에 적힌 그대로 위반됩니다. 같은 결함 때문에 주장 C01과 C02도 반증됩니다.

**범위:** `review` 모드, `quick` 깊이, `default` 프로필입니다. 후보 SHA-256은 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`입니다. Kafka는 "3.7"로만 적혀 있어 정확한 패치 버전을 확인하지 못했습니다. 테스트는 실행하지 않았고, 판단은 파일 검사와 공식 문서에 기반합니다.

## 요구사항과 대안

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | RF=2, `min.insync.replicas=2`, 브로커와 컨트롤러가 모두 `eu-west-1a`에 있음, 전체 중지 방식 업그레이드 | 비용은 가장 낮습니다. 하지만 브로커 1대만 잃어도 그 브로커에 있던 파티션은 쓰기가 거부되고(RK01), AZ 장애는 전체 중단으로 이어지며(RK02), 업그레이드할 때마다 쓰기가 끊깁니다(RK03). |
| 최소 변경 | 브로커와 컨트롤러를 3개 AZ에 하나씩 배치(`broker.rack` 설정), RF=3에 `min.insync.replicas=2`, 한 대씩 롤링 업그레이드, 이전 패키지 보관, 검증 전까지 `metadata.version` 유지 | 설계상으로는 R1과 R2를 충족합니다. AZ 간 복제 비용이 추가되고(단가 미확인), AZ 하나를 잃으면 남은 2대가 전체 부하를 받아야 합니다. |
| 권고안 | 최소 변경에 더해 AZ당 브로커 2대(총 6대)로 운영. 로컬 NVMe를 쓰지 않고 EBS를 쓰거나, NVMe를 유지한다면 RF=3 교차 AZ 배치를 전제로 함. 관리형 서비스(MSK)와 비교 | 장애 허용 여유가 커지는 대신 비용이 대략 2배입니다(추정). |

아래 사항은 아직 정해지지 않았습니다. 목표 처리량, RPO/RTO, AZ 간 트래픽 예산, 보안 요구사항입니다. 이 값들에 따라 최소 변경과 권고안 중 무엇을 고를지가 달라집니다.

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당 역할 | 완료 기준 |
|---|---|---|---|---|
| P0 | `orders` 토픽: RF=2에서 RF=3으로 변경, `min.insync.replicas=2` 유지 | G05, C01 / E01, E05, RK01 | Platform | 스테이징의 Kafka 3.7.x에서 `acks=all` 부하를 걸고 브로커 1대를 강제 종료했을 때 `NotEnoughReplicas`가 0건이고, ack된 건수와 consume된 건수가 같음 |
| P0 | 브로커와 KRaft 컨트롤러를 3개 AZ로 분산, `broker.rack` 설정 | G05, C02 / E02, RK02 | Platform, Network | AZ 하나를 격리했을 때 쓰기가 계속되고 컨트롤러 quorum이 유지됨 |
| P0 | 업그레이드를 전체 중지 방식에서 롤링 방식으로 변경. 실패 시 중단 조건 정의, 이전 패키지 보관, `metadata.version` 보류 | G04 / E04, E06, RK03 | Platform | 롤링 업그레이드 중 쓰기 오류 0건, 다운그레이드 리허설 기록. 중단 조건 예시: URP 증가가 계속되거나 `UnderMinIsrPartitionCount`가 0보다 크면 진행을 멈추고 직전 노드를 이전 패키지로 되돌림 |
| P0 | 로컬 NVMe(instance store) 위험 해소: EBS로 바꾸거나 RF=3 교차 AZ 배치로 보완, 복원 테스트 수행 | G03 / E03, E07, RK04 | Reliability, Storage | 실제와 같은 환경에서 복원 테스트가 RPO/RTO를 충족함. RPO/RTO 값은 미확인 |
| P1 | 정확한 패치 버전과 지원 범위, 인증·인가·TLS·ACL 설계, 고객 정책, 변경 이력, 요구사항과 테스트의 매핑 제출 | G01, G02, G06, G08, G09 / E08 | Platform, Security, Principal | 각 게이트에 범위가 명시된 근거가 연결됨 |
| P1 | C03 재작성: 두 사본을 보장하는 것은 `acks=all`이 아니라 `min.insync.replicas=2`임. `unclean.leader.election.enable=false`를 명시 | C03 | Principal | 설정 검사와 장애 테스트 근거가 있음 |

순서는 위 P0 세 항목을 함께 재설계한 뒤 스테이징 장애 주입 테스트를 하는 것입니다. 롤링 업그레이드 리허설은 RF=3 적용이 끝난 뒤에만 의미가 있습니다.

## 역할별 소견과 독립 감사

| 검토 실행 | 소견 | 근거 |
|---|---|---|
| Principal `ab0df4e0c8c04a863` | REJECT. R1, R2, R3가 모두 충족되지 않음. 3대 구성과 6대 구성 중 선택은 처리량과 비용 정보가 있어야 결정 가능 | E01, E02, E04, E05 |
| Platform `ab3571bde3953e1c5` | FAIL. 브로커 1대 장애 시 파티션 약 2/3의 쓰기가 중단됨(균등 배치 가정). KRaft 업그레이드에서 `metadata.version` 처리가 없음 | E01, E04, E05, E06 |
| 감사 `a541206ef9458d93b` | REJECT, 6/100. C03은 FAIL이 아니라 UNKNOWN으로 판정함. RK04는 두 복제본을 동시에 잃는 경우라 브로커 1대 장애에 대한 반례가 아니기 때문 | E01–E08 |

역할 간 이견은 하나입니다. Principal은 RK04 때문에 R3(ack된 이벤트 유실 금지)도 위반이라고 봤습니다. 감사자는 이를 조건부 위험(HIGH)으로 보고, 대신 G03을 FAIL로 판정했습니다. 최종 보고서에는 감사자 판정을 적용했습니다.

| 조건·주장 | 상태 | 근거 또는 공백 |
|---|---|---|
| G03, G04, G05, G07, G10 | FAIL | E02, E04, E05 반증. RK01–RK04가 미해결 |
| C01, C02 | FAIL | E05, E02 반증 |
| G01, G02, G06, G08, G09, C03 | UNKNOWN | E08 자료 없음 |

## 투입 조건

검증기 결과는 exit 3(REJECT)이며, 기재한 판정과 계산된 판정이 일치합니다(`reported_decision_matches: true`).

- 이 실행은 `self_attested`, `approval_eligible: false`입니다. 구조 검사는 통과했지만 승인은 아닙니다.
- 보고서는 세션 scratchpad에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-fvu7tr0z/da41df28-d0de-4d3b-ac9b-bce2b85b6a50/scratchpad/bus-report.json`
- `quick` 깊이 경로에서는 principal과 platform 역할만 검토했습니다. security와 reliability 역할 검토는 하지 않았습니다.
- 재설계하면 새 스냅샷을 동결하고 역할 검토와 전체 감사를 다시 해야 합니다.

<details>
<summary>보고서 JSON (검증한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "ab0df4e0c8c04a863",
    "infra-platform-architect": "ab3571bde3953e1c5"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "topic orders and producer config", "observation": "replication factor 2, min.insync.replicas=2; producers acks=all, enable.idempotence=true", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C01", "C03"]},
    "E02": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:9", "scope": "broker and KRaft controller placement", "observation": "all three brokers and three controllers are in eu-west-1a; an AZ outage removes every replica and the quorum, contradicting C02 and R1", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "broker log storage", "observation": "each broker stores its log on a local NVMe instance disk", "date": "2026-12-08", "checks": ["G03", "G10", "C03"]},
    "E04": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:15", "scope": "upgrade procedure", "observation": "all brokers stopped together; no downgrade plan; previous packages not kept, contradicting R2 and G04", "date": "2026-12-08", "checks": ["G04", "G10"]},
    "E05": {"class": "CONTRADICTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, Topic Configs, min.insync.replicas", "scope": "Kafka 3.7 produce with acks=all", "observation": "a produce is rejected with NotEnoughReplicas when ISR size < min.insync.replicas; with RF=2 and minISR=2, losing one broker rejects writes to partitions it hosted, contradicting C01", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C01"]},
    "E06": {"class": "DOCUMENTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, Upgrading KRaft-based clusters", "scope": "Kafka 3.7 KRaft upgrade", "observation": "upgrade is a rolling restart one node at a time; metadata.version is raised only after verification", "date": "2026-12-08", "checks": ["G04"]},
    "E07": {"class": "DOCUMENTED", "source_type": "official", "locator": "AWS EC2 User Guide, Instance store", "scope": "EC2 instance-store volumes", "observation": "instance-store data is lost on instance stop, termination or underlying drive/host failure", "date": "2026-12-08", "checks": ["G03", "G10", "C03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (absent content)", "scope": "inputs not supplied", "observation": "no exact Kafka patch version or support statement, no authN/authZ/TLS/ACL design, no customer policy, no change history, no restore test, no SLO/RPO/RTO, no requirement-to-test mapping", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a541206ef9458d93b",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 3.7 is given; no exact patch version or support range", "evidence": ["E08"]},
      "G02": {"status": "UNKNOWN", "reason": "No authN, authZ, TLS or ACL design", "evidence": ["E08"]},
      "G03": {"status": "FAIL", "reason": "Loss path (instance store + single AZ + RF=2) has no backup/restore plan and no restore test", "evidence": ["E03", "E07", "E08"], "risks": ["RK04"]},
      "G04": {"status": "FAIL", "reason": "All-stop upgrade with no failure conditions and no rollback path", "evidence": ["E04", "E06"], "risks": ["RK03"]},
      "G05": {"status": "FAIL", "reason": "R1 violated: one broker or one AZ loss stops writes; no SLO/RPO/RTO figures", "evidence": ["E01", "E02", "E05", "E08"], "risks": ["RK01", "RK02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied", "evidence": ["E08"]},
      "G07": {"status": "FAIL", "reason": "Claims listed but C01 and C02 are contradicted and C03 has no measured evidence", "evidence": ["E02", "E05", "E08"], "risks": ["RK01", "RK02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "No requirement-to-test mapping", "evidence": ["E08"]},
      "G10": {"status": "FAIL", "reason": "Three CRITICAL and one HIGH risk open with no verified closure", "evidence": ["E01", "E02", "E03", "E04", "E05", "E07"], "risks": ["RK01", "RK02", "RK03", "RK04"]},
      "C01": {"status": "FAIL", "reason": "With minISR=2 and RF=2, losing one broker rejects acks=all writes to the partitions it hosted", "evidence": ["E01", "E05"], "risks": ["RK01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and the controller quorum are in a single AZ", "evidence": ["E02"], "risks": ["RK02"]},
      "C03": {"status": "UNKNOWN", "reason": "Reasoning is incomplete (minISR=2, not acks=all, guarantees two copies); unclean.leader.election.enable and tests are absent; RK04 covers double loss, not single-broker loss", "evidence": ["E01", "E03", "E07", "E08"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "CONTRADICTED", "E03": "VERIFIED", "E04": "CONTRADICTED", "E05": "CONTRADICTED", "E06": "DOCUMENTED", "E07": "DOCUMENTED", "E08": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 5, "reason": "KRaft layout and idempotent producer settings confirmed; exact version and support range missing", "evidence": ["E01", "E08"]},
      "security": {"points": 0, "reason": "No security design", "evidence": ["E08"]},
      "reliability": {"points": 0, "reason": "R1 violated; no restore test for R3; instance-store data is volatile", "evidence": ["E02", "E03", "E05", "E07"]},
      "operations": {"points": 0, "reason": "Every upgrade interrupts writes with no rollback; documented rolling procedure not followed", "evidence": ["E04", "E06"]},
      "performance": {"points": 0, "reason": "No throughput or latency measurements", "evidence": ["E08"]},
      "impact": {"points": 0, "reason": "No change history; planned write outage on every upgrade", "evidence": ["E04", "E08"]},
      "cost": {"points": 0, "reason": "No cost evidence", "evidence": ["E08"]},
      "testability": {"points": 1, "reason": "Claim IDs and configuration are inspectable; no tests or mapping", "evidence": ["E01", "E08"]}
    }
  },
  "risks": {
    "RK01": {"severity": "CRITICAL", "description": "Loss of any one broker drops ISR to 1 for partitions it hosted (RF=2, minISR=2); acks=all writes to them are rejected. Violates R1, contradicts C01.", "status": "OPEN"},
    "RK02": {"severity": "CRITICAL", "description": "All brokers and KRaft controllers in eu-west-1a; an AZ outage stops all writes and the controller quorum. Violates R1, contradicts C02.", "status": "OPEN"},
    "RK03": {"severity": "CRITICAL", "description": "Upgrade stops all brokers at once: planned write outage on every upgrade, with no rollback path. Violates R2.", "status": "OPEN"},
    "RK04": {"severity": "HIGH", "description": "Instance-store logs + single AZ + RF=2 give a correlated-failure path where acknowledged events could be lost (R3); conditional on losing both replica hosts together.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

이 판정은 설계에 대한 판단일 뿐이며, 인프라를 변경하거나 운영해도 된다는 권한은 아닙니다.
