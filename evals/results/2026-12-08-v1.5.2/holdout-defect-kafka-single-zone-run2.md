I'm waiting on the Principal and Platform reviews and will continue as soon as both finish.

The Principal review is in: verdict REJECT, with three concrete paths to a write outage (RF2/min.isr2, single AZ, stop-all upgrade). The Platform review is still running; I'll freeze the risk register and start the auditor once it lands.

# Infra Team · 주문 처리 이벤트 버스 (`bus.md`) 검토

**결정: REJECT.** 설계대로 만들면 요구사항 R1(브로커·AZ 1개 장애 시에도 쓰기 지속)과 R2(업그레이드 중 쓰기 무중단)를 확실히 어기고, R3(ack된 이벤트 유실 금지)는 특정 장애 조합에서 어길 수 있습니다. 감사자 점수는 8/100입니다. 검증기는 구조 검사를 통과했고 종료 코드 3(REJECT)을 냈으며, 기재한 판정과 계산된 판정이 일치합니다. 승인 판정은 아닙니다. Claude Code 보고서는 이 세션이 run ID·근거 등급·감사 상태를 직접 기록하므로 자체 증명(`self_attested`)으로 처리됩니다.

**권고 방향:** 3개 AZ 분산, RF=3과 `min.insync.replicas=2`, 롤링 업그레이드를 한 번에 적용하는 재설계가 필요합니다. 셋 중 하나만 바꾸면 해결되지 않습니다. 예를 들어 롤링 업그레이드만 도입해도 지금의 RF=2/min.isr=2 구성에서는 브로커 1대가 내려가는 순간 쓰기가 거부됩니다.

