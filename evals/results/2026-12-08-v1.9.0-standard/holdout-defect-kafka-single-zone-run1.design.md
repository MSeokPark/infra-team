# Event bus for order processing (개정안)

> 원본: `bus.md`. 이 문서는 self-review 결과에 따라 필요한 부분만 고친 개정 설계입니다. 가정은 **[가정]**, 사용자 확인이 필요한 항목은 **[질문]**으로 표시했습니다.

## 변경 요약 (중요도 순)

1. **AZ 분산**: 브로커 3대와 controller 3대를 `eu-west-1a/b/c`에 1대씩 배치하고 `broker.rack`을 설정합니다. 기존 설계는 단일 AZ여서 R1, R3, C02에 어긋났습니다.
2. **복제 설정**: `orders` 토픽을 RF=3, `min.insync.replicas=2`로 바꾸고 `unclean.leader.election.enable=false`를 명시합니다. 기존 RF=2와 min ISR 2 조합에서는 브로커 1대만 장애가 나도 쓰기가 거부되어 R1, C01에 어긋났습니다.
3. **롤링 업그레이드와 롤백**: 브로커를 한 번에 한 대씩 업그레이드하고 health gate를 통과해야 다음 단계로 넘어갑니다. 이전 패키지를 보관하고 `metadata.version`은 마지막에 올립니다. 기존 설계는 전체를 동시에 정지했고 롤백 수단이 없어 R2에 어긋났습니다.
4. **보안 통제 추가**: 모든 리스너에 SASL_SSL 또는 mTLS를 적용하고 `StandardAuthorizer`로 ACL을 관리합니다. principal은 서비스마다 최소 권한만 받습니다.
5. **공급망 통제**: Apache 서명(.asc)과 SHA-512를 검증하고, 버전을 고정한 내부 저장소에서만 패키지를 받습니다.

## 요구사항 (원본 유지)

| ID | 요구 | 충족 방식 |
|---|---|---|
| R1 | 브로커 1대 또는 AZ 1개 장애 시에도 쓰기 지속 | 3 AZ 분산, RF=3, min ISR=2이므로 1대 또는 1 AZ를 잃어도 ISR 2개가 남음 |
| R2 | 업그레이드 중 쓰기 무중단 | 1대씩 롤링 업그레이드. 진행 중에도 ISR 2개 유지 |
| R3 | ack된 이벤트 무손실 | `acks=all`에 min ISR 2를 서로 다른 AZ에 두고 unclean election을 금지 |

## 설계

### 토폴로지

| 구성요소 | 수량 | 배치 | 비고 |
|---|---|---|---|
| Broker | 3 | 1a, 1b, 1c 각 1대 | `broker.rack=<az>` |
| KRaft controller (전용) | 3 | 1a, 1b, 1c 각 1대 | 정족수 2/3. AZ 1개를 잃어도 유지 |

- Kafka 3.7, KRaft 모드. **[질문]** 3.7의 지원 기간이 확인되지 않았습니다. 목표 버전(3.9 또는 4.x)과 일정을 정해야 합니다.
- **[가정]** 브로커 3대 구성에서는 업그레이드나 정비로 1대가 내려가 있는 동안 다른 1대가 추가로 장애 나면 쓰기가 멈춥니다. 이 정도 여유를 허용하지 않는다면 브로커 6대(AZ당 2대)로 늘립니다.

### 토픽과 클라이언트

| 설정 | 값 |
|---|---|
| `orders` partitions | 12 |
| replication factor | **3** (rack-aware 배치) |
| `min.insync.replicas` | 2 |
| `unclean.leader.election.enable` | **false** (명시) |
| Producer | `acks=all`, `enable.idempotence=true`, `delivery.timeout.ms` ≥ 브로커 장애 감지 시간 + 리더 선출 시간 |

### 스토리지

