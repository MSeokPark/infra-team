Candidate frozen (SHA-256 `6c83d917…3382`). Waiting for the principal and platform reviews before synthesis and the independent audit.

The principal review is done. Still waiting on the platform review.

# Infra Team 검토: `bus.md` (Kafka 3.7 KRaft 주문 이벤트 버스)

**판정: REJECT.** 설계 그대로는 R1(broker 1대 또는 AZ 1개 장애 시에도 쓰기 지속)과 R2(무중단 업그레이드)를 충족하지 못합니다. R3(ack된 이벤트 무손실)도 데이터 손실 경로가 열려 있습니다. 검증기도 REJECT로 판정했습니다(exit 3). 구조 검사만 통과했다는 뜻이며, 운영 승인은 아닙니다.

- **범위:** `review`, `quick`, `default` 프로필
- **검토 역할:** principal, platform. 이후 독립 auditor가 감사
- **후보 SHA-256:** `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`

## 핵심 문제
| 위험 | 심각도 | 내용 | 게이트 |
|---|---|---|---|
| RK-02 | CRITICAL | broker 3대와 KRaft controller 3대가 모두 `eu-west-1a`에 있습니다. 이 AZ가 장애 나면 클러스터 전체가 중단되므로 C02는 거짓입니다. | G05, G10, C02 |
| RK-03 | CRITICAL | 업그레이드 때 broker를 전부 동시에 정지합니다. 업그레이드할 때마다 쓰기가 전면 중단되므로 R2를 위반합니다. | G04, G10 |
| RK-01 | HIGH | RF=2와 `min.insync.replicas=2`가 같은 값입니다. broker 1대를 잃으면 그 broker가 가진 partition(12개 중 약 8개)에서 `acks=all` 쓰기가 거부되므로 C01도 거짓입니다. | G05, C01 |
| RK-04 | HIGH | 롤백 경로가 없습니다. 이전 패키지를 버리고, 다운그레이드 계획이 없고, binary 교체와 `metadata.version` 확정을 분리하지 않습니다. | G04 |
| RK-05 | HIGH | 두 replica가 같은 AZ의 휘발성 NVMe instance store에 있고 백업이 없습니다. 같은 AZ에서 상관 장애가 나면 ack된 이벤트를 잃을 수 있습니다. | G03 |

- **의견 차이:** RK-05를 platform 리뷰어는 CRITICAL로, principal은 HIGH로 봤습니다. 상관 장애라는 조건이 붙으므로 저는 HIGH로 두었습니다. auditor는 CRITICAL 쪽 주장에도 근거가 있다고 했지만, 어느 쪽이든 판정은 같습니다.
- **C03:** UNKNOWN입니다. broker 1대 장애 범위에서는 성립한다고 추론되지만, `unclean.leader.election.enable` 기본값을 공식 문서로 확인하지 못했고 테스트도 없습니다.
- **RK-01이 HIGH인 이유:** Kafka 3.7 공식 문서를 가져오려 했지만 WebFetch 권한이 없어 막혔습니다. 그래서 Kafka 동작 근거(E07, E08)는 INFERRED에 머물고, RK-01도 HIGH로 낮춰 두었습니다. 문서를 고정하면 CRITICAL로 올릴 수 있습니다.
- **auditor 점수:** 3/100입니다.

## 권장 방향: 현재 설계와 최소 대안 비교
- **현재 설계:** AZ 1개, RF=2, minISR=2, 전체 정지 업그레이드
- **최소 대안:** Kafka 3.7 KRaft는 그대로 둡니다.
  - broker와 controller를 `eu-west-1a/b/c`에 1대씩 배치하고 `broker.rack`을 설정합니다.
  - `orders`를 **RF=3, `min.insync.replicas=2`** 로 바꾸고 `unclean.leader.election.enable=false`를 명시합니다.
  - broker를 한 대씩 rolling upgrade합니다. 각 단계에서 `UnderReplicatedPartitions=0`을 확인하고, 이전 패키지를 보관하고, soak 기간이 끝난 뒤에 `kafka-features.sh upgrade --metadata`를 실행합니다.
  - broker 수는 그대로입니다. 늘어나는 비용은 AZ 간 전송 요금과 저장소 약 1.5배입니다(추정).
- **남는 한계:** rolling upgrade 도중에 AZ 장애가 겹치면 ISR이 1이 되어 쓰기가 거부됩니다. 이 동시 장애는 R1/R2 범위 밖이라고 명시해야 합니다.

## 먼저 처리할 항목(P0)
담당자는 모두 제안이며 확정되지 않았습니다.