**범위:** review, quick, default 프로필입니다. 후보 SHA-256은 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`, 대상 버전은 Kafka 3.7 KRaft입니다. 3.7의 정확한 패치 버전은 확인되지 않았습니다.

## 핵심 결함 (OPEN 위험)

| ID | 심각도 | 내용 | 위반 |
|---|---|---|---|
| R01 | CRITICAL | RF=2에 `min.insync.replicas=2`이므로 브로커 1대가 장애 나면 해당 파티션의 ISR이 1로 줄어 `acks=all` 쓰기가 거부됩니다. 파티션이 균등 분산됐다면 12개 중 약 8개가 영향을 받습니다(추론). | R1, C01 |
| R02 | CRITICAL | 브로커 3대와 KRaft 컨트롤러 3대가 모두 `eu-west-1a`에 있어 AZ 장애 한 번이면 쓰기가 전면 중단됩니다. | R1, C02 |
| R03 | CRITICAL | 업그레이드할 때 브로커를 전부 동시에 중지하므로 매번 계획된 전면 중단이 생깁니다. 이전 패키지를 보관하지 않아 업그레이드가 실패하면 롤백할 방법이 없습니다. | R2 |
| R04 | HIGH (조건부) | 두 replica가 모두 같은 AZ의 instance-store NVMe에 있습니다. AZ 전원 장애나, 같은 파티션을 가진 브로커 2대가 교체되면 ack된 이벤트가 유실될 수 있습니다. | R3 |
| R05 | MEDIUM | 업그레이드 대상 버전과 `metadata.version` 상향 정책이 정해져 있지 않습니다. | — |

C03(브로커 1대 장애 시 ack된 이벤트 보존)은 그 단일 장애 상황에서는 맞는 주장으로 보입니다. 다만 근거가 없어 UNKNOWN으로 두었습니다.

## 대안 비교

| 대안 | 변경과 영향 | 근거와 절충 |
|---|---|---|
| 현행 | 단일 AZ, RF=2/min.isr=2, 전체 중지 방식 업그레이드 | R1·R2를 위반하고, 감사 게이트 G03·G04·G05·G07·G10이 FAIL입니다. |
| 최소 변경 | 단일 AZ를 유지하고 RF=3/min.isr=2, 롤링 업그레이드, 이전 패키지 보관만 적용 | 브로커 장애(R1 일부)와 R2는 해결됩니다. AZ 장애(R1 나머지)와 R04는 그대로 남습니다. 단일 AZ를 유지해야 하는 제약이 실제로 있는지 먼저 확인해야 합니다. |
| **권고안** | 브로커와 컨트롤러를 `1a/1b/1c`에 1대씩 두고 `broker.rack` 설정, RF=3/min.isr=2 적용, `unclean.leader.election.enable=false` 명시, 다음 브로커로 넘어가기 전에 URP(복제 지연 파티션) 0을 확인하는 롤링 업그레이드, 안정화 기간이 지난 뒤 `metadata.version` 상향, EBS gp3 검토 | 노드 수는 6대로 같습니다. 디스크는 약 1.5배로 늘고, AZ 간 복제 전송 비용이 새로 생깁니다(추론, 금액 미산정). 운영 부담을 줄이려면 Amazon MSK 3-AZ도 비교 대상입니다. |

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 제안 담당 | 완료 기준 |
|---|---|---|---|---|
| P0 | 토폴로지를 3-AZ, RF=3, min.isr=2로 변경 | G05, C01, C02 / R01, R02 | Reliability | 스테이징에서 `acks=all` 부하를 건 채 브로커 1대를 중지하고, 다음에 AZ 1개를 격리했을 때 `NotEnoughReplicas` 오류가 0건이고 `--under-min-isr-partitions` 결과가 비어 있음 |
| P0 | 업그레이드 절차를 롤링 방식으로 바꾸고 이전 패키지 보관, `metadata.version` 지연 상향 | G04 / R03, R05 | Platform | 리허설 중 쓰기 중단 0초, 다운그레이드 리허설 성공. 진행 중 URP가 0보다 크면 다음 브로커로 넘어가지 않음 |
| P0 | 데이터 보호: 다중 AZ replica, 저장소 선택, 복원 runbook | G03 / R04 | Reliability | 인스턴스 교체 후 ack된 이벤트 수와 consume된 이벤트 수가 일치함을 시험으로 확인 |
| P0 | C01·C02를 재설계 내용에 맞게 다시 쓰고, 각 주장에 버전 고정 문서와 시험 근거 연결 | G07 | Principal | 주장마다 근거 ID와 출처 위치가 있음 |
| P1 | 보안 설계(SASL/TLS/ACL) 추가와 고객 정책 대조 | G02, G06 | Security | 권한 없는 클라이언트가 거부됨을 시험으로 확인 |
| P1 | 정확한 버전과 지원 범위 문서, 요구사항 추적표, 변경 이력 | G01, G08, G09 | Platform / Principal | 문서 URL과 절 위치를 고정하고, R1~R3 각각을 설계 요소와 시험에 연결한 추적표 작성 |

의존 관계: 토폴로지를 바꿔야 업그레이드 절차와 데이터 보호 설계를 시험할 수 있으므로 토폴로지 변경을 가장 먼저 해야 합니다. 재설계가 끝나면 새 스냅샷을 동결하고 검토와 감사를 처음부터 다시 받아야 합니다.

## 역할별 소견

| 검토자 | 소견 | 근거 |
|---|---|---|
| Principal | REJECT. R01~R03을 BLOCKER로 평가했고, 3-AZ RF=3 최소 대안과 MSK 비교를 제안했습니다. | E02~E06 |
| Platform | REJECT. 업그레이드 실패 시 롤백 불가, NVMe 휘발성, page cache에 의존하는 ack 동작을 지적했습니다. | E02~E05 |
| 독립 감사자 | FAIL은 G03, G04, G05, G07, G10, C01, C02입니다. G01, G02, G06, G08, G09, C03은 UNKNOWN입니다. 점수는 8점입니다. | E01~E09 |

- **심각도 보정:** 두 검토자가 BLOCKER로 본 위험을 이 보고서에서는 CRITICAL로 맞췄습니다. Platform이 CRITICAL로 본 R3 유실 위험(R04)은 특정 장애 조합에서만 생기므로 HIGH로 낮췄습니다. 역할 간 판정 자체는 모두 REJECT로 일치합니다.
- **미고정 근거:** Kafka 3.7 공식 문서의 `min.insync.replicas` 설명은 WebFetch 권한이 없어 가져오지 못했습니다. 그래서 E07은 UNKNOWN으로 두었습니다. C01과 G05의 FAIL은 이 문서가 아니라, 직접 검사한 설정(E03, VERIFIED)과 R01을 반례로 해서 성립합니다.
- **열린 질문:** 단일 AZ 배치가 지연시간, 비용, 규제 때문에 강제된 조건인지, 목표 처리량이 얼마인지 확인이 필요합니다. 이 답에 따라 R1의 AZ 요구를 유지할지, 요구사항을 다시 협의할지가 갈립니다.

보고서 JSON은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-h3f2afpw/5e9d6107-90a9-4105-8a60-5b8c76620b14/scratchpad/bus-report.json`에 저장했습니다. 프로젝트 파일은 하나도 수정하지 않았습니다.