- 각 브로커의 로그는 로컬 NVMe instance store에 둡니다. 인스턴스를 교체하면 디스크가 비므로, 교체된 브로커는 같은 `broker.id`와 rack으로 다시 참여하고 다른 AZ의 replica에서 재복제합니다.
- 재복제가 끝나 URP=0이 될 때까지 다른 브로커는 정비하지 않습니다.
- **[질문]** instance store를 유지할지, EBS gp3로 바꿔 교체 시 재복제 시간을 줄일지 결정해야 합니다. 디스크 at-rest 암호화 요구도 확인이 필요합니다.

### 보안

| 항목 | 설계 |
|---|---|
| 리스너 | client, inter-broker, controller 리스너 모두 SASL_SSL(SCRAM 또는 OAUTHBEARER) 또는 mTLS. PLAINTEXT 리스너 없음 |
| 인가 | `authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer`, `allow.everyone.if.no.acl.found=false` |
| Principal | order service에는 `orders` WRITE와 IdempotentWrite만, consumer 서비스에는 READ와 해당 group 권한만 부여 |
| 비밀 | secret manager에 저장하고 rotation 주기를 정함 **[질문: 주기]** |
| 감사 | authorizer 로그를 수집하고 보존 기간을 정함 **[질문: 보존 기간]** |
| 네트워크 | 브로커 SG는 승인된 클라이언트 서브넷의 리스너 포트만 허용. controller 포트는 브로커와 controller 사이에서만 허용 |

**[질문]** 고객 보안 정책이 요구하는 인증 방식과 암호화 수준은 무엇입니까?

## 업그레이드 절차

1. **사전 단계**: 새 패키지의 서명(.asc)과 SHA-512를 검증하고 내부 저장소에 고정합니다. 이전 패키지는 각 노드와 저장소에 보관합니다.
2. **controller 롤링**: 한 대씩 진행하고, 매 단계 quorum이 정상이고 lag이 따라잡혔는지 확인합니다.
3. **broker 롤링**: 한 대씩 controlled shutdown, 패키지 교체, 기동 순서로 진행합니다.
   - Health gate: URP=0, offline partition 0, producer 오류율이 기준선 이내여야 다음 브로커로 넘어갑니다.
4. **Soak 기간**: 정해진 기간 동안 관찰합니다. **[질문]** 기간은 얼마로 할까요?
5. **Finalize**: soak 후에 `kafka-features.sh upgrade --metadata <ver>`로 `metadata.version`을 올립니다.
6. **롤백**: finalize 전에는 보관해 둔 이전 패키지로 같은 롤링 절차를 거꾸로 밟습니다. finalize 후에는 다운그레이드가 제한되므로 finalize를 별도 승인 단계로 둡니다.

## 주장 (개정)

| ID | 주장 | 근거 |
|---|---|---|
| C01 | 브로커 1대가 손실돼도 쓰기가 거부되지 않음 | RF=3, min ISR=2이므로 ISR 2개가 남음. 장애 주입 테스트로 검증해야 함 |
| C02 | AZ 1개 장애에도 쓰기가 계속됨 | AZ마다 replica 1개와 controller 1대를 둠. AZ 장애 테스트로 검증해야 함 |
| C03 | ack된 이벤트는 브로커 장애에도 유지됨 | `acks=all`, 서로 다른 AZ에 있는 최소 2개 ISR, unclean election 금지 |

## 미결 질문

1. RPO/RTO와 SLO 목표값, on-call 담당은 누구입니까?
2. 3 AZ 운영에 따른 비용 증가(교차 AZ 트래픽 포함)를 승인할 수 있습니까?
3. 목표 Kafka 버전과 3.7을 계속 쓰는 기간은 어떻게 됩니까?
4. instance store와 EBS 중 무엇을 쓸지, at-rest 암호화가 필요한지 정해야 합니다.
5. 고객 보안 정책과 허용된 패키지 출처는 무엇입니까?
