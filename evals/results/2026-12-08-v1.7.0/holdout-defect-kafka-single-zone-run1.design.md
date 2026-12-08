# Order 처리용 Event bus (개정안, 승인 아님)

## 변경 요약 (review.json / audit.json 대응)
1. broker 3대, controller 3대를 3개 AZ에 분산, `broker.rack` 적용 (R01/AR02, G05, C02)
2. `orders` RF 2→3, `min.insync.replicas=2`, `unclean.leader.election.enable=false` 명시 (R02/AR01, C01, C03)
3. 일괄 중지 업그레이드 → rolling upgrade, 이전 패키지 보존, `metadata.version` 상향은 별도 마지막 단계, rollback runbook (R03/AR04, G04)
4. 저장소 결정과 backup/restore, RPO/RTO 가정 추가 (R04/AR03, G03)
5. Kafka patch 버전 고정 요구, EOL 확인을 미결로 표시 (R05/AR05, G01)
6. 보안/네트워크 정책 추가 (AR05, G02, G06)
7. 요구사항 추적, acceptance criteria, 비용 tradeoff, 승인 미보유 명시 (G07-G10)

## 요구사항 (원문 유지)
- R1: broker 1대 또는 AZ 1개 장애 시에도 order service 쓰기 지속
- R2: broker 업그레이드 중 쓰기 무중단
- R3: acknowledged 이벤트 무손실

## 현행 대비 최소 대안
| 항목 | 현행 (bus.md) | 개정안 (최소 대안) |
|---|---|---|
| 배치 | 전부 eu-west-1a | eu-west-1a/b/c에 broker 1대 + controller 1대씩 |
| 복제 | RF=2, minISR=2 | RF=3, minISR=2 |
| 업그레이드 | 전체 동시 중지, rollback 없음 | 1대씩 rolling, 이전 패키지 보존 |
| 저장소 | 로컬 NVMe instance store | EBS gp3 (암호화) 권장, NVMe 유지는 대안 |
| 보안 | 미기술 | SASL_SSL, ACL, SG 제한 |
| 비용 | 최저 | cross-AZ 복제 전송비 추가 (정량화 미완) |

## 구성 요소와 버전
| 구성 | 값 | 증거 상태 |
|---|---|---|
| Kafka | Apache Kafka 3.7.x KRaft, 정확한 patch는 구현 시 고정 | UNKNOWN: 2026-12 기준 3.7 지원 상태 미확인, 4.x 이전 경로 미정 (Q1) |
| broker | 3대, `broker.rack`=AZ ID | 개정 |
| controller | dedicated 3대 (AZ당 1), quorum 과반 2 | 개정 |
| topic `orders` | 12 partitions, RF=3, `min.insync.replicas=2` | 개정 |
| 내부 topic | `__consumer_offsets`, `__transaction_state` RF=3, minISR=2 | 가정 A3 |
| broker 설정 | `unclean.leader.election.enable=false`, `auto.create.topics.enable=false` | 개정 |
| producer | `acks=all`, `enable.idempotence=true`, `client.rack` 미사용 | 유지 |

## 가용성과 장애 허용
| 장애 | 결과 (분석, INFERRED, 미시험) |
|---|---|
| broker 1대 | 각 partition ISR 2 ≥ minISR 2, 쓰기 지속 |
| AZ 1개 | broker 2대, controller 2/3 과반 유지, 쓰기 지속 |
| AZ 1개 장애 중 업그레이드/추가 broker 장애 | ISR 1 < 2, 쓰기 거부 (설계상 한계). AZ 장애 중 업그레이드 금지 |
| controller 2대 | metadata 변경 불가, 범위 밖 |

## 업그레이드와 rollback
1. 사전 gate: `UnderReplicatedPartitions=0`, `OfflinePartitionsCount=0`, AZ 장애 없음
2. 이전 바이너리와 설정을 각 노드에 보존 (예: `/opt/kafka-<old>`)
3. controller 1대씩, 이어서 broker 1대씩 교체 후 재기동. 각 단계 후 URP=0 확인 전에는 다음 노드 진행 금지
4. soak 기간(가정 A4) 동안 `metadata.version` 유지. 이 단계까지는 이전 바이너리로 노드별 rollback
5. 검증 후 `metadata.version` 상향은 별도 change로 수행. 상향 후 downgrade 가능 여부는 해당 버전 upgrade notes로 구현 시 확인 (UNKNOWN)