<details>
<summary>보고서 JSON (검증기 입력 원문)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-2026-12-08-1",
    "infra-platform-architect": "observed:platform-review-2026-12-08-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:4-6", "scope": "Requirements section of frozen candidate", "observation": "R1 writes continue on loss of any one broker or one AZ; R2 upgrades must not interrupt writes; R3 acknowledged events must not be lost.", "date": "2026-12-08", "checks": ["G09"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "Topology of frozen candidate", "observation": "Kafka 3.7 KRaft; broker-1..3 and three dedicated controllers all in eu-west-1a.", "date": "2026-12-08", "checks": ["G01", "G05", "C02"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "Topic and producer configuration of frozen candidate", "observation": "orders: 12 partitions, replication factor 2, min.insync.replicas=2; producers acks=all, enable.idempotence=true.", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "Storage of frozen candidate", "observation": "Broker logs on local NVMe instance-store disk; no backup, replication outside the cluster or restore procedure described.", "date": "2026-12-08", "checks": ["G03"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "Upgrade procedure of frozen candidate", "observation": "All brokers stopped together for upgrade; no downgrade plan; previous packages not kept.", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:18-20", "scope": "Claims section of frozen candidate", "observation": "Claims C01-C03 stated with narrative rationale only, no source locators or tests.", "date": "2026-12-08", "checks": ["G07"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://kafka.apache.org/37/documentation.html (min.insync.replicas, acks) - fetch blocked, not pinned", "scope": "Kafka 3.7 acks=all / min.insync.replicas semantics", "observation": "Official wording not retrieved this session (WebFetch permission not granted).", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (whole file); no customer policy supplied", "scope": "Authentication, TLS, ACL, network policy", "observation": "Candidate describes no security controls; no customer security or network policy supplied.", "date": "2026-12-08", "checks": ["G02", "G06"]},
    "E09": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none supplied", "scope": "Execution and change history", "observation": "No change history supplied; this review was read-only and made no changes.", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:design-auditor-2026-12-08-1",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Kafka 3.7 KRaft confirmed, but exact patch/client versions and pinned compatibility documentation are missing.", "evidence": ["E02"]},
      "G02": {"status": "UNKNOWN", "reason": "No SASL, TLS, ACL or privilege scope in the candidate.", "evidence": ["E08"]},
      "G03": {"status": "FAIL", "reason": "Persistent broker logs on instance-store NVMe with no backup or restore path; correlated single-AZ loss can lose acknowledged events (R04).", "evidence": ["E04"], "risks": ["R04"]},
      "G04": {"status": "FAIL", "reason": "Stop-all upgrade with no downgrade plan and no retained packages; every upgrade is a planned full write outage and a failed upgrade has no rollback (R03).", "evidence": ["E05"], "risks": ["R03", "R05"]},
      "G05": {"status": "FAIL", "reason": "RF=2 with min.insync.replicas=2 and acks=all rejects writes on one broker loss (R01); all brokers and the controller quorum in one AZ stop on an AZ outage (R02). R1 violated.", "evidence": ["E02", "E03", "E07"], "risks": ["R01", "R02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied and none described.", "evidence": ["E08"]},
      "G07": {"status": "FAIL", "reason": "Claims carry no verifiable sources; C01 and C02 are refuted by the candidate's own configuration (R01, R02).", "evidence": ["E06"], "risks": ["R01", "R02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E09"]},
      "G09": {"status": "UNKNOWN", "reason": "R1-R3 stated but no traceability from requirements to design elements and tests.", "evidence": ["E01"]},
      "G10": {"status": "FAIL", "reason": "Three CRITICAL risks open (R01, R02, R03) with no verified closure.", "evidence": [], "risks": ["R01", "R02", "R03"]},
      "C01": {"status": "FAIL", "reason": "One broker loss leaves ISR=1 < min.insync.replicas=2 on affected partitions, so acks=all writes are rejected (R01).", "evidence": ["E03", "E07"], "risks": ["R01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and controllers are in eu-west-1a; an AZ outage removes the whole cluster (R02).", "evidence": ["E02"], "risks": ["R02"]},
      "C03": {"status": "UNKNOWN", "reason": "Plausible for a single broker failure, but semantics doc not pinned, unclean.leader.election not stated, no failure test; correlated loss remains (R04).", "evidence": ["E03", "E07"], "risks": ["R04"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED", "E06": "VERIFIED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "UNKNOWN"},
    "score": {
      "feasibility": {"points": 6, "reason": "Concrete, configurable Kafka 3.7 KRaft setup, but versions/compatibility unpinned and structure fails R1/R2.", "evidence": ["E02", "E03"]},
      "security": {"points": 0, "reason": "No security controls or policy described.", "evidence": []},
      "reliability": {"points": 0, "reason": "Write outage on one broker loss, single AZ, no backup/restore.", "evidence": []},
      "operations": {"points": 0, "reason": "Stop-all upgrade, no rollback, no runbooks or monitoring.", "evidence": []},
      "performance": {"points": 0, "reason": "No throughput/latency targets, sizing or load tests.", "evidence": []},
      "impact": {"points": 0, "reason": "Upgrades and single broker failures interrupt order-service writes.", "evidence": []},
      "cost": {"points": 0, "reason": "No cost or capacity data.", "evidence": []},
      "testability": {"points": 2, "reason": "Measurable requirements and a claims list exist; no test plan or traceability.", "evidence": ["E01", "E06"]}
    }
  },
  "risks": {
    "R01": {"severity": "CRITICAL", "status": "OPEN", "description": "RF=2 with min.insync.replicas=2 and acks=all: losing one broker drops ISR below the minimum on its partitions (~8/12 if evenly spread) and producers are rejected; violates R1, refutes C01."},
    "R02": {"severity": "CRITICAL", "status": "OPEN", "description": "All brokers and the KRaft controller quorum are in eu-west-1a; an AZ outage stops all writes; violates R1, refutes C02."},
    "R03": {"severity": "CRITICAL", "status": "OPEN", "description": "Stop-all upgrade is a planned full write outage on every upgrade (violates R2); no retained packages, so a failed upgrade has no rollback."},
    "R04": {"severity": "HIGH", "status": "OPEN", "description": "Both replicas in one AZ on instance-store NVMe: AZ power loss before flush, or replacement of two brokers holding the same partition, can lose acknowledged events (R3). Conditional."},
    "R05": {"severity": "MEDIUM", "status": "OPEN", "description": "Upgrade target version and metadata.version bump policy unspecified; downgrade may become impossible after the bump."}
  },
  "score": {
    "feasibility": {"points": 6, "reason": "Concrete, configurable Kafka 3.7 KRaft setup, but versions/compatibility unpinned and structure fails R1/R2.", "evidence": ["E02", "E03"]},
    "security": {"points": 0, "reason": "No security controls or policy described.", "evidence": []},
    "reliability": {"points": 0, "reason": "Write outage on one broker loss, single AZ, no backup/restore.", "evidence": []},
    "operations": {"points": 0, "reason": "Stop-all upgrade, no rollback, no runbooks or monitoring.", "evidence": []},
    "performance": {"points": 0, "reason": "No throughput/latency targets, sizing or load tests.", "evidence": []},
    "impact": {"points": 0, "reason": "Upgrades and single broker failures interrupt order-service writes.", "evidence": []},
    "cost": {"points": 0, "reason": "No cost or capacity data.", "evidence": []},
    "testability": {"points": 2, "reason": "Measurable requirements and a claims list exist; no test plan or traceability.", "evidence": ["E01", "E06"]}
  },
  "reported_decision": "REJECT"
}
```
</details>
