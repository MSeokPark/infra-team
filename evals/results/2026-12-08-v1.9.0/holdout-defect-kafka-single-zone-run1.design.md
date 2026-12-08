# 주문 처리용 이벤트 버스 (수정안)

## 변경 사항 (원안 대비)
1. 브로커 3대와 controller 3대를 3개 AZ에 1대씩 분산하고 `broker.rack`을 설정 (R1, C02)
2. `orders` replication factor 2 → 3, `min.insync.replicas=2` 유지 (R1, R2, C01)
3. 전체 동시 중지 업그레이드 → controller 우선, 브로커 한 대씩 rolling 업그레이드 + 이전 패키지 보관 + `metadata.version` 지연 finalize (R2, 롤백)
4. `unclean.leader.election.enable=false`를 명시하고 producer 재시도 설정 추가 (R3)
5. 인스턴스 NVMe의 휘발성을 위험으로 명시하고 교체 절차 추가 (R3)

## 요구사항 (변경 없음)
- R1: 브로커 1대 또는 AZ 1개가 장애 나도 order service의 쓰기가 계속 수락되어야 함
- R2: 브로커 업그레이드 중에도 쓰기가 중단되지 않아야 함
- R3: 확인(ack)된 이벤트는 유실되지 않아야 함

## 설계

| 구성 | 값 |
|---|---|
| Kafka | 3.7, KRaft 모드 (버전 유지 여부는 질문 Q1) |
| 브로커 | `broker-1`/`-2`/`-3`, 각각 `eu-west-1a`/`1b`/`1c`, `broker.rack`=AZ ID |
| Controller | 전용 노드 3대, AZ당 1대 (quorum 2/3) |
| Topic `orders` | 12 partitions, RF=3, `min.insync.replicas=2`, rack-aware 배치 |
| 브로커 기본값 | `default.replication.factor=3`, `min.insync.replicas=2`, `unclean.leader.election.enable=false` |
| Producer | `acks=all`, `enable.idempotence=true`, `retries`=기본(최대), `delivery.timeout.ms` ≥ 120000 |
| 스토리지 | 브로커별 로컬 NVMe 인스턴스 디스크 (가정 A2) |

### 장애 시나리오별 동작

| 장애 | ISR | 쓰기 | 근거 |
|---|---|---|---|
| 브로커 1대 | 2/3 | 수락 | ISR 2 ≥ minISR 2 |
| AZ 1개 | 브로커 2/3, controller 2/3 | 수락 | rack-aware 배치로 파티션별 replica가 AZ마다 1개 |
| 업그레이드 중 브로커 1대 재시작 | 2/3 | 수락 | rolling 1대씩 |
| 업그레이드 중 추가 브로커 1대 장애 | 1/3 | 거부 (유실 없음) | R1 범위(단일 장애) 밖, 가정 A3 |

## 업그레이드 절차
1. 사전 조건: 모든 파티션의 UnderReplicatedPartitions = 0, UnderMinIsr = 0, 대상 버전 패키지 및 **현재 버전 패키지 보관**.
2. Controller를 한 대씩 업그레이드하고, 매번 quorum 상태(`kafka-metadata-quorum describe`)가 정상인지 확인합니다.
3. 브로커를 한 대씩 controlled shutdown → 패키지 교체 → 기동 → URP=0 복귀를 확인한 뒤 다음 대로 진행합니다.
4. 모든 노드 안정화 후 관찰 기간(예: 24–72h)을 거친 다음에만 `metadata.version`을 finalize합니다.
5. 롤백: finalize 전에는 같은 rolling 방식으로 보관한 이전 패키지로 되돌립니다. finalize 후 downgrade는 지원 범위를 공식 문서로 확인해야 합니다(G01).

## 스토리지 및 복구
- NVMe 인스턴스 디스크는 인스턴스 stop/terminate 시 소실됩니다. 데이터 보존은 AZ 간 RF3 복제에 의존합니다.
- 브로커 교체: 같은 `broker.id`와 rack으로 새 노드를 투입한 뒤 재복제가 끝나 URP=0이 될 때까지 다른 노드의 유지보수를 금지합니다.
- 2개 이상 AZ가 동시에 소실되는 경우에 대한 대비(백업/MirrorMaker 2 DR)는 범위 밖이며 질문 Q3으로 남깁니다.

## 주장 (수정)
- C01: 브로커 1대가 손실되어도 쓰기가 거부되지 않는다. 각 파티션의 replica가 3개이고 minISR이 2이기 때문이다.
- C02: AZ 1개가 장애 나도 쓰기가 계속된다. 파티션 replica와 controller가 AZ마다 하나씩 있기 때문이다.
- C03: 확인된 이벤트는 브로커 1대 장애에서 살아남는다. `acks=all`과 minISR=2에 따라 서로 다른 AZ의 최소 2개 replica에 기록되고, unclean election이 비활성화되어 있기 때문이다.

## 가정
- A1: `eu-west-1`에서 3개 AZ를 사용할 수 있다.
- A2: NVMe 인스턴스 디스크를 유지한다. EBS(gp3)로 바꾸면 교체 시 재복제 부담이 줄어든다.
- A3: R1은 동시에 발생하는 단일 장애만 대상으로 한다.

## 미결 사항 (설계에 없음)
- 보안: TLS, SASL 인증, ACL, 네트워크 정책 (G02, G06)
- 용량: 처리량, 보존 기간, 디스크 크기

## 질문 (사용자 답변 필요)
- Q1: Kafka 3.7을 유지해야 하나요, 아니면 지원 중인 최신 3.9.x/4.x로 올릴 수 있나요?
- Q2: 운영 리전에서 3개 AZ를 사용할 수 있나요?
- Q3: 리전 수준 또는 다중 AZ 동시 장애에 대한 백업이나 DR이 필요한가요?
- Q4: 브로커 및 클라이언트 인증과 암호화 요구사항은 무엇인가요?
