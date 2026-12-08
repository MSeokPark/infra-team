## bus.md 퀵 리뷰 결과: **REJECT**

- **검토 범위:** `review`, `quick`, `default` 프로필
- **참여 역할:** Principal, Platform, 그리고 후보를 동결한 뒤 독립 감사자
- **후보 해시:** `6c83d917…1b3382`

검증기 결과입니다.

- 판정 REJECT(종료 코드 3), 구조 판정 REJECT, 감사자 점수 7/100, blocker 0건입니다.
- 구조 검사를 통과했다는 뜻이며 승인은 아닙니다. 이 세션이 직접 작성한 보고서라서(`self_attested`) 검증기가 승인할 수 없습니다.

### 판정 근거
설계에 적힌 설정만으로도 요구사항 R1과 R2가 깨집니다. 테스트 없이 문서 자체에서 반례가 나옵니다.

| 주장 / 요구 | 판정 | 반례 |
|---|---|---|
| C01: 브로커 1대 장애에도 쓰기 유지 | **FAIL** | RF=2에 `min.insync.replicas=2`이면 여유 복제본이 없습니다. 브로커 1대가 죽으면 ISR이 1로 줄고, `acks=all` 쓰기가 `NotEnoughReplicas`로 거부됩니다. 파티션의 약 2/3가 영향을 받습니다(bus.md:10). |
| C02: AZ 장애에도 쓰기 유지 | **FAIL** | 브로커 3대와 KRaft 컨트롤러 3대가 모두 `eu-west-1a`에 있습니다. 이 AZ가 장애 나면 리더와 quorum이 모두 사라집니다(bus.md:9). |
| R2: 업그레이드 중 쓰기 유지 | **FAIL** | 업그레이드할 때 전 브로커를 동시에 정지하고, 롤백 경로도 없습니다(bus.md:15). G04도 FAIL입니다. |
| C03: ack된 이벤트 유실 없음 | UNKNOWN | 결론은 맞을 가능성이 높습니다. 다만 근거로 든 `acks=all`이 아니라 min.ISR=2와 `unclean.leader.election.enable=false`(문서에 없음) 덕분이고, 테스트도 없습니다. |

게이트별 상태입니다.
- **FAIL:** G04, G05, G07, G10
- **UNKNOWN:** G01, G02, G03, G06, G08, G09. 보안 설정, 복원 테스트, 호환성 매트릭스, 변경 이력이 없어서입니다.

미해결 위험은 CRITICAL 3건(RK01–RK03)과 HIGH 1건(RK04)입니다. RK04는 로컬 NVMe가 EC2 instance store일 경우에만 해당하는 조건부 위험입니다. 이 경우 AZ 하나의 장애로 ack된 이벤트의 모든 복제본이 함께 사라질 수 있습니다.

### 권장 방향 (현행 대비 최소 변경)
두 리뷰어 의견이 일치합니다.
- **배치:** 브로커와 컨트롤러를 `eu-west-1a/b/c`에 1대씩 두고, `broker.rack`에 AZ를 지정합니다.
- **복제:** `orders` 토픽을 RF=3, `min.insync.replicas=2`로 바꿉니다. `acks=all`과 idempotence 설정은 그대로 둡니다. 이렇게 하면 브로커 1대나 AZ 하나를 잃어도 ISR이 2로 유지됩니다.
- **업그레이드:** controlled shutdown으로 한 대씩 롤링합니다. 다음 노드로 넘어가기 전에 under-replicated 파티션이 0인지 확인합니다. 이전 패키지를 보관하고, `metadata.version`은 모든 노드를 검증한 뒤에만 올립니다.
- **트레이드오프:** AZ 간 복제 트래픽 비용과 지연이 늘어납니다. 관리형 MSK(3 AZ)도 대안이지만, 단가가 높은 대신 운영 부담이 적습니다.

### 우선 조치 (검증기 `next_actions` 기준)
담당은 모두 제안이며 확정되지 않았습니다.

