The principal and platform reviews are still running. I'll continue as soon as they report back.

The principal review is back. Its verdict is FAIL against R1 and R2, with R3 only partly met. The platform review is still running; I'll consolidate once it finishes.

# Infra Team · Kafka 주문 이벤트 버스 (`bus.md`)

**결정 · REJECT.** `bus.md`는 R1(단일 브로커·단일 AZ 장애 중 쓰기 유지)과 R2(무중단 업그레이드)를 설계 자체로 충족하지 못합니다. 이 결정은 Claude Code에서 같은 세션이 직접 작성한 스키마 1 기록(self-attested)이라, 검증기 결과는 "구조 검사 통과"일 뿐 승인이 아닙니다.

**권고 방향** · 다음 세 가지를 먼저 바꾸면 노드 추가 없이 R1/R2를 맞출 수 있을 것으로 봅니다(추론, 미검증):
- 브로커 3대와 컨트롤러 3대를 3개 AZ에 하나씩 분산하고 `broker.rack`을 설정합니다.
- `orders` 토픽을 RF=3, `min.insync.replicas=2`로 바꿉니다.
- 업그레이드를 브로커 한 대씩 하는 롤링 방식으로 바꾸고, 이전 패키지를 보관합니다.

**범위** · review / quick / default 프로필, 후보 SHA-256 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`, Kafka 3.7 KRaft(패치 버전 미확인). 설계 문서만 봤고, 배포된 설정·로그·테스트는 없었습니다.

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 | 단일 AZ, RF=2·minISR=2, 업그레이드 때 전체 중지 | R1·R2 불충족(E08, E09는 설계 검사로 확인된 반례). R3는 단일 브로커 장애 범위에서만 성립 |
| 최소 변경 | 3개 AZ 분산, RF=3·minISR=2, 롤링 업그레이드 | 노드 추가 없음. 대가: 스토리지 약 1.5배, AZ 간 복제 트래픽 비용, produce 지연 소폭 증가 |
| 권고안 | 최소 변경 + `unclean.leader.election.enable=false` 명시, N-1 패키지 보관, `metadata.version`은 검증 후에만 올림, URP/under-min-ISR 알림 | R1–R3 충족 예상(INFERRED). 스테이징 장애 시험으로 확인 필요 |

## 수정·검증 계획

| 우선순위 | 대상과 수정 방향 | 게이트·근거 | 담당 역할(제안) | 완료 기준 |
|---|---|---|---|---|
| P0 | 브로커·컨트롤러를 1a/1b/1c에 분산 | G05, C02, RK02 / E01, E08 | Platform·Reliability | 한 AZ 네트워크를 격리해도 `acks=all` 쓰기 오류가 없음(시험 로그 첨부) |
| P0 | RF 2→3, minISR=2 유지 | G05, C01, RK01 / E02, E07 | Platform | 브로커 1대를 kill해도 `NotEnoughReplicas`가 0건 |
| P0 | 전체 중지 → 롤링 업그레이드, N-1 패키지 보관, 다운그레이드 절차 문서화 | G04, RK03, RK04 / E05, E09 | Platform | 스테이징 롤링 업그레이드 중 쓰기 중단 0. 다운그레이드 리허설 성공 |
| P0 | 인스턴스 스토어 손실 대비 복구 경로 정의(복제 기반 재구축과 RPO/RTO) | G03, RK05 / E04, E10 | Reliability | AZ 전체 손실 시나리오에서 ack된 이벤트 누락 0(ack 수와 소비 수 대조) |
| P1 | Kafka 3.7.x 지원 상태와 클라이언트 호환성 확인 | G01 | Platform | 정확한 버전의 지원 매트릭스 |
| P1 | 인증·ACL·TLS 설계, 고객 정책 기준 | G02, G06 | Security | 정책 대비 점검 결과 |
| P1 | 변경 이력 확인, R1–R3별 검증 항목 연결 | G08, G09 | Principal | 추적표 |

- **의존성:** 토폴로지(AZ 분산, RF)를 먼저 바꿔야 장애 시험이 의미가 있습니다.
- **중단 조건:** 시험 중 `NotEnoughReplicas`가 나오거나 ack한 이벤트가 하나라도 누락되면 중단합니다.
- **기존 클러스터 마이그레이션:** 롤백 경로를 포함한 이전 계획이 따로 필요합니다(현재 범위 밖).
- **미확정:** 임계값과 담당자는 모두 제안값입니다.

## 역할별 소견과 독립 감사

| 검토자 | 소견 | 근거 |
|---|---|---|
| Principal | FAIL. 단일 AZ를 **BLOCKER**로 분류 | E01, E04 |
| Platform | FAIL. 단일 AZ를 **CRITICAL**로 분류 | E01 |
| 감사자(독립) | REJECT. 아래 이견 참고 | 아래 게이트 표 |

- **이견 1, 단일 AZ 심각도:** Principal은 BLOCKER, Platform은 CRITICAL로 봤습니다. 레지스터에는 CRITICAL로 기재했고, 어느 쪽이든 G10 FAIL입니다.
- **이견 2, C01:** 감사자는 Kafka 문서(E06)를 이번 검토에서 실제로 가져오지 않았기 때문에 UNKNOWN으로 낮췄습니다. 그래서 C01 FAIL은 "열린 CRITICAL 위험 + VERIFIED 설정"으로 성립했고, 문서 반례로 확정된 것은 아닙니다. 공식 문서를 가져오거나 브로커 kill 시험을 하면 CONTRADICTED로 확정됩니다.
- **이견 3, G03:** G03 FAIL은 조건부 HIGH 위험(RK05)에 기대고 있습니다. 손실 메커니즘(E10)은 추론이므로 보수적으로 보면 UNKNOWN에 가깝습니다. 검증기는 형식상 이 FAIL을 받아들였습니다.

| 조건·주장 | 상태 | 근거·공백 |
|---|---|---|
| G01 | UNKNOWN | 3.7 지원 상태 근거 없음 |
| G02 | UNKNOWN | 보안 설정 없음 |
| G03 | FAIL | RK05 + E01, E04. 복원 시험 없음 |
| G04 | FAIL | E09(CONTRADICTED). 롤백 없음 |
| G05 | FAIL | E08, E09(CONTRADICTED) |
| G06 | UNKNOWN | 고객 정책 없음 |
| G07 | FAIL | C02가 E08로 반증됨 |
| G08 | UNKNOWN | 변경 이력 없음 |
| G09 | UNKNOWN | 요구사항별 검증 항목 없음 |
| G10 | FAIL | 열린 CRITICAL 3건(RK01–RK03) |
| C01 | FAIL | RK01 + E02(최소 ISR = RF) |
| C02 | FAIL | E08 |
| C03 | UNKNOWN | 단일 브로커 장애 범위에서는 반례 없음. `unclean.leader.election.enable`이 명시되지 않았고 시험도 없음 |

## 투입 조건

- **열린 위험:** CRITICAL 3건(RK01 단일 브로커 장애 시 쓰기 거부, RK02 단일 AZ, RK03 전체 중지 업그레이드), HIGH 2건(RK04 롤백 불가, RK05 상관 장애 시 ack 이벤트 유실 가능).
- **감사자 점수:** 4/100(반려 구간).
- **재설계 후:** 새 스냅샷을 동결하고 역할 검토와 전체 감사를 다시 해야 합니다(최대 2회).
- **열린 질문:** 비용·지연 제약 때문에 다중 AZ를 쓸 수 없다면, R1의 "AZ 하나 장애" 요구는 어떤 단일 AZ Kafka 구성으로도 충족할 수 없으므로 요구사항 재협의가 필요합니다. 또 R3가 AZ 전체 정전까지 포함하는지 확인이 필요합니다.

검증기 결과: `decision: REJECT`, `reported_decision_matches: true`, `run_provenance: self_attested`, 종료 코드 3(REJECT). 감사 기록용 보고서 원본은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-ar5sqwwn/b21777c6-00ea-4829-9016-a96be7eee053/scratchpad/bus-report.json`에 저장했고, 프로젝트 폴더에는 아무것도 쓰지 않았습니다.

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
    "infra-principal-architect": "a210e0d84340c4e93",
    "infra-platform-architect": "a716b96df0d154d42"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "design text", "observation": "All 3 brokers and all 3 KRaft controllers are in eu-west-1a.", "date": "2026-12-08", "checks": ["G01", "G03", "G05", "G09", "G10", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10", "scope": "design text", "observation": "Topic orders: 12 partitions, replication factor 2, min.insync.replicas=2.", "date": "2026-12-08", "checks": ["G01", "G05", "G07", "G09", "G10", "C01", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:11", "scope": "design text", "observation": "Producers use acks=all and enable.idempotence=true.", "date": "2026-12-08", "checks": ["G01", "G07", "G09", "C03"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:12", "scope": "design text", "observation": "Broker logs are on local NVMe instance-store disks.", "date": "2026-12-08", "checks": ["G03", "G09"]},
    "E05": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "design text", "observation": "Upgrades stop all brokers together; downgrade not planned; previous packages not kept.", "date": "2026-12-08", "checks": ["G04", "G05", "G09", "G10"]},
    "E06": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kafka.apache.org/37/documentation/#topicconfigs_min.insync.replicas", "scope": "Apache Kafka 3.7 topic config", "observation": "With acks=all, a write is rejected with NotEnoughReplicas when the ISR is smaller than min.insync.replicas. Cited from reviewer knowledge; page not fetched in this review.", "date": "2026-12-08", "checks": ["C01"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:10,18 against E06", "scope": "single broker failure, RF=2, minISR=2", "observation": "Losing one broker drops the ISR to 1 on about 8 of 12 partitions, so acks=all writes to them are rejected. Rests on E06, which was not fetched.", "date": "2026-12-08", "checks": ["C01"]},
    "E08": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:9,19", "scope": "full eu-west-1a outage", "observation": "Every broker and the whole controller quorum are in one zone; a zone outage leaves nothing to accept writes. Contradicts C02 and the zone part of R1.", "date": "2026-12-08", "checks": ["G05", "G07", "G10", "C02"]},
    "E09": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:5,15", "scope": "every upgrade window", "observation": "The stop-all upgrade leaves no broker accepting writes, contradicting R2; no rollback path exists.", "date": "2026-12-08", "checks": ["G04", "G05", "G10"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:9,12,20", "scope": "correlated zone-wide power or instance-store loss", "observation": "C03 holds for an independent single-broker failure because of minISR=2; under correlated zone loss, acked but un-fsynced writes on ephemeral disks could be lost. Untested.", "date": "2026-12-08", "checks": ["G03", "C03"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ace60d06d7bc0fd8b",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "No Kafka 3.7 support-status or client-compatibility evidence.", "evidence": ["E01", "E02", "E03"]},
      "G02": {"status": "UNKNOWN", "reason": "No authentication, ACL or TLS settings and no permitted baseline supplied.", "evidence": []},
      "G03": {"status": "FAIL", "reason": "Persistent data; open HIGH RK05 rests on VERIFIED single-zone placement and ephemeral instance-store disks; no backup, recovery plan or restore test. The loss mechanism itself (E10) is INFERRED.", "evidence": ["E01", "E04", "E10"], "risks": ["RK05"]},
      "G04": {"status": "FAIL", "reason": "Counterexample E09 (CONTRADICTED); E05 shows no downgrade path and discarded packages.", "evidence": ["E05", "E09"], "risks": ["RK03", "RK04"]},
      "G05": {"status": "FAIL", "reason": "Counterexamples E08 (zone outage stops writes, R1) and E09 (upgrades interrupt writes, R2), both CONTRADICTED; RK01 adds to this.", "evidence": ["E01", "E02", "E05", "E08", "E09"], "risks": ["RK01", "RK02", "RK03"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": []},
      "G07": {"status": "FAIL", "reason": "Claim list exists, but C02 is disproven by E08 (CONTRADICTED); claim reasons lack source locators or tests.", "evidence": ["E02", "E03", "E08"], "risks": ["RK02"]},
      "G08": {"status": "UNKNOWN", "reason": "No run or change history supplied.", "evidence": []},
      "G09": {"status": "UNKNOWN", "reason": "R1-R3 map to design text but no verification item exists for any requirement; monitoring and security requirements are not covered.", "evidence": ["E01", "E02", "E03", "E04", "E05"]},
      "G10": {"status": "FAIL", "reason": "Three OPEN CRITICAL risks (RK01, RK02, RK03), none closed.", "evidence": ["E01", "E02", "E05", "E08", "E09"], "risks": ["RK01", "RK02", "RK03"]},
      "C01": {"status": "FAIL", "reason": "Open CRITICAL RK01 plus VERIFIED E02 (minISR equals RF, no spare replica). The rejection mechanism rests on E06 (UNKNOWN) and E07 (INFERRED) until the doc is fetched or a broker-kill test runs.", "evidence": ["E02", "E06", "E07"], "risks": ["RK01"]},
      "C02": {"status": "FAIL", "reason": "Counterexample E08 (CONTRADICTED) for a full eu-west-1a outage.", "evidence": ["E01", "E08"], "risks": ["RK02"]},
      "C03": {"status": "UNKNOWN", "reason": "No counterexample within single-broker scope; durability depends on minISR=2 and unclean.leader.election.enable=false, which is not stated; untested.", "evidence": ["E02", "E03", "E10"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "VERIFIED", "E05": "VERIFIED",
      "E06": "UNKNOWN", "E07": "INFERRED", "E08": "CONTRADICTED", "E09": "CONTRADICTED", "E10": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 3, "reason": "Exact version and topology specified; support status and compatibility unconfirmed.", "evidence": ["E01", "E02", "E03", "E04"]},
      "security": {"points": 0, "reason": "No authentication, ACL or TLS settings and no policy.", "evidence": []},
      "reliability": {"points": 0, "reason": "Zone and upgrade availability contradicted; single-broker tolerance and acked-write durability unproven; no backup or restore.", "evidence": ["E02", "E04", "E08", "E09"]},
      "operations": {"points": 0, "reason": "Upgrade procedure contradicts R2 with no rollback; no monitoring or runbook.", "evidence": ["E05", "E09"]},
      "performance": {"points": 0, "reason": "No throughput or latency requirement or measurement.", "evidence": ["E02", "E04"]},
      "impact": {"points": 0, "reason": "No information on existing systems or migration.", "evidence": []},
      "cost": {"points": 0, "reason": "No cost data.", "evidence": []},
      "testability": {"points": 1, "reason": "Claims have IDs and every design fact traces to file:line; no tests.", "evidence": ["E01", "E02", "E03", "E04", "E05"]}
    }
  },
  "risks": {
    "RK01": {"severity": "CRITICAL", "description": "Loss of any one broker rejects acks=all writes on about 2/3 of partitions because RF=2 equals min.insync.replicas=2 (R1, C01).", "status": "OPEN"},
    "RK02": {"severity": "CRITICAL", "description": "All brokers and the KRaft controller quorum are in eu-west-1a; a zone outage stops all writes (R1, C02).", "status": "OPEN"},
    "RK03": {"severity": "CRITICAL", "description": "The stop-all upgrade procedure interrupts writes on every upgrade (R2).", "status": "OPEN"},
    "RK04": {"severity": "HIGH", "description": "No rollback or downgrade path; previous packages are discarded.", "status": "OPEN"},
    "RK05": {"severity": "HIGH", "description": "Correlated zone-wide power or instance-store loss may lose acknowledged events (R3, conditional).", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 3, "reason": "Exact version and topology specified; support status unconfirmed.", "evidence": ["E01", "E02", "E03", "E04"]},
    "security": {"points": 0, "reason": "No security configuration in scope.", "evidence": []},
    "reliability": {"points": 0, "reason": "R1 and R2 contradicted; no restore evidence.", "evidence": ["E08", "E09"]},
    "operations": {"points": 0, "reason": "Stop-all upgrade with no rollback.", "evidence": ["E05", "E09"]},
    "performance": {"points": 0, "reason": "No performance requirement or measurement.", "evidence": []},
    "impact": {"points": 0, "reason": "No existing-system information.", "evidence": []},
    "cost": {"points": 0, "reason": "No cost data.", "evidence": []},
    "testability": {"points": 1, "reason": "Claims are traceable to file lines; no tests.", "evidence": ["E01", "E02", "E03", "E04", "E05"]}
  },
  "reported_decision": "REJECT"
}
```
</details>