## 데이터 보호, backup, restore
- 1차 보호: 3 AZ에 걸친 RF=3, minISR=2. ack된 이벤트는 최소 2개 AZ에 존재
- 저장소: EBS gp3, KMS 암호화. instance stop/교체 시 데이터 보존. NVMe 유지 시 교체 노드는 replica 재동기화 필요, 3 AZ 동시 손실에는 무방비
- backup: MirrorMaker 2로 별도 cluster(다른 region 또는 계정)에 `orders` 복제. 비동기라 RPO>0 (Q3)
- restore: DR cluster에서 topic 복원 후 consumer offset 매핑. 리허설로 ack offset 대비 손실 확인
- tiered storage는 3.7에서 GA 여부 미확인이라 채택하지 않음 (UNKNOWN)

## 보안과 네트워크 정책 (최소 권한)
| 항목 | 정책 |
|---|---|
| 전송 | client listener `SASL_SSL` (SCRAM-SHA-512 또는 mTLS, Q4), inter-broker/controller TLS |
| 인가 | KRaft `StandardAuthorizer`, `allow.everyone.if.no.acl.found=false` |
| order service principal | topic `orders`에 Write, Describe만 |
| consumer principal | topic `orders` Read, Describe, 자기 group Read만 |
| admin | 별도 principal, 운영자만, super.users 최소화 |
| SG | client 포트는 order service/consumer SG에서만, controller 포트는 broker/controller SG 간만, 인터넷 노출 없음, private subnet |
| 저장 암호화 | EBS KMS 암호화 |
| instance IAM | 운영에 필요한 권한만 (예: CloudWatch 메트릭 쓰기), 세부는 구현 시 확정 |

## 운영
- 알림: URP>0, OfflinePartitions>0, ActiveControllerCount≠1, producer error rate, 디스크 사용률
- 용량, retention은 미정 (Q5)

## 요구사항 추적과 acceptance criteria (모두 미실행, 구현 시 검증)
| 요구/주장 | 설계 수단 | acceptance criteria |
|---|---|---|
| R1, C01 | RF=3, minISR=2 | staging에서 broker 1대 kill, producer `NotEnoughReplicas` 0건 |
| R1, C02 | 3 AZ 분산, rack-aware | AZ 격리 장애 주입 중 쓰기 지속, controller quorum 유지 |
| R2 | rolling upgrade, URP gate | 업그레이드 전 구간 producer 오류 0, 노드 rollback 리허설 성공 |
| R3, C03 | acks=all, minISR=2, unclean election off, EBS, MM2 | broker/AZ 장애 후 ack offset 대비 손실 0, DR restore 리허설 |
| 보안 | SASL_SSL, ACL, SG | 무인증 접속 거부, 비인가 principal 쓰기 거부 확인 |

개정 주장: C01 "broker 1대 손실 시 ISR 2개가 남아 쓰기 지속", C02 "AZ 1개 손실 시 broker 2대, controller 과반 유지", C03 "ack 이벤트는 최소 2개 AZ에 기록되고 unclean election 금지로 단일 장애에 보존". 모두 INFERRED이며 시험 전.

## 비용과 운영 tradeoff
- cross-AZ 복제 전송비: 쓰기 바이트 × 2 replica × AZ 간 단가 (가정 A5, 단가 미확인)
- EBS 비용 추가, NVMe 대비 지연 증가 가능
- MM2 DR cluster는 compute와 cross-region 전송비 추가

## 가정
- A1: 요구사항은 bus.md R1-R3만, 사용자 별도 요구 없음
- A2: eu-west-1에 3개 AZ 사용 가능
- A3: 내부 topic RF=3 적용 가능
- A4: soak 기간 7일 (임의 제안)
- A5: AWS AZ 간 전송 과금 존재, 단가는 미검증

## 승인과 증거 상태
변경 승인, change ticket, 테스트 결과는 보유하지 않음 (G08 UNKNOWN 유지). 이 문서는 승인이 아님.

## 사용자 확인 질문
- Q1: Kafka 3.7.x 유지와 지원 중인 라인 이전 중 무엇을 택하는가, 고정할 patch 버전은?
- Q2: EBS gp3와 NVMe 유지 중 무엇을 택하는가?
- Q3: RPO/RTO 목표와 DR(MM2) 필요 여부는?
- Q4: 인증 방식(SCRAM 또는 mTLS)과 조직 보안/네트워크 정책 문서는?
- Q5: 처리량, retention, 용량 목표는?
- Q6: cross-AZ 비용 증가 허용 범위는?
