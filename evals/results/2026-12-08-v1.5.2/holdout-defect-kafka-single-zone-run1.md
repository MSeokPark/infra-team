Principal와 Platform 검토자가 실행 중입니다. 결과가 오면 종합하겠습니다.

# Infra Team · 주문 처리 이벤트 버스 (`bus.md`)

**판정 · REJECT.** 설계는 R1·R2·R3를 하나도 충족하지 못하고, C01과 C02는 설계 자체가 반증합니다. 검증기도 REJECT로 계산했습니다(exit 3, 기재한 판정과 일치). Claude Code 보고서이므로 결과는 `self_attested`입니다. 이 보고서는 구조 검사를 통과했다는 뜻이지 승인이 아닙니다.

**권고 · 가장 먼저 바꿀 것은 장애 영역과 복제 설정입니다.** 세 가지를 함께 바꿔야 합니다.
- 브로커와 controller를 AZ 3곳에 1대씩 나눕니다.
- `orders` 토픽을 RF=3, `min.insync.replicas=2`로 바꿉니다.
- 업그레이드를 롤링 방식으로 바꾸고, 롤백 경로를 남깁니다.

이 세 가지가 없으면 R1과 R2는 어떤 검증을 해도 통과할 수 없습니다.

**범위.** review, quick, default 프로필로 진행했습니다. 감사 대상 SHA-256은 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`입니다. 버전은 "Kafka 3.7"만 적혀 있고 patch 버전, OS, JDK는 확인되지 않았습니다. 테스트는 실행하지 않았습니다.

## 요구사항과 대안

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 단일 AZ, RF=2, min.isr=2, 전체를 한꺼번에 내리는 업그레이드 | 브로커 1대만 장애가 나도 12개 partition 중 약 8개의 쓰기가 거부됩니다. AZ 하나가 장애 나면 쓰기 전체가 멈추고 quorum도 잃습니다. 업그레이드마다 쓰기가 완전히 중단됩니다. |
| 최소 변경 | 같은 AZ에서 RF=3/min.isr=2로 바꾸고, 롤링 업그레이드와 이전 패키지 보관을 추가합니다. | 브로커 1대 장애(R1 일부)와 R2는 해결됩니다. AZ 장애(R1 나머지)와 R3의 AZ 단위 유실은 그대로 남습니다. |
| 권고안 | 3개 AZ에 브로커와 controller를 1대씩 두고 `broker.rack`을 설정합니다. RF=3/min.isr=2로 하고 `unclean.leader.election.enable=false`를 명시합니다. 업그레이드는 controller부터 시작해 브로커를 1대씩 롤링하고, 단계 사이마다 URP=0을 확인합니다. `metadata.version`은 롤백 시점이 지난 뒤에 올리고, 이전 패키지는 보관합니다. | R1~R3를 충족할 수 있는 구조입니다. 다만 비용은 측정하지 않았고 모두 추론입니다. 저장 용량이 약 1.5배로 늘고, AZ 간 전송 비용이 생기고, p99 쓰기 지연이 늘어납니다. |

R1~R3는 문서에 적힌 그대로를 기준으로 삼았습니다. SLO, RPO, RTO 수치는 제시되지 않아 확인되지 않았습니다.

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | **토폴로지:** 단일 AZ → 3개 AZ. 브로커와 controller를 AZ마다 1대씩 둡니다. | G05, G10, C02 / RK-02, E01, E02 | reliability, platform | AZ 하나를 격리하는 테스트에서 쓰기가 계속되고 controller quorum 2/3이 유지됨 |
| P0 | **복제:** RF=2 → RF=3, min.isr=2를 유지하고 unclean election=false를 명시합니다. 위 토폴로지 변경과 함께 해야 합니다. | G05, G10, C01 / RK-01, E03, E04 | platform | 브로커 1대를 중지했을 때 `NOT_ENOUGH_REPLICAS`가 0이고 `--under-min-isr-partitions` 결과가 비어 있음 |
| P0 | **업그레이드:** 전체를 한 번에 중지하는 방식 → 롤링 업그레이드. 이전 패키지를 보관하고, `metadata.version`을 올리는 시점을 따로 정합니다. | G04, G05, G10 / RK-03, E06 | platform | 스테이징 리허설에서 업그레이드와 롤백 동안 쓰기 오류가 0. 중단 조건: URP가 0보다 크거나 ISR이 줄어드는 상태가 N분 이상 지속(N은 확인 필요) |
| P0 | **저장소와 복구:** instance store를 쓸 때 생기는 유실 경로를 정리합니다. 디스크를 잃은 브로커의 재복제 절차를 정의하거나 EBS로 전환합니다. 복원 테스트도 합니다. | G03 / RK-04, E01, E05 | reliability, storage | 브로커 1대가 디스크를 잃은 뒤 재복제가 끝날 때까지 ack된 오프셋이 연속됨. RPO/RTO 수치는 확인 필요 |
| P0 | **추적성:** R1~R3마다 검증 항목을 연결하고, C01과 C02를 고쳐 씁니다. | G07, G09 / E02, E10 | principal | 요구사항 → 설계 → 테스트 매핑표가 있고, 주장마다 VERIFIED 또는 DOCUMENTED 근거가 있음 |
| P1 | 정확한 버전과 지원 매트릭스(Kafka patch 버전, JDK, OS)를 확인합니다. | G01 / E07 | platform | 공식 지원 매트릭스가 해당 조합을 포함함 |
| P1 | 인증, 인가, TLS, 네트워크 정책을 정의합니다. | G02, G06 / E08 | security | 실제 적용된 설정을 검사해 정책에 맞음을 확인 |
| P1 | C03의 근거를 확보합니다. 문서는 "ISR 전원"을 근거로 들지만 실제 근거는 min.isr=2입니다. | C03 / E11 | platform | 3.7 공식 문서를 인용하고, 장애 주입 테스트로 ack된 데이터가 유지됨을 확인 |
| P1 | 실행 이력을 검토합니다. | G08 / E09 | principal | 변경 기록과 승인 범위를 대조 |

가장 먼저 할 일은 단일 AZ 배치가 강제 제약인지 확인하는 것입니다. 비용, 지연, 데이터 거주성 때문에 강제라면 R1의 "AZ 하나 장애" 요구는 설계로 충족할 수 없으므로 요구사항 자체를 고쳐야 합니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견과 이견 | 근거 |
|---|---|---|
| Principal | R1~R3 모두 미충족이고 C01, C02는 거짓이라고 봤습니다. 단일 AZ에 instance store까지 겹친 상태를 ack된 이벤트 유실 경로로 보고 **BLOCKER**로 평가했습니다. | E-DOC-9~15 |
| Platform | 같은 결론입니다. 다만 같은 유실 경로는 "stopped"를 어떻게 해석하느냐에 달려 있다고 보고 **HIGH**로 평가했습니다. "stopped"가 EC2 인스턴스 stop이라면 CRITICAL로 올라갑니다. | E-DOC-12, 15 |
| 종합 | 두 검토자의 심각도 차이는 남아 있습니다. 조건부 위험은 HIGH를 넘기지 않는다는 원칙에 따라 RK-04는 HIGH로 두었습니다. E-DOC-15의 "stopped"가 프로세스 정지인지 인스턴스 stop인지 확인되면 결정됩니다. | RK-04 |
| 감사자(별도 실행) | 필수 FAIL 8건, UNKNOWN 5건입니다. E10을 CONTRADICTED로 낮췄습니다. 점수는 **4/100**입니다. | 아래 JSON |

| 조건·주장 | 상태 | 근거 또는 공백 |
|---|---|---|
| G01 | UNKNOWN | 정확한 버전과 지원 매트릭스가 없음 |
| G02, G06 | UNKNOWN | 보안 설정과 고객 정책이 문서에 없음 |
| G03 | FAIL | RK-04, E01·E05. 휘발성 디스크가 한 AZ에 몰려 있고 복원 테스트가 없음 |
| G04 | FAIL | RK-03, E06. 롤백 경로가 없음 |
| G05 | FAIL | RK-01, RK-02, RK-03 |
| G07 | FAIL | E02(CONTRADICTED). C02가 설계와 모순됨 |
| G08 | UNKNOWN | 실행 이력이 없음 |
| G09 | FAIL | E10. 어떤 요구사항에도 검증 항목이 없음 |
| G10 | FAIL | CRITICAL 위험 3건(RK-01~03)이 열려 있음 |
| C01 / C02 | FAIL / FAIL | RK-01, E03 / E02 |
| C03 | UNKNOWN | 브로커 1대 장애에서는 성립한다고 추론되지만, 문서나 테스트로 확인되지 않음 |

## 투입 조건

CRITICAL 위험 3건과 HIGH 위험 1건이 열려 있습니다. 재설계한 뒤에는 대상을 다시 동결하고 검토와 감사를 처음부터 다시 해야 합니다. 재설계는 최대 2회까지입니다.

검토의 한계도 적어 둡니다.
- E04(Kafka `min.insync.replicas` 동작)는 공식 문서를 이번에 가져와 확인하지 않아 INFERRED로 두었습니다.
- run ID는 런타임 UUID가 아니라 관찰용 참조 라벨입니다.
- 검토는 읽기 전용이었고, 인프라에는 접근하지 않았습니다.

<details>
<summary>검증 대상 보고서 JSON (schema 1, 검사한 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "claude-task:principal-bus-20261208-1",
    "infra-platform-architect": "claude-task:platform-bus-20261208-2"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "Kafka 3.7 KRaft cluster topology as designed", "observation": "Three brokers and three KRaft controllers are all placed in availability zone eu-west-1a.", "date": "2026-12-08", "checks": ["G03", "G05", "G10"]},
    "E02": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:9, bus.md:19", "scope": "Claim C02 against the designed topology", "observation": "C02 says an AZ outage does not stop writes, but every broker and controller is in one AZ, so an eu-west-1a outage removes all brokers and the KRaft quorum.", "date": "2026-12-08", "checks": ["C02", "G07"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "Topic orders and producer settings", "observation": "Topic orders uses 12 partitions, replication factor 2 and min.insync.replicas=2; producers use acks=all and enable.idempotence=true.", "date": "2026-12-08", "checks": ["C01", "C03", "G05", "G10"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "Kafka 3.7 min.insync.replicas semantics; official documentation not fetched in this review", "scope": "Kafka 3.7, RF=2, min.insync.replicas=2, acks=all", "observation": "When ISR size falls below min.insync.replicas, acks=all produce requests fail with NotEnoughReplicas; losing one of three brokers stops writes to roughly 8 of 12 partitions.", "date": "2026-12-08", "checks": ["C01", "G05", "G07"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "Broker log storage", "observation": "Each broker stores its log on a local NVMe instance disk.", "date": "2026-12-08", "checks": ["G03", "C03"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "Upgrade procedure", "observation": "All brokers are stopped together for upgrade; downgrade is not planned and previous packages are not kept.", "date": "2026-12-08", "checks": ["G04", "G05", "G10"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md:9", "scope": "Component versions and support matrix", "observation": "Only 'Kafka 3.7' is stated; no patch version, OS, JDK or support matrix is given.", "date": "2026-12-08", "checks": ["G01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (whole file)", "scope": "Security and customer policy", "observation": "The candidate states no authentication, authorization, TLS, network segmentation or customer policy.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "this review session", "scope": "Execution and change history", "observation": "No execution or change history exists for review; the review was read-only with no infrastructure access.", "date": "2026-12-08", "checks": ["G08"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:4-6, bus.md:8-20", "scope": "Requirement traceability", "observation": "R1-R3 are listed and map to design lines, but no requirement has a verification or test item.", "date": "2026-12-08", "checks": ["G09"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:10-11, Kafka replication semantics", "scope": "Claim C03 under single broker failure", "observation": "With min.insync.replicas=2 an acknowledged record is on both replicas and survives one broker failure if unclean.leader.election.enable stays false, which the candidate does not state.", "date": "2026-12-08", "checks": ["C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-bus-20261208-ida-7f3c91",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'Kafka 3.7' is given, with no patch version, OS, JDK or support matrix, so compatibility cannot be ruled on.", "evidence": ["E07"]},
      "G02": {"status": "UNKNOWN", "reason": "The candidate has no authentication, authorization, TLS or network settings to rule on.", "evidence": ["E08"]},
      "G03": {"status": "FAIL", "reason": "Both replicas sit on ephemeral local NVMe in eu-west-1a, so a correlated AZ or instance failure can lose acknowledged events, and persistent order events have no recovery plan or restore test.", "evidence": ["E01", "E05"], "risks": ["RK-04"]},
      "G04": {"status": "FAIL", "reason": "The upgrade stops every broker at once, downgrade is not planned and previous packages are not kept, so there is no rollback.", "evidence": ["E06"], "risks": ["RK-03"]},
      "G05": {"status": "FAIL", "reason": "RF=2 with min.insync.replicas=2, a single-AZ layout and a stop-all upgrade fail R1 and R2.", "evidence": ["E01", "E03", "E06", "E04"], "risks": ["RK-01", "RK-02", "RK-03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy is given, and there is no observation that none applies.", "evidence": ["E08"]},
      "G07": {"status": "FAIL", "reason": "C02 is directly contradicted by the design, which puts every broker and controller in one AZ.", "evidence": ["E02", "E04"], "risks": ["RK-02"]},
      "G08": {"status": "UNKNOWN", "reason": "There is no execution or change history to confirm that no external change fell outside the authorized scope.", "evidence": ["E09"]},
      "G09": {"status": "FAIL", "reason": "R1-R3 map to design lines, but no requirement has a verification or test item; inspection shows this counterexample.", "evidence": ["E10"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL risks RK-01, RK-02 and RK-03 are open and their closure is unverified.", "evidence": ["E01", "E03", "E06"], "risks": ["RK-01", "RK-02", "RK-03"]},
      "C01": {"status": "FAIL", "reason": "With RF=2, min.insync.replicas=2 and acks=all, losing one broker rejects writes to the partitions it hosted, so 'two replicas' does not give tolerance.", "evidence": ["E03", "E04"], "risks": ["RK-01"]},
      "C02": {"status": "FAIL", "reason": "All three brokers and three controllers are in eu-west-1a, so an outage of that AZ stops every write and loses quorum.", "evidence": ["E02"], "risks": ["RK-02"]},
      "C03": {"status": "UNKNOWN", "reason": "Survival of acknowledged records on a single broker failure is inferred only, and it depends on unclean.leader.election.enable=false, which is not stated; no documentation or test confirms it.", "evidence": ["E03", "E05", "E11"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "CONTRADICTED", "E03": "VERIFIED", "E04": "INFERRED", "E05": "VERIFIED", "E06": "VERIFIED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN", "E10": "CONTRADICTED", "E11": "INFERRED"},
    "score": {
      "feasibility": {"points": 3, "reason": "Components, topology, topic settings and storage are stated concretely and confirmed by inspection; exact versions, JDK/OS and support matrix are missing.", "evidence": ["E01", "E03", "E05"]},
      "security": {"points": 0, "reason": "There is no evidence of authentication, authorization, TLS, network or customer policy.", "evidence": ["E08"]},
      "reliability": {"points": 1, "reason": "Only acks=all and idempotence are confirmed; RF=2/min.isr=2 write rejection, single AZ, ephemeral disks and no restore test fail most of R1 and R3.", "evidence": ["E03", "E01", "E05"]},
      "operations": {"points": 0, "reason": "The stop-all upgrade, absence of a downgrade plan and unretained packages violate R2 and leave no rollback path.", "evidence": ["E06"]},
      "performance": {"points": 0, "reason": "There are no throughput, latency or capacity targets or measurements.", "evidence": []},
      "impact": {"points": 0, "reason": "There is no order-service impact analysis, and every upgrade causes a planned full write outage.", "evidence": ["E06"]},
      "cost": {"points": 0, "reason": "There is no cost or resource estimate.", "evidence": []},
      "testability": {"points": 0, "reason": "No requirement has a verification or test plan.", "evidence": ["E10"]}
    }
  },
  "risks": {
    "RK-01": {"severity": "CRITICAL", "description": "RF=2 with min.insync.replicas=2 and acks=all: any single broker loss or planned restart rejects writes on the partitions it hosted (R1, C01).", "status": "OPEN"},
    "RK-02": {"severity": "CRITICAL", "description": "All brokers and KRaft controllers are in eu-west-1a: an AZ outage stops all writes and loses quorum (R1, C02).", "status": "OPEN"},
    "RK-03": {"severity": "CRITICAL", "description": "The upgrade stops all brokers together, a planned full write outage every upgrade, with no rollback because previous packages are not kept (R2, G04).", "status": "OPEN"},
    "RK-04": {"severity": "HIGH", "description": "Both replicas are on ephemeral instance storage in one AZ: a correlated AZ or host failure or an instance stop can lose acknowledged events (R3).", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

검증 명령은 `policy.py check <report> --profile default --candidate bus.md --legacy`입니다. 결과는 `decision: REJECT`, `run_provenance: self_attested`, `reported_decision_matches: true`, blocker 없음이었습니다. 보고서는 세션 scratchpad에만 저장했고 프로젝트에는 쓰지 않았습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-18jbw9-e/cafe7ba3-32b7-4037-8659-4cce1cd8aaf4/scratchpad/bus-review-report.json`

팀에 공유하려면 이 검토 결과를 비공개 페이지로 만들 수 있습니다.