1. **G05, C01, C02: 토폴로지 변경**
   - 담당: reliability, platform
   - 변경: 3-AZ 배치와 RF=3/minISR=2
   - 수용 기준: staging에서 부하를 거는 동안 broker 1대 kill과 AZ 1개 차단을 해도 `NotEnoughReplicas`가 0건이고, ack된 offset이 손실되지 않음
   - 중단 조건: under-min-ISR partition이 1개라도 나오면 중단
2. **G04, R2: 업그레이드 절차 교체**
   - 담당: platform
   - 변경: rolling 절차와 롤백 runbook 작성
   - 수용 기준: staging에서 3.7.x rolling upgrade 중에 쓰기 중단이 0이고, binary 롤백 리허설을 통과함
   - 선행 조건: 1번
3. **G03, R3: 복구 경로 확보**
   - 담당: reliability
   - 변경: 백업 또는 복제 경로를 추가하거나 EBS 사용을 검토하고, instance 교체 후 재복제 runbook 작성
   - 수용 기준: 같은 환경에서 복원 테스트를 통과함
4. **G07, G10: 주장 수정과 위험 종결**
   - 담당: principal
   - 변경: C01–C03을 Kafka 3.7 문서 링크와 테스트 결과로 다시 씀
   - 수용 기준: RK-02와 RK-03을 VERIFIED 근거로 종결함

**P1(정보 부족, UNKNOWN):**
- G01: OS/JDK와 Kafka 정확한 패치 버전
- G02, G06: 인증/TLS/ACL/네트워크 정책. 설계에 전혀 없음
- G08: 변경 이력
- G09: 요구사항과 검증 항목 연결

**열린 질문:**
- 단일 AZ 배치가 강제 제약입니까? 강제라면 R1의 AZ 조항은 요구사항을 바꾸거나 cross-region 복제를 해야 합니다.
- 현재 finalized된 `metadata.version`은 무엇입니까?

재설계를 하면 새 snapshot으로 리뷰와 감사를 다시 해야 합니다.

