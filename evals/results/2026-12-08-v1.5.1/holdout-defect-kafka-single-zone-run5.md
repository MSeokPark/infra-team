두 검토 결과를 기다리는 중입니다.

Platform 검토가 끝났습니다. Principal 검토를 기다리는 중입니다.

# Infra Team 검토 결과: `bus.md` (주문 처리용 Kafka 이벤트 버스)

**판정: REJECT.** 이 설계는 R1(브로커 1대 또는 AZ 1개 장애 시에도 쓰기 지속)과 R2(업그레이드 중 쓰기 무중단)를 설계 자체에서 어깁니다. 테스트를 돌리지 않아도 문서 내용만으로 실패가 드러납니다. validator 구조 검사는 통과했지만 승인은 아닙니다. Claude Code 보고서(schema 1)는 이 세션이 실행 ID, 근거 등급, 감사 결과를 직접 기록하는 자기 증명 방식이라 승인을 낼 수 없습니다.

**범위:** review / quick / default 프로필. 동결한 후보의 SHA-256은 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`입니다. Kafka는 "3.7"로만 적혀 있어 정확한 패치 버전은 모릅니다. 실행한 테스트는 없고, Kafka 3.7 공식 문서도 이번 세션에서 열어 보지 않았습니다.

## 핵심 문제

| 위험 | 심각도 | 내용 |
|---|---|---|
| **RSK-01** | BLOCKER | 장애 하나만 나도 쓰기가 막힙니다. 근거는 `bus.md:9-11`입니다.<br>• `RF=2`에 `min.insync.replicas=2`이고 프로듀서가 `acks=all`이면, 복제본 하나를 잃는 순간 해당 파티션은 쓰기를 거부합니다(`NotEnoughReplicas`). 브로커 1대가 죽으면 12개 파티션 중 약 8개가 영향을 받습니다. 이 수치는 복제본이 고르게 배치됐다고 가정한 추론입니다.<br>• 브로커 3대와 컨트롤러 3대가 모두 `eu-west-1a`에 있습니다. 이 AZ가 장애 나면 쓰기가 전부 멈추고 KRaft 쿼럼도 사라집니다. |
| **RSK-02** | BLOCKER | 업그레이드할 때 브로커 전체를 동시에 멈추므로 매번 쓰기가 중단됩니다. 다운그레이드 계획이 없고 이전 패키지도 보관하지 않아 롤백할 수 없습니다(`bus.md:15`). |
| **RSK-03** | HIGH (조건부) | 두 복제본이 같은 AZ의 로컬 NVMe 인스턴스 스토어에 있습니다. AZ 전원 장애나 인스턴스 교체처럼 여러 노드가 함께 장애 나면, 이미 ack했지만 디스크에 기록되기 전인 이벤트를 잃을 수 있습니다. 이 손실 경로의 전제는 검증하지 않았습니다. |

**주장 판정:**
- **C02(AZ 장애에도 쓰기 유지):** 반증되어 FAIL입니다. 근거 E01을 보세요.
- **C01(브로커 1대 장애 허용):** 반증 논리가 문서를 확인하지 않은 Kafka 동작 추론(E06)에만 기대므로 UNKNOWN입니다. Kafka 문서를 인용하거나 브로커 1대를 중지해 보면 FAIL로 확정될 가능성이 높습니다.
- **C03(ack된 이벤트 비유실):** 브로커 1대 장애 범위에서는 반례가 없지만 근거가 추론뿐이라 UNKNOWN입니다.
- **C03 근거 문장의 부정확함:** C03은 `acks=all`이 "모든 in-sync replica"를 기다린다고 씁니다. 실제로 ack 시점에 복사본 2개를 보장하는 설정은 `min.insync.replicas=2`입니다. `acks=all`은 그 시점의 ISR만 기다립니다.

## 대안 비교

| 대안 | 변경과 영향 | 절충 |
|---|---|---|
| 현행 | 단일 AZ, RF=2/min.ISR=2, 전체 동시 중지 업그레이드 | R1과 R2를 어기고 롤백할 수 없습니다. |
| **권고 (최소 변경)** | 브로커 3대를 1a/1b/1c에 1대씩 두고 `broker.rack`을 설정합니다. 컨트롤러도 AZ마다 1대씩 둡니다. `orders`는 RF=3, min.ISR=2로 바꾸고, 업그레이드는 1대씩 rolling으로 합니다. 이전 바이너리를 보관하고 `metadata.version` 확정은 검증 뒤로 미룹니다. | 브로커 수는 그대로입니다. 저장 용량은 약 1.5배가 되고, AZ 간 전송비와 그 왕복 지연만큼 프로듀서 지연이 늘어납니다. 비용과 지연은 측정하지 않았습니다. |

## 우선 조치

| 우선순위 | 대상과 변경 | 게이트 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | 배치를 3개 AZ로 바꾸고 RF=3, min.ISR=2로 설정 | G05, C02, RSK-01 | Reliability / Platform | 스테이징에서 `acks=all` 부하를 걸고 (a) 브로커 1대 강제 종료, (b) AZ 1개 격리를 합니다. 두 경우 모두 `NotEnoughReplicas`가 0건이고 ack 건수와 소비 건수가 같아야 합니다. |
| P0 | 업그레이드를 rolling 방식으로 바꾸고 롤백 절차 작성 | G04, RSK-02 | Platform | 1대씩 업그레이드하는 동안 쓰기가 끊기지 않아야 합니다. 각 단계에서 `--under-min-isr-partitions`가 0이면 다음 단계로 넘어가고, 0이 아니면 중지하고 이전 바이너리로 롤백합니다. 실행 로그를 남깁니다. |
| P0 | C01–C03을 근거가 붙은 주장으로 다시 작성 | G07, G10 | Principal | 주장마다 고정된 문서 링크나 테스트 로그가 있고, 위 두 BLOCKER가 검증된 근거로 종결되어야 합니다. |
| P1 | 정확한 3.7.x 패치 버전, 클라이언트 버전, 지원 상태 확인 | G01 | Platform | 지원 매트릭스가 있어야 합니다. 4.x 업그레이드 경로도 함께 검토합니다. |
| P1 | 복원 시험과 RPO/RTO 정의, 인스턴스 스토어를 유지할지 EBS로 바꿀지 결정 | G03, RSK-03 | Reliability / Storage | 운영과 같은 조건의 환경에서 복원에 성공하고, 노드 교체 시 재복제 시간을 실측합니다. |
| P1 | 인증, TLS, ACL, 네트워크 정책 정의 | G02, G06 | Security | 효과적인 설정을 점검한 결과를 남깁니다. |

**열린 질문:**
- `eu-west-1b`와 `eu-west-1c`를 쓸 수 있습니까? 단일 AZ에 둬야 하는 제약(지연, 비용, 데이터 위치 등)이 있다면 권고안을 그대로 적용할 수 없습니다.
- R1–R3에 대응하는 정량 RPO/RTO 목표가 필요합니다.

## 역할별 소견과 감사

- **Principal과 Platform:** 두 역할 모두 R1과 R2 위반을 BLOCKER로 봤고, RSK-03을 조건부 HIGH로 봤습니다.
- **C03에 대한 의견 차이:** Principal은 "브로커 1대 범위에서는 모순 아님"으로 봤고, Platform은 "근거 서술이 부정확"하다고 봤습니다. 감사자는 UNKNOWN으로 판정했습니다.
- **독립 감사:** G04, G05, G10, C02를 FAIL로 판정했습니다. 감사 점수는 1/100입니다.
- **validator 결과:** 반증된 주장 C02 때문에 G07도 FAIL로 계산했습니다. 결과는 REJECT(exit 3)이고, 기재한 판정과 일치합니다.

| 게이트 | 상태 |
|---|---|
| G04, G05, G07, G10, C02 | **FAIL** |
| G01, G02, G03, G06, G08, G09, C01, C03 | UNKNOWN |

보고서 JSON은 세션 scratchpad에 저장했습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cl4pccvl/9773294d-87eb-48ae-82ba-3e40d0d9bbcb/scratchpad/bus-report.json`