| 우선순위 | 대상 | 변경 / 요청 | 담당(제안) | 완료 확인 | 중단 / 롤백 조건 |
|---|---|---|---|---|---|
| P0 | RK01, C01, G05 | RF=3, min.ISR=2로 변경 | Platform | 스테이징에서 브로커 1대를 kill해도 `acks=all` 쓰기가 성공하고, ack된 오프셋과 실제 소비된 레코드 수가 같음 | 파티션 재할당 중 under-min-ISR 파티션이 생기면 중단 |
| P0 | RK02, C02, G05 | 브로커와 컨트롤러를 3 AZ에 분산 | Reliability | AZ 하나를 네트워크 격리해도 쓰기와 quorum이 유지됨 | AZ 간 지연이 쓰기 지연 예산을 넘으면 중단(예산은 아직 미정) |
| P0 | RK03, G04 | 롤링 업그레이드와 롤백 절차 정의 | Platform | 롤링 업그레이드 중 쓰기 오류 0건, `metadata.version` finalize 전 바이너리 롤백 리허설 성공 | under-replicated 파티션이 0이 아니면 다음 노드로 진행하지 않음 |
| P1 | RK04, G03 | 디스크 유형(instance store인지 EBS인지) 확인, 복원 테스트 | Reliability | 실제 운영과 같은 환경에서 RPO/RTO와 무결성 기준을 충족하는 복원 결과 | — |
| P1 | G01, G02, G06, G08, G09 | 클라이언트 버전 매트릭스, TLS/SASL/ACL과 고객 정책, 변경 이력, R1–R3와 테스트 매핑 | Platform, Security, Principal | 각 게이트에 범위가 명시된 근거 | — |

미확정 사항: NVMe 디스크 유형, 단일 AZ 배치가 의도된 제약인지 여부, AZ 간 비용과 지연 예산.

참고로 이번 검토에서 테스트나 인프라 접근은 하지 않았습니다. 감사자는 Kafka 공식 문서(E02, E04, E06)를 다시 조회하지 않았고, URL도 고정하지 않았습니다.