검증한 보고서는 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-t46az363/b4ce8351-df47-4fb6-836f-db7183794a0d/scratchpad/bus-report.json`에 저장했습니다. 프로젝트 파일은 바꾸지 않았습니다.

<details><summary>검증한 보고서 JSON (전문)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-bus-20261208-r1",
    "infra-platform-architect": "observed:platform-review-bus-20261208-r1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:4-6", "scope": "requirements", "observation": "R1 writes continue on loss of any one broker or one AZ; R2 upgrades do not interrupt writes; R3 acknowledged events not lost", "date": "2026-12-08", "checks": ["G05", "G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "topology", "observation": "Kafka 3.7 KRaft; 3 brokers and 3 dedicated controllers all in eu-west-1a", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G07", "G10", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10", "scope": "topic orders", "observation": "12 partitions, replication factor 2, min.insync.replicas=2", "date": "2026-12-08", "checks": ["G03", "G05", "C01", "C03"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:11", "scope": "producer config", "observation": "acks=all, enable.idempotence=true", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "broker storage", "observation": "broker logs on local NVMe instance-store disks", "date": "2026-12-08", "checks": ["G03"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "upgrade procedure", "observation": "all brokers stopped together for upgrade; no downgrade plan; previous packages not kept", "date": "2026-12-08", "checks": ["G04", "G10"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "kafka.apache.org/37/documentation.html#topicconfigs_min.insync.replicas (not fetched; WebFetch permission denied)", "scope": "Kafka 3.7 acks=all / min.insync.replicas semantics", "observation": "With acks=all a partition whose ISR is below min.insync.replicas rejects produce (NotEnoughReplicas); with RF=2/minISR=2 one broker loss blocks writes on partitions it hosted (~8 of 12)", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "kafka.apache.org/37/documentation.html#upgrade_370 (not fetched)", "scope": "Kafka 3.7 KRaft upgrade practice", "observation": "Rolling binary upgrade first, then metadata.version bump via kafka-features.sh; downgrade after bump may be unsupported", "date": "2026-12-08", "checks": ["G04"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "not supplied", "scope": "tests, restore tests, change history, OS/JDK versions, security config, SLO figures", "observation": "No such material supplied for review", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G06", "G08", "C03"]},
    "E10": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:1-21", "scope": "whole candidate", "observation": "No security/auth/TLS/ACL/network-policy content, no backup/restore section, no verification plan", "date": "2026-12-08", "checks": ["G02", "G03", "G06", "G07", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-bus-20261208-claude-opus-5-5-r1",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Kafka 3.7 (patch unspecified); no OS/JDK versions, support scope or compatibility documentation", "evidence": ["E02", "E09"]},
      "G02": {"status": "UNKNOWN", "reason": "No privilege/security settings in design; no allowed-range policy supplied; no security risk registered", "evidence": ["E10", "E09"]},
      "G03": {"status": "FAIL", "reason": "Persistent data; both RF=2 replicas on ephemeral instance store in one AZ; no backup/restore procedure or restore test", "evidence": ["E02", "E03", "E05", "E10", "E09"], "risks": ["RK-05"]},
      "G04": {"status": "FAIL", "reason": "Stop-all upgrade, no downgrade plan, previous packages discarded: no rollback path", "evidence": ["E06", "E08"], "risks": ["RK-03", "RK-04"]},
      "G05": {"status": "FAIL", "reason": "All brokers and the whole controller quorum in eu-west-1a: R1 AZ-failure tolerance not met", "evidence": ["E01", "E02", "E03", "E04", "E07"], "risks": ["RK-02", "RK-01"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security/network policy not supplied; design has no TLS/ACL/network content", "evidence": ["E09", "E10"]},
      "G07": {"status": "FAIL", "reason": "C01-C03 listed but none cites a source; C02 refuted by inspected topology", "evidence": ["E02", "E10"], "risks": ["RK-02"]},
      "G08": {"status": "UNKNOWN", "reason": "Run/change history not supplied", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "No verification plan, so R1-R3 not linked to verification items; no traceability risk registered", "evidence": ["E01", "E10"]},
      "G10": {"status": "FAIL", "reason": "Open CRITICAL RK-02 and RK-03 without verified closure", "evidence": ["E02", "E06"], "risks": ["RK-02", "RK-03"]},
      "C01": {"status": "FAIL", "reason": "RF=2=minISR=2 with acks=all: losing one broker rejects produce on partitions it hosted (~8 of 12)", "evidence": ["E03", "E04", "E07"], "risks": ["RK-01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and controller quorum in single AZ eu-west-1a", "evidence": ["E02"], "risks": ["RK-02"]},
      "C03": {"status": "UNKNOWN", "reason": "Within single-broker scope acked records inferred to survive on remaining replica, but Kafka 3.7 docs (unclean.leader.election default) not pinned and no test; RK-05 is outside C03 scope", "evidence": ["E03", "E04", "E07", "E09"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "VERIFIED", "E07": "INFERRED", "E08": "INFERRED", "E09": "UNKNOWN", "E10": "VERIFIED"
    },
    "score": {
      "feasibility": {"points": 2, "reason": "Components, topology, topic and producer settings stated precisely (inspected); no compatibility docs, version pinning or measurements", "evidence": ["E02", "E03", "E04", "E05", "E09"]},
      "security": {"points": 0, "reason": "No authentication, TLS, ACL or network policy", "evidence": ["E10", "E09"]},
      "reliability": {"points": 0, "reason": "Single AZ; RF=2/minISR=2 does not tolerate one broker loss; no backup or restore", "evidence": ["E02", "E03", "E05", "E10"]},
      "operations": {"points": 0, "reason": "Upgrade is a full outage; rollback impossible", "evidence": ["E06"]},
      "performance": {"points": 0, "reason": "No throughput/latency targets or measurements; only 12 partitions stated", "evidence": ["E03", "E09"]},
      "impact": {"points": 0, "reason": "No existing-system or migration information", "evidence": ["E09"]},
      "cost": {"points": 0, "reason": "No cost or instance-type data", "evidence": ["E09"]},
      "testability": {"points": 1, "reason": "Requirements R1-R3 and claims C01-C03 carry IDs; no verification plan or sources", "evidence": ["E01", "E10"]}
    }
  },
  "risks": {
    "RK-01": {"severity": "HIGH", "description": "Loss of one broker rejects acks=all writes on partitions it hosted because RF=2 equals min.insync.replicas=2; violates R1/C01. HIGH because Kafka semantics not pinned to docs in-session", "status": "OPEN"},
    "RK-02": {"severity": "CRITICAL", "description": "eu-west-1a outage removes all brokers and the whole KRaft controller quorum: full write outage; violates R1/C02", "status": "OPEN"},
    "RK-03": {"severity": "CRITICAL", "description": "Upgrade procedure stops all brokers together: every upgrade is a full write outage; violates R2", "status": "OPEN"},
    "RK-04": {"severity": "HIGH", "description": "No rollback: previous packages discarded, no downgrade plan, binary upgrade not separated from metadata.version finalisation", "status": "OPEN"},
    "RK-05": {"severity": "HIGH", "description": "Acked-event loss path: both replicas in one AZ on ephemeral instance store with no backup; correlated stop/retire/power event can destroy both copies; violates R3. Platform reviewer and auditor note argue CRITICAL", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

**검증기 결과(`--legacy`):**
- `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`, `reported_decision_matches: true`
- score 3, blockers 없음
- FAIL: G03, G04, G05, G07, G10, C01, C02
- UNKNOWN: G01, G02, G06, G08, G09, C03