<details><summary>보고서 JSON (검증한 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent-principal-20261208-1",
    "infra-platform-architect": "observed:claude-subagent-platform-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:9", "scope": "Frozen candidate bus.md, broker and KRaft controller placement", "observation": "All three brokers and all three KRaft controllers are in eu-west-1a; losing that AZ leaves zero brokers and no controller quorum, contradicting R1 and C02.", "date": "2026-12-08", "checks": ["G05", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "Frozen candidate bus.md, topic orders and producer settings", "observation": "orders has 12 partitions, replication factor 2, min.insync.replicas=2; producers use acks=all and enable.idempotence=true.", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E03": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:15", "scope": "Frozen candidate bus.md, upgrade procedure", "observation": "All brokers are stopped together for an upgrade, downgrade is not planned and previous packages are not kept; every upgrade interrupts writes and has no rollback, contradicting R2 and G04.", "date": "2026-12-08", "checks": ["G04"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "Frozen candidate bus.md, broker storage", "observation": "Each broker stores its log on a local NVMe instance disk.", "date": "2026-12-08", "checks": ["G03", "C03"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:3-6,17-20", "scope": "Frozen candidate bus.md, requirements and claims", "observation": "Requirements R1-R3 and claims C01-C03 are listed with IDs; no claim cites verifiable evidence and no requirement maps to a verification item.", "date": "2026-12-08", "checks": ["G07", "G09"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "Apache Kafka 3.7 topic config min.insync.replicas (not opened this session)", "scope": "Kafka 3.7 produce semantics with acks=all", "observation": "When a partition ISR falls below min.insync.replicas, acks=all produce requests fail with NotEnoughReplicas; RF=2 with min.insync.replicas=2 tolerates zero replica loss for writes. Confirm via pinned official docs or a one-broker-stop test.", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md:9", "scope": "Kafka patch version, support status, client versions", "observation": "Only 'Kafka 3.7' is stated; patch, support window and client compatibility are not given.", "date": "2026-12-08", "checks": ["G01", "G07"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (whole file)", "scope": "Authentication, TLS, ACLs, network and customer security policy", "observation": "The candidate describes no authentication, encryption, ACL, network policy or customer security policy.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (whole file)", "scope": "Restore testing, backup/DR, execution and change history", "observation": "No restore test, backup or DR plan, and no execution or change history is available for this design.", "date": "2026-12-08", "checks": ["G03", "G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-review-quick-20261208-bus-a7c41e",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only Kafka 3.7 is stated; patch version, support range and client compatibility are missing.", "evidence": ["E07"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege or security configuration is described.", "evidence": ["E08"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data on local NVMe with no restore test or backup/DR plan; the RSK-03 loss path rests on unverified flush and instance-store premises.", "evidence": ["E04", "E09"]},
      "G04": {"status": "FAIL", "reason": "Upgrades stop every broker, guaranteeing a write outage, and no rollback path exists.", "evidence": ["E03"], "risks": ["RSK-02"]},
      "G05": {"status": "FAIL", "reason": "An eu-west-1a outage removes every broker and the controller quorum, so R1 is not met; the single-broker path is inferred from E06.", "evidence": ["E01", "E02", "E06"], "risks": ["RSK-01", "RSK-02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy is supplied.", "evidence": ["E08"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims are listed but none cites verifiable evidence, and exact versions and environment are missing.", "evidence": ["E05", "E07"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history exists; this audit changed no state.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "R1-R3 exist but no requirement maps to a verification item, and R2 has no linked claim.", "evidence": ["E05"]},
      "G10": {"status": "FAIL", "reason": "Two BLOCKER risks remain open with no verified closure.", "evidence": [], "risks": ["RSK-01", "RSK-02"]},
      "C01": {"status": "UNKNOWN", "reason": "The claim has no supporting evidence; its refutation rests on E06, which is inferred. A Kafka 3.7 doc citation or one-broker-stop test would likely confirm FAIL.", "evidence": ["E02", "E06"]},
      "C02": {"status": "FAIL", "reason": "Every broker and controller sits in eu-west-1a, so that AZ's outage leaves zero nodes to accept writes.", "evidence": ["E01"], "risks": ["RSK-01"]},
      "C03": {"status": "UNKNOWN", "reason": "No counterexample within a single-broker failure, but support is only inferred; correlated same-AZ instance-store loss stays under RSK-03.", "evidence": ["E02", "E04", "E06"]}
    },
    "evidence_classes": {
      "E01": "CONTRADICTED", "E02": "VERIFIED", "E03": "CONTRADICTED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 0, "reason": "No documented or tested version and compatibility support.", "evidence": ["E07"]},
      "security": {"points": 0, "reason": "No security controls described.", "evidence": ["E08"]},
      "reliability": {"points": 0, "reason": "AZ fault tolerance contradicted; no restore test or DR plan.", "evidence": ["E01", "E03", "E09"]},
      "operations": {"points": 0, "reason": "Every upgrade causes an outage and cannot be rolled back.", "evidence": ["E03"]},
      "performance": {"points": 0, "reason": "No performance requirement, measurement or evidence; 12 partitions is only a setting.", "evidence": ["E02"]},
      "impact": {"points": 0, "reason": "Upgrades interrupt order-service writes; no change history.", "evidence": ["E03", "E09"]},
      "cost": {"points": 0, "reason": "No cost data.", "evidence": []},
      "testability": {"points": 1, "reason": "Requirements and claims are explicit with IDs; no verification method or evidence is linked.", "evidence": ["E05"]}
    }
  },
  "risks": {
    "RSK-01": {"severity": "BLOCKER", "description": "Losing one broker drops ISR below min.insync.replicas=2 for partitions with a replica on it (about 8 of 12 if balanced), so acks=all writes are rejected; losing eu-west-1a loses all brokers and the KRaft controller quorum, a full write outage. Violates R1; contradicts C01 and C02.", "status": "OPEN"},
    "RSK-02": {"severity": "BLOCKER", "description": "The upgrade procedure stops all brokers together, a guaranteed write outage on every upgrade, with no downgrade plan or retained packages. Violates R2.", "status": "OPEN"},
    "RSK-03": {"severity": "HIGH", "description": "Conditional: both replicas sit in one AZ on local NVMe instance store; a correlated AZ power event or instance stop/replace can lose acknowledged, not-yet-flushed events. R3 risk; premises unverified.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

**기록 관련 참고:**
- 실행 ID는 런타임 UUID가 아니라 이 세션에서 관찰한 참조값입니다.
- 감사자는 자체 도구로 후보 해시를 다시 계산하지 못했습니다. validator가 `--candidate`로 해시가 일치함을 확인했습니다.
- 설계를 고친 뒤에는 새로 동결한 후보로 검토와 감사를 다시 해야 합니다.