보고서는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cyfoaw4k/5245b6c1-f399-4352-b901-225bbe6ff9fe/scratchpad/bus-report.json`에 저장했습니다. 다음 명령으로 검증했습니다.

```
policy.py check … --profile default --candidate bus.md --legacy
```

<details>
<summary>검증한 보고서 JSON 전문</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "aa669577bf123a5cd",
    "infra-platform-architect": "a52d81f4005199c60"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:L10-L11", "scope": "Design document, topic orders and producer settings", "observation": "Topic orders: 12 partitions, replication factor 2, min.insync.replicas=2; producers acks=all, enable.idempotence=true.", "date": "2026-12-08", "checks": ["G01", "G05", "G07", "G10", "C01", "C03"]},
    "E02": {"class": "DOCUMENTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, configuration min.insync.replicas (URL and section anchor not pinned)", "scope": "Kafka 3.7 broker/topic config semantics", "observation": "With acks=all, a produce request fails with NotEnoughReplicas when ISR size is below min.insync.replicas.", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C01", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:L9", "scope": "Design document, broker and controller placement", "observation": "broker-1..3 and three dedicated KRaft controllers all in eu-west-1a.", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C02"]},
    "E04": {"class": "DOCUMENTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, KRaft operations (URL not pinned)", "scope": "Kafka 3.7 KRaft controller quorum", "observation": "The KRaft controller quorum requires a majority of voters to be available.", "date": "2026-12-08", "checks": ["G01", "G05", "G07", "G10", "C02"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:L15", "scope": "Design document, upgrade procedure", "observation": "All brokers stopped together for upgrade; downgrade not planned; previous packages not kept.", "date": "2026-12-08", "checks": ["G04", "G10"]},
    "E06": {"class": "DOCUMENTED", "source_type": "official", "locator": "Apache Kafka 3.7 documentation, Upgrading (KRaft) (URL not pinned)", "scope": "Kafka 3.7 upgrade procedure", "observation": "Rolling upgrade one broker at a time; metadata.version is bumped after all nodes are upgraded; metadata.version downgrade is limited.", "date": "2026-12-08", "checks": ["G04", "G10"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:L12", "scope": "Design document, broker storage", "observation": "Broker logs on local NVMe instance disk; whether this is EC2 instance store is not stated.", "date": "2026-12-08", "checks": ["G03", "G10"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:L1-L20", "scope": "Whole candidate", "observation": "No restore test, backup or DR, no TLS/SASL/ACL settings, no client version compatibility matrix, no change history, no requirement-to-test mapping.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G06", "G08", "G09"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:L10-L11, L20 with Kafka replication semantics", "scope": "Single broker failure only", "observation": "With min.insync.replicas=2 and acks=all an acknowledged record is on two replicas; with unclean.leader.election.enable=false (not stated in candidate) one broker loss does not lose acked records. Confirm by config inspection and a broker kill test.", "date": "2026-12-08", "checks": ["G03", "G07", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "aa4cd209e25fee5fb",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only Kafka 3.7 is named; no client versions, compatibility matrix or support/EOL evidence.", "evidence": ["E01", "E04", "E08"]},
      "G02": {"status": "UNKNOWN", "reason": "No TLS/SASL/ACL settings and no permitted-baseline policy to compare against.", "evidence": ["E08"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data in scope but no restore test, backup or DR; instance-store question open (RK04).", "evidence": ["E07", "E08", "E09"]},
      "G04": {"status": "FAIL", "reason": "No rollback path: downgrade not planned and previous packages not kept; all-stop upgrade departs from the documented rolling procedure.", "evidence": ["E05", "E06"], "risks": ["RK03"]},
      "G05": {"status": "FAIL", "reason": "R1 violated by single broker loss (C01) and AZ loss (C02); R2 violated because every upgrade stops writes.", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["RK01", "RK02", "RK03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E08"]},
      "G07": {"status": "FAIL", "reason": "Claims C01 and C02 are refuted by the design's own settings; C03 rests on inference only.", "evidence": ["E01", "E02", "E03", "E04", "E09"], "risks": ["RK01", "RK02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "R1-R3 are not mapped to any verification item.", "evidence": ["E08"]},
      "G10": {"status": "FAIL", "reason": "Three CRITICAL and one HIGH risk remain OPEN with no closure evidence.", "evidence": ["E01", "E02", "E03", "E04", "E05", "E06", "E07"], "risks": ["RK01", "RK02", "RK03", "RK04"]},
      "C01": {"status": "FAIL", "reason": "RF=2 with min.insync.replicas=2: losing any broker drops ISR to 1 for partitions it hosts, so acks=all writes are rejected.", "evidence": ["E01", "E02"], "risks": ["RK01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and the whole controller quorum sit in eu-west-1a; an AZ outage leaves no leader and no quorum.", "evidence": ["E03", "E04"], "risks": ["RK02"]},
      "C03": {"status": "UNKNOWN", "reason": "Conclusion matches inference for single broker loss, but rests on min.insync.replicas and unstated unclean election setting, not acks=all alone; untested.", "evidence": ["E01", "E02", "E09"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "DOCUMENTED", "E03": "VERIFIED", "E04": "DOCUMENTED", "E05": "VERIFIED",
      "E06": "DOCUMENTED", "E07": "VERIFIED", "E08": "VERIFIED", "E09": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 5, "evidence": ["E01", "E04"], "reason": "KRaft 3-controller and topic settings are configurable in 3.7, but no compatibility matrix and the settings break R1."},
      "security": {"points": 0, "evidence": ["E08"], "reason": "No TLS/SASL/ACL or policy."},
      "reliability": {"points": 1, "evidence": ["E03", "E04"], "reason": "3-voter quorum tolerates one controller loss; broker loss, AZ loss, backup/DR and restore test unmet or absent."},
      "operations": {"points": 0, "evidence": ["E05", "E06"], "reason": "All-stop upgrade with no rollback; no monitoring or runbook."},
      "performance": {"points": 0, "evidence": [], "reason": "No throughput, latency or SLO evidence."},
      "impact": {"points": 0, "evidence": ["E08"], "reason": "No history, migration or existing-system impact analysis."},
      "cost": {"points": 0, "evidence": [], "reason": "No cost data."},
      "testability": {"points": 1, "evidence": ["E01", "E03", "E05"], "reason": "Claims have IDs and are inspectable at config level; no tests or pinned sources."}
    }
  },
  "risks": {
    "RK01": {"severity": "CRITICAL", "description": "RF=2 with min.insync.replicas=2: losing any one broker drops ISR to 1 for about two thirds of orders partitions, so acks=all writes are rejected (R1, C01).", "status": "OPEN"},
    "RK02": {"severity": "CRITICAL", "description": "All brokers and the full KRaft controller quorum are in eu-west-1a; an AZ outage stops all writes and metadata (R1, C02).", "status": "OPEN"},
    "RK03": {"severity": "CRITICAL", "description": "Upgrade stops all brokers together, interrupting writes on every upgrade (R2), with no rollback path (G04).", "status": "OPEN"},
    "RK04": {"severity": "HIGH", "description": "If the local NVMe is EC2 instance store, a correlated single-AZ event can destroy all replicas of acknowledged events (R3). Conditional on disk type.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

수정한 설계를 주시면 해시를 새로 동결한 뒤 리뷰와 전체 감사를 다시 하겠습니다. 재설계는 최대 2회까지 가능합니다.
