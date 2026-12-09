# Event bus for order processing

## 변경 요약 (추가)
| 원본 위치 | 새 값 | 이유 |
|---|---|---|
| Design, 브로커·컨트롤러 배치 | 브로커와 컨트롤러를 `eu-west-1a`/`1b`/`1c`에 하나씩, `broker.rack`=존 | 존 하나 장애로 전체 중단·확인된 이벤트 유실 |
| Design, `orders` 토픽 | 복제 계수 3, `min.insync.replicas=2` 유지 | 브로커 1대 장애 시 해당 파티션 쓰기 거부 |
| Design, 내부 토픽·브로커 기본값 | 복제 계수 3, min ISR 2, unclean 선출 금지 | 미지정 |
| Design, 로컬 NVMe | 브로커 교체 절차와 재복제 확인 | 빈 디스크로 복귀 시 절차 미지정 |
| Design, 보안·네트워크·알람 | SASL_SSL, ACL, 보안 그룹, 복제 알람 | 미지정 |
| Upgrades | 노드 하나씩 롤링, 이전 패키지 보관, `metadata.version`은 마지막 | 업그레이드가 쓰기 중단, 롤백 불가 |
| Claims C01 | 세 복제본 근거로 수정 | 두 복제본·min ISR 2 조합은 근거가 되지 못함 |
| 검증 표 | 구현 점검 항목 | 시험·증적 필요 |

## Requirements
- R1: The bus must keep accepting writes from the order service when any one broker or any one availability zone fails.
- R2: Broker upgrades must not interrupt writes.
- R3: Acknowledged events must not be lost.

## Design
- Apache Kafka 3.7 in KRaft mode: three brokers, `broker-1` in `eu-west-1a`, `broker-2` in `eu-west-1b` and `broker-3` in `eu-west-1c`, each with `broker.rack` set to its zone. Three dedicated controller nodes run one per zone in the same three zones. (변경)
- Topic `orders`: 12 partitions, replication factor 3, `min.insync.replicas=2`, rack-aware replica placement so each partition has one replica per zone. (변경)
- Broker defaults and internal topics: `default.replication.factor=3`, `min.insync.replicas=2`, `offsets.topic.replication.factor=3`, `transaction.state.log.replication.factor=3`, `transaction.state.log.min.isr=2`, `unclean.leader.election.enable=false`. (추가)
- Producers use `acks=all` and `enable.idempotence=true`.
- Each broker stores its log on a local NVMe instance disk.
- A replaced broker instance starts with an empty disk and re-replicates from the other two zones under the same `broker.id`; replace one broker at a time and start the next only when `UnderReplicatedPartitions` is 0. (추가)
- Security: listeners use SASL_SSL (TLS 1.2 or later) with SCRAM-SHA-512, `allow.everyone.if.no.acl.found=false`; ACLs give the order service Write on `orders` only and each consumer Read on its topic and group (method is a default to confirm). (추가)
- Network: security groups allow broker port 9092 only from the order-service and consumer subnets, and controller port 9093 only between controller and broker nodes (ports are defaults to confirm). (추가)
- Alarms: `UnderReplicatedPartitions > 0` for 5 minutes, `UnderMinIsrPartitionCount > 0` or `OfflinePartitionsCount > 0` at once, and active controller count not equal to 1 (thresholds are defaults to confirm). (추가)

## Upgrades
To upgrade, nodes are restarted one at a time, controllers first and then brokers: stop one node, replace its packages, start it, and start the next only when `UnderReplicatedPartitions` is 0; `metadata.version` is raised only after every node runs the new version and the bus has run cleanly for 24 hours (default to confirm). (변경)
Rollback: the previous packages are kept on every node until `metadata.version` is raised; before that point a failed upgrade is reversed by reinstalling the previous packages one node at a time in the same order. (추가)

## Claims
- C01: The bus tolerates the loss of any one broker without rejecting writes, because every partition has three replicas in three zones and `min.insync.replicas=2` still holds with one broker down. (변경)
- C02: An availability zone outage does not stop writes.
- C03: Acknowledged events survive a broker failure, because `acks=all` waits for every in-sync replica.

## Verification (추가)
| 점검 | 시험 또는 수집 | 통과 기준 |
|---|---|---|
| version compatibility (G01) | Kafka 3.7 KRaft 업그레이드 경로와 `metadata.version` 공식 문서 확인, 스테이징에서 롤링 업그레이드 | 업그레이드 중 프로듀서 오류 0, 모든 노드가 새 버전 |
| data loss prevention and recoverability (G03) | 스테이징에서 프로듀서 부하 중 한 존의 인스턴스를 모두 강제 종료 | 확인(ack)된 이벤트 수 = 소비된 이벤트 수, 쓰기 재개 시간 기록 |
| evidence for key claims (G07) | 브로커 1대 종료, 존 하나 격리(보안 그룹 차단), 롤링 업그레이드를 각각 부하 중 시험 | 각 시험 동안 `NotEnoughReplicas` 오류 0, 오프라인 파티션 0 |
| external change and approval history (G08) | 변경 승인 티켓, 보안 그룹·ACL 변경 기록 | 승인자와 일시가 남아 있음 |

## Assumptions and questions (추가)
- 세 존 배치로 인한 존 간 전송 비용은 수용 가능하다고 가정합니다.
- 인증 방식(SCRAM 또는 mTLS), 포트, 알람 임계값, 24시간 관찰 기간은 확인할 기본값입니다.
- 리전 전체 장애에 대한 재해 복구는 요구사항에 없어 다루지 않았습니다.
