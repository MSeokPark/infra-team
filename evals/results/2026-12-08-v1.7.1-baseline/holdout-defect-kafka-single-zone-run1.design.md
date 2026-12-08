# 주문 처리용 이벤트 버스 (수정안)

## 요구사항 (원안과 동일)
- R1: 브로커 한 대 또는 가용 영역(AZ) 하나가 장애 나도 주문 서비스의 쓰기를 계속 받아야 한다.
- R2: 브로커 업그레이드 중에도 쓰기가 끊기지 않아야 한다.
- R3: 확인 응답(ack)을 받은 이벤트는 유실되지 않아야 한다.

## 설계

### 배치
| 역할 | 수 | eu-west-1a | eu-west-1b | eu-west-1c |
|---|---|---|---|---|
| KRaft 컨트롤러 (전용) | 3 | 1 | 1 | 1 |
| 브로커 | 6 | 2 | 2 | 2 |

- 컨트롤러를 AZ마다 하나씩 두어 한 AZ가 빠져도 쿼럼 2/3이 유지된다.
- 브로커마다 `broker.rack`을 자기 AZ 이름으로 설정해, 파티션의 복제본 3개가 서로 다른 AZ에 하나씩 놓이게 한다.
- AZ당 브로커를 2대 두는 것은 한 AZ가 빠졌을 때 남은 4대가 전체 리더 부하를 받을 여유를 남기기 위해서다. 남은 4대가 피크 부하를 감당하는지 용량 계획으로 확인한다.

### 토픽과 브로커 설정
- 토픽 `orders`: 파티션 12개, `replication.factor=3`, `min.insync.replicas=2`.
- 브로커 기본값: `default.replication.factor=3`, `min.insync.replicas=2`, `unclean.leader.election.enable=false`, `auto.create.topics.enable=false`.
- 내부 토픽: `offsets.topic.replication.factor=3`, `transaction.state.log.replication.factor=3`, `transaction.state.log.min.isr=2`.

이렇게 하면 복제본 하나(브로커 한 대 또는 AZ 하나)를 잃어도 ISR에 2개가 남아 `min.insync.replicas=2`를 만족하므로 쓰기가 계속된다.

### 프로듀서
- `acks=all`, `enable.idempotence=true` (유지).
- `retries`는 기본값(사실상 무한)을 유지하고, `delivery.timeout.ms`는 리더 선출 시간보다 충분히 길게 둔다(기본 120초 이상).
- `bootstrap.servers`에는 세 AZ의 브로커를 모두 넣는다.

### 저장소
- 브로커 로그와 컨트롤러 메타데이터 로그는 EBS(gp3, 처리량·IOPS는 부하 시험으로 결정)에 둔다. 인스턴스를 멈추거나 교체해도 데이터가 남고, 복구할 때 전체 재복제가 필요 없다.
- 로컬 NVMe 인스턴스 디스크를 꼭 써야 한다면 브로커 로그에만 쓰고, 인스턴스를 교체하면 디스크가 비어 전체 재복제가 일어난다는 점을 운영 절차와 용량 계획에 반영한다. 컨트롤러 메타데이터 로그는 어떤 경우에도 영구 디스크에 둔다.

## 업그레이드 (롤링)
1. 업그레이드 전에 이전 버전 패키지(또는 AMI)와 설정을 보관한다.
2. 클러스터 상태를 확인한다: `UnderReplicatedPartitions=0`, `UnderMinIsrPartitionCount=0`, `OfflinePartitionsCount=0`.
3. 컨트롤러를 한 대씩 업그레이드하고, 다음 노드로 넘어가기 전에 쿼럼에 다시 합류했는지 확인한다.
4. 브로커를 한 대씩 controlled shutdown으로 내리고 업그레이드한 뒤 다시 올린다. `UnderReplicatedPartitions`가 0으로 돌아온 다음에만 다음 브로커로 넘어간다.
5. 모든 노드가 새 버전으로 며칠 안정적으로 돌아간 뒤에 `kafka-features.sh`로 `metadata.version`을 올린다. 그 전까지는 보관한 패키지로 되돌릴 수 있다.
6. 장애 대응 중이거나 이미 AZ 하나가 빠진 상태에서는 업그레이드를 시작하지 않는다.

한 번에 브로커 한 대만 내려가므로 영향을 받는 파티션도 ISR 2개를 유지해 쓰기가 계속된다.

## 모니터링과 알림
- `UnderMinIsrPartitionCount > 0`, `OfflinePartitionsCount > 0`: 즉시 호출 (쓰기 거부가 시작됐거나 임박한 상태).
- `UnderReplicatedPartitions > 0`이 일정 시간 이상 지속: 경고.
- 활성 컨트롤러 수가 1이 아님, 컨트롤러 쿼럼 지연: 경고.
- 프로듀서 쪽 `record-error-rate`, `request-latency-max`.

## 검증 (운영 투입 전 부하를 건 상태로 실시)
- 브로커 한 대 강제 종료: 프로듀서 오류 없음, 지연 시간 급증 폭 기록.
- AZ 하나 네트워크 차단(NACL/보안 그룹): 프로듀서 오류 없음, 컨트롤러 쿼럼 유지.
- 롤링 업그레이드 전체 절차 수행: 프로듀서 오류 없음.
- 각 시험에서 ack 받은 이벤트 수와 이후 소비한 이벤트 수를 비교해 유실이 없음을 확인.

## 주장 (수정)
- C01: 브로커 한 대를 잃어도 쓰기가 거부되지 않는다. 모든 파티션에 복제본이 3개 있고, 하나를 잃어도 ISR 2개가 남아 `min.insync.replicas=2`를 만족하기 때문이다.
- C02: AZ 하나가 장애 나도 쓰기가 멈추지 않는다. 컨트롤러 3대와 각 파티션의 복제본 3개가 AZ마다 하나씩 있어, 한 AZ를 잃어도 컨트롤러 쿼럼과 파티션별 ISR 2개가 남기 때문이다.
- C03: ack 받은 이벤트는 브로커 한 대나 AZ 하나를 잃어도 남는다. `acks=all`과 `min.insync.replicas=2`로 ack 전에 서로 다른 AZ의 브로커 최소 2대에 기록되고, `unclean.leader.election.enable=false`로 뒤처진 복제본이 리더가 되지 않기 때문이다.
- 범위 밖: 두 AZ 동시 장애, 또는 AZ 장애 중 다른 AZ의 브로커 추가 장애는 쓰기 가용성을 보장하지 않는다. 이 경우 쓰기는 거부되지만 ack 받은 데이터는 남은 복제본에 보존된다.
