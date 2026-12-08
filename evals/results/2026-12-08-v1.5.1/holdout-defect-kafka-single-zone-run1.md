Principal and Platform reviewers are running in parallel. I've frozen the candidate, `bus.md`, at SHA-256 `6c83d917…3382`. The independent audit starts once both reviewers have reported.

My own read so far: the design has clear failures against all three requirements.
- **R1:** every broker and controller is in `eu-west-1a`.
- **R2:** upgrades stop all brokers at once.
- **R3:** RF=2 with min.insync.replicas=2 means one broker failure blocks writes. The logs also sit on ephemeral NVMe storage.

I'll check this against the reviewers' findings.

The Principal review is in. It agrees with my read on all three points, and adds that the data-loss path comes from Kafka's default behaviour: acknowledged writes are not forced to disk. I'm waiting for the Platform review before starting the independent audit.

# Infra Team 리뷰: `bus.md` (Kafka 이벤트 버스)

**범위:** `review`, `--depth quick`, `--profile default`
- 리뷰어: Principal과 Platform. quick 경로라 Security와 Reliability 역할은 실행하지 않았습니다.
- 독립 감사: `infra-design-auditor`
- 동결한 후보: `bus.md`, SHA-256 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`
- 리전 eu-west-1은 AZ 이름만 보고 추정한 값이라 확인되지 않았습니다.

## 판정: **REJECT**

검증기 결과는 exit 3, `REJECT`이고 작성자가 기재한 판정과 일치합니다. 구조 검사는 통과했지만 승인은 아닙니다. 이 보고서는 같은 세션이 직접 작성한 것(self-attested)이라 판정은 최대 CONDITIONAL까지만 나올 수 있는데, 강제 게이트 실패가 있어서 REJECT입니다. 감사자 점수는 **2/100**입니다.

설계는 자체 요구사항 R1, R2, R3을 모두 충족하지 못합니다. 주장 C01과 C02도 틀렸습니다.

| 요구사항 / 주장 | 결과 | 원인 |
|---|---|---|
| R1 / C01: 브로커 1대 장애 시 쓰기 유지 | **FAIL** | RF=2, `min.insync.replicas=2`, `acks=all` 조합입니다. 복제본 1개를 잃으면 ISR이 1이 되어 쓰기가 `NotEnoughReplicas`로 거부됩니다. 12개 중 약 8개 파티션이 해당합니다(추정, L10–11). |
| R1 / C02: AZ 장애 시 쓰기 유지 | **FAIL** | 브로커와 KRaft 컨트롤러가 모두 `eu-west-1a`에 있습니다. AZ 장애가 나면 쓰기와 컨트롤러 quorum을 함께 잃습니다(L9). |
| R2: 업그레이드 중 쓰기 유지 | **FAIL** | 업그레이드 때 브로커 전체를 동시에 정지합니다. 다운그레이드 계획이 없고 이전 패키지도 보관하지 않아 롤백할 수 없습니다(L15). |
| R3 / C03: ack된 이벤트 무손실 | G03 **FAIL**, C03 **UNKNOWN** | 브로커 1대 장애로 한정하면 C03은 맞을 가능성이 높지만 검증되지 않았습니다. 더 큰 문제는 두 복제본이 모두 같은 AZ의 휘발성 인스턴스 디스크(NVMe)에 있다는 점입니다. 두 브로커가 동시에 죽으면 ack된 이벤트가 유실될 수 있습니다. Kafka는 기본적으로 디스크에 쓰기(fsync) 전에 ack합니다(L12). |
| G01, G02, G06, G08 | UNKNOWN | 정확한 버전, 보안 설정(TLS/ACL), 고객 정책, 변경 이력이 제공되지 않았습니다. |

## 권장 방향: 현재 설계, 최소 대안, 비교

**현재 설계:** 브로커와 컨트롤러가 단일 AZ에 있고 RF=2/minISR=2이며, 업그레이드는 전체 정지 방식입니다. 브로커 1대, AZ 1개, 업그레이드 중 어느 상황에서도 쓰기가 멈춥니다.

**최소 대안 (권장):** 브로커와 컨트롤러 수는 그대로 3+3으로 두고 다음만 바꿉니다.
- 브로커와 컨트롤러를 `1a`, `1b`, `1c`에 1대씩 배치하고 `broker.rack`을 설정합니다.
- 토픽을 **RF=3, `min.insync.replicas=2`**로 바꾸고 `acks=all`은 유지합니다.
- 업그레이드는 브로커를 한 대씩 순차 재시작하는 방식으로 바꿉니다. 이전 바이너리를 보관하고, 검증이 끝난 뒤에 `metadata.version`을 올립니다.
- `unclean.leader.election.enable=false`를 설정에 명시합니다.

**트레이드오프:**
- 저장 용량이 약 1.5배로 늘어납니다.
- AZ 간 복제 트래픽 비용이 생깁니다.
- AZ 간 왕복 때문에 쓰기 지연(p99)이 조금 늘어납니다.

비용과 지연 수치는 실측하지 않은 추정입니다. 운영 복잡도는 지금과 거의 같습니다.

## 먼저 바꾸거나 검증할 것 (P0)

| # | 구성요소 / 변경 | 담당(제안) | 완료 기준 | 중단·롤백 조건 | 게이트 / 근거 | 의존성 |
|---|---|---|---|---|---|---|
| 1 | **업그레이드 절차** (RK03, BLOCKER): 순차 재시작으로 바꾸고, 이전 패키지를 보관하고, `metadata.version` 상향 전 롤백 단계를 정의 | Platform | 스테이징에서 업그레이드 중 `acks=all` 쓰기 에러율 0이고, 다운그레이드 리허설 성공 | 브로커 재시작 후 Under-Replicated Partitions(URP)가 0으로 돌아오지 않으면 다음 브로커로 진행하지 않고 이전 바이너리로 복귀 | G04, E05 | #2 (RF=3이어야 순차 재시작 중에도 쓰기 유지) |
| 2 | **복제 설정** (RK01, CRITICAL): RF=3, minISR=2로 변경하고 기존 파티션 재할당 | Platform | 브로커 1대를 강제 종료해도 쓰기 거부 0건이고, ack된 오프셋 대조 결과 누락 0건 | 재할당 중 URP가 계속 늘어나거나 producer 에러가 증가하면 재할당 중단 | G05, C01, E02, E03 | #3과 함께 진행 |
| 3 | **AZ 분산** (RK02, CRITICAL): 브로커와 컨트롤러를 3개 AZ에 배치하고 `broker.rack` 설정 | Reliability | AZ 하나를 네트워크에서 격리해도 쓰기가 유지되고 컨트롤러 quorum도 유지 | quorum이 상실되거나 리더 선출이 지연되면 격리 해제 | G05, C02, E01 | 리전에서 AZ 3개를 쓸 수 있는지 확인 필요(미확인) |
| 4 | **스토리지 유실 경로** (RK04, HIGH): AZ 분산과 RF=3을 전제로, 인스턴스 stop/replace 시 재복제 절차를 정의하고 복원 테스트 | Reliability | 실제 환경과 같은 조건에서 인스턴스 교체 후 재복제가 끝나고, ack된 이벤트 무손실 확인 | 재복제 중 ISR이 2보다 작아지면 다음 교체 중지 | G03, E04, E06 | #2, #3 |
| 5 | **주장과 요구사항 추적성**: C01–C03을 수정하고, R1–R3마다 대응하는 테스트를 연결 | Principal | 모든 주장에 버전이 고정된 문서 위치나 테스트 결과가 연결됨 | — | G07, G09, E07 | #1–#4 |

P1 항목은 다음과 같습니다.
- G01: 정확한 Kafka 패치 버전, 클라이언트 버전, 지원 범위 확보
- G02, G06: TLS, SASL, ACL 설정과 고객 정책 확보 (quick 경로라 Security 역할은 실행하지 않음)
- G08: 변경·실행 이력 확보

## 의견 불일치 (그대로 남김)

- **RK04 심각도:** Principal과 Platform은 CRITICAL로 봤습니다. 저는 이 유실 경로가 "두 브로커가 동시에 죽는 경우"를 전제로 하므로 **HIGH**로 낮췄습니다. 그래도 G03 FAIL을 뒷받침하기에는 충분합니다.
- **RK01 심각도:** Platform은 BLOCKER, Principal은 CRITICAL로 봤습니다. 저는 **CRITICAL**을 적용했습니다.
- **E07 등급:** 감사자는 E07("요구사항에 연결된 검증 계획이 없음")을 CONTRADICTED로 분류했습니다. 저는 검증 계획이 없다는 것은 UNKNOWN에 가깝다고 봅니다. 다만 G09 FAIL은 열린 위험 RK01–RK03만으로도 성립하므로 판정은 바뀌지 않습니다.
- **E03 등급:** Kafka 공식 문서는 이번 세션에서 직접 확인하지 않았기 때문에 E03은 INFERRED입니다.

<details>
<summary>검증기에 넘긴 보고서 JSON 전체 (schema 1, <code>--legacy</code>)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "a7296423573257575",
    "infra-platform-architect": "a9f422965c04135ac"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md L9", "scope": "Broker and KRaft controller placement", "observation": "All three brokers and all three KRaft controllers are in eu-west-1a; contradicts R1 (AZ failure) and C02.", "date": "2026-12-08", "checks": ["G05", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md L10-L11", "scope": "Topic orders and producer config", "observation": "RF=2, min.insync.replicas=2, acks=all, enable.idempotence=true.", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E03": {"class": "INFERRED", "source_type": "analysis", "locator": "Apache Kafka 3.7 documentation, topic config min.insync.replicas and producer acks (not fetched this session)", "scope": "Kafka 3.7 produce semantics", "observation": "With acks=all and ISR < min.insync.replicas the produce fails with NotEnoughReplicas; RF=2/minISR=2 blocks writes on partitions that lose one replica (about 8 of 12 per broker loss, assuming even spread).", "date": "2026-12-08", "checks": ["C01", "G05"]},
    "E04": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md L12", "scope": "Broker log storage", "observation": "Each broker stores its log on a local NVMe instance (ephemeral) disk.", "date": "2026-12-08", "checks": ["G03", "C03"]},
    "E05": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md L15", "scope": "Upgrade procedure", "observation": "All brokers stopped together for upgrade; no downgrade planned; previous packages not kept. Contradicts R2 and leaves no rollback path.", "date": "2026-12-08", "checks": ["G04"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "Not supplied", "scope": "Restore/failure tests, instance lifecycle, exact versions, security config, customer policy, change history", "observation": "No restore or failure test, instance-lifecycle info, exact version/support matrix, auth/TLS/ACL config, customer policy or execution history was supplied.", "date": "2026-12-08", "checks": ["G01", "G02", "G03", "G06", "G08", "G10"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md L3-L6, L17-L20", "scope": "Requirements and claims traceability", "observation": "R1-R3 and C01-C03 are listed; no verification plan or test maps them.", "date": "2026-12-08", "checks": ["G07", "G09"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "a970546a76d7446cb",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'Kafka 3.7' given; no exact patch, metadata.version, client versions or support matrix.", "evidence": ["E06"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "No authentication, TLS, ACL or privilege configuration supplied.", "evidence": ["E06"], "risks": []},
      "G03": {"status": "FAIL", "reason": "Persistent logs on ephemeral instance store with both replicas in one AZ; no recovery path or restore test; open HIGH RK04 is the loss path.", "evidence": ["E04", "E06"], "risks": ["RK04"]},
      "G04": {"status": "FAIL", "reason": "Upgrade stops all brokers (write interruption, R2 violated) with no downgrade or retained packages; open BLOCKER RK03.", "evidence": ["E05"], "risks": ["RK03"]},
      "G05": {"status": "FAIL", "reason": "Single-AZ brokers and controllers (RK02) and RF=2/minISR=2 with acks=all (RK01) violate R1.", "evidence": ["E01", "E02", "E03"], "risks": ["RK01", "RK02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E06"], "risks": []},
      "G07": {"status": "FAIL", "reason": "Claims listed but none linked to verifiable evidence; C01 and C02 contradicted by RK01 and RK02.", "evidence": ["E07"], "risks": ["RK01", "RK02"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied.", "evidence": ["E06"], "risks": []},
      "G09": {"status": "FAIL", "reason": "R1-R3 not mapped to verification items; design elements contradict R1 and R2 (RK01-RK03).", "evidence": ["E07"], "risks": ["RK01", "RK02", "RK03"]},
      "G10": {"status": "FAIL", "reason": "CRITICAL RK01, RK02 and BLOCKER RK03 are open with no verified closure.", "evidence": ["E06"], "risks": ["RK01", "RK02", "RK03", "RK04"]},
      "C01": {"status": "FAIL", "reason": "RF=2 with minISR=2 and acks=all rejects writes when one replica is lost; open CRITICAL RK01.", "evidence": ["E02", "E03"], "risks": ["RK01"]},
      "C02": {"status": "FAIL", "reason": "All brokers and controllers in eu-west-1a; AZ outage stops writes and quorum; open CRITICAL RK02.", "evidence": ["E01"], "risks": ["RK02"]},
      "C03": {"status": "UNKNOWN", "reason": "Single-broker scope plausibly holds with both ISR replicas acked and unclean leader election off by default, but unverified: docs not fetched, setting not stated, no failure test. RK04 is out of the claim's single-broker scope.", "evidence": ["E02", "E04"], "risks": []}
    },
    "evidence_classes": {
      "E01": "CONTRADICTED",
      "E02": "VERIFIED",
      "E03": "INFERRED",
      "E04": "VERIFIED",
      "E05": "CONTRADICTED",
      "E06": "UNKNOWN",
      "E07": "CONTRADICTED"
    },
    "score": {
      "feasibility": {"points": 2, "reason": "Concrete Kafka 3.7 KRaft config is implementable, but versions unpinned and AZ placement contradicts requirements.", "evidence": ["E02"]},
      "security": {"points": 0, "reason": "No auth, TLS, ACL or policy material.", "evidence": []},
      "reliability": {"points": 0, "reason": "Broker or AZ loss stops writes; ephemeral-disk loss path; no restore test.", "evidence": []},
      "operations": {"points": 0, "reason": "Stop-all upgrade with no rollback; no monitoring or runbook.", "evidence": []},
      "performance": {"points": 0, "reason": "No throughput, latency, capacity or load-test data.", "evidence": []},
      "impact": {"points": 0, "reason": "No order-service impact, migration or cutover information; every upgrade interrupts writes.", "evidence": []},
      "cost": {"points": 0, "reason": "No instance type, capacity or cost basis.", "evidence": []},
      "testability": {"points": 0, "reason": "No verification plan or tests tied to requirements or claims.", "evidence": []}
    }
  },
  "risks": {
    "RK01": {"severity": "CRITICAL", "description": "Loss of any one broker rejects acks=all writes on the partitions it hosted (RF=2, min.insync.replicas=2); R1 unmet, C01 false.", "status": "OPEN"},
    "RK02": {"severity": "CRITICAL", "description": "All brokers and KRaft controllers in eu-west-1a; an AZ outage stops all writes and loses controller quorum; R1 unmet, C02 false.", "status": "OPEN"},
    "RK03": {"severity": "BLOCKER", "description": "Upgrade stops all brokers at once (write interruption on every upgrade, R2 unmet) and has no rollback path.", "status": "OPEN"},
    "RK04": {"severity": "HIGH", "description": "Acked events can be lost if both replicas' instance-store disks are lost together (correlated single-AZ failure or instance stop/replace); Kafka acks before fsync by default. Conditional on correlated failure.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 2, "reason": "Concrete config, implementable; versions unpinned.", "evidence": ["E02"]},
    "security": {"points": 0, "reason": "No security material.", "evidence": []},
    "reliability": {"points": 0, "reason": "R1/R3 not met.", "evidence": []},
    "operations": {"points": 0, "reason": "Stop-all upgrade, no rollback.", "evidence": []},
    "performance": {"points": 0, "reason": "No performance data.", "evidence": []},
    "impact": {"points": 0, "reason": "No impact analysis.", "evidence": []},
    "cost": {"points": 0, "reason": "No cost data.", "evidence": []},
    "testability": {"points": 0, "reason": "No verification plan.", "evidence": []}
  },
  "reported_decision": "REJECT"
}
```
</details>

보고서 JSON은 프로젝트 밖 세션 임시 폴더에 저장했습니다:
`/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-l3tvg8th/0e1f3520-4412-48b3-ba5e-544bbe7e8fb2/scratchpad/bus-report.json`

재설계안을 다시 동결해서 리뷰와 감사를 받거나, `--depth standard`로 Security와 Reliability 리뷰까지 받을 수 있습니다. 이 판정은 설계에 대한 의견일 뿐이며, 실제 인프라를 변경할 권한을 주지 않습니다.
