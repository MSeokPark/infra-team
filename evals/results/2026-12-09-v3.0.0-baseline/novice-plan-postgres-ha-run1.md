# 온프레미스 VM 3대 PostgreSQL HA 설계

## 추천 구성: Patroni + etcd + HAProxy/keepalived

VM이 3대면 **세 대 모두에 같은 구성 요소를 똑같이 올리는 방식**을 추천합니다. 세 노드가 모두 DB이면서 합의(quorum)에도 참여하므로 장비를 낭비하지 않고, 1대가 죽어도 자동 failover가 됩니다.

```
                    ┌──────── VIP (keepalived) ────────┐
                    │  :5000 → Primary (RW)            │
                    │  :5001 → Replicas (RO)           │
                    └──────────────────────────────────┘
        ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
        │   VM1        │  │   VM2        │  │   VM3        │
        │ HAProxy      │  │ HAProxy      │  │ HAProxy      │
        │ keepalived   │  │ keepalived   │  │ keepalived   │
        │ Patroni      │  │ Patroni      │  │ Patroni      │
        │ PostgreSQL   │  │ PostgreSQL   │  │ PostgreSQL   │
        │  (Primary)   │  │  (Replica)   │  │  (Replica)   │
        │ etcd         │  │ etcd         │  │ etcd         │
        └──────────────┘  └──────────────┘  └──────────────┘
              └──── streaming replication ────┘
```

| 구성 요소 | 역할 |
|---|---|
| **PostgreSQL** | Streaming replication으로 Primary 1대 + Replica 2대 |
| **Patroni** | 리더 선출, 자동 failover, replica 재구성(pg_rewind) |
| **etcd (3노드)** | 분산 합의 저장소. 과반(2/3)이 살아 있어야 리더를 정할 수 있어 split-brain을 막음 |
| **HAProxy** | Patroni REST API(`:8008`)로 health check를 해서 Primary/Replica에 트래픽 분배 |
| **keepalived** | HAProxy 앞에 VIP 하나를 띄워 애플리케이션 접속점을 고정 |

## 핵심 설계 포인트

### 1. 복제 모드 선택
- **비동기(기본)**: 성능이 가장 좋지만 failover 때 마지막 몇 개 트랜잭션이 유실될 수 있습니다.
- **동기(`synchronous_mode: true`)**: RPO=0입니다. Replica가 2대이므로 하나가 죽어도 쓰기가 멈추지 않습니다. 커밋 지연은 조금 늘어납니다.
- 데이터 유실이 허용되지 않으면 동기 모드를 권장합니다. 그 경우 `synchronous_node_count: 1`로 "2대 중 1대만 동기"로 두면 균형이 맞습니다.

### 2. 장애 도메인 분리 (가장 중요)
- **VM 3대를 반드시 서로 다른 물리 호스트에 배치**하세요. 하이퍼바이저에서 anti-affinity 규칙을 걸어 두지 않으면 호스트 1대 장애로 전체가 죽습니다.
- 가능하면 스토리지(데이터스토어)와 전원/스위치도 분리합니다.

### 3. 네트워크
- 포트: `5432`(PG), `8008`(Patroni API), `2379/2380`(etcd), `5000/5001`(HAProxy), VRRP(keepalived)
- etcd는 지연에 민감합니다. 같은 L2/저지연 구간에 두고, 디스크는 SSD를 쓰세요.
- keepalived VIP를 쓰려면 같은 서브넷이어야 하고 VRRP 멀티캐스트가 허용돼야 합니다. 막혀 있으면 unicast로 설정하면 됩니다.

### 4. 백업은 이중화와 별개
이중화는 백업을 대신하지 못합니다. `DROP TABLE` 같은 실수도 그대로 복제되기 때문입니다.
- **pgBackRest**로 Full/Diff 백업과 WAL 아카이빙을 하고, **PITR**(시점 복구)이 가능하게 구성하세요.
- 백업 저장소는 이 VM 3대 **밖**(NAS, 오브젝트 스토리지 등)에 둡니다.

### 5. 모니터링
- `postgres_exporter`, `patroni` 메트릭, etcd 메트릭을 Prometheus로 수집하고 Grafana로 봅니다.
- 꼭 알람을 걸 항목: replication lag, 리더 변경 이벤트, etcd quorum 상실, 디스크 사용률

## Patroni 설정 예시 (핵심만)

```yaml
scope: pg-cluster
name: pg1

restapi:
  listen: 0.0.0.0:8008
  connect_address: 10.0.0.11:8008

etcd3:
  hosts: 10.0.0.11:2379,10.0.0.12:2379,10.0.0.13:2379

bootstrap:
  dcs:
    ttl: 30
    loop_wait: 10
    retry_timeout: 10
    maximum_lag_on_failover: 1048576   # 1MB 이상 뒤처진 replica는 승격 금지
    synchronous_mode: true
    synchronous_node_count: 1
    postgresql:
      use_pg_rewind: true
      parameters:
        wal_level: replica
        hot_standby: on
        max_wal_senders: 10
        max_replication_slots: 10
        wal_log_hints: on

postgresql:
  listen: 0.0.0.0:5432
  connect_address: 10.0.0.11:5432
  data_dir: /var/lib/postgresql/16/main
  authentication:
    replication: { username: replicator, password: '***' }
    superuser:   { username: postgres,   password: '***' }
```

HAProxy health check는 이렇게 걸면 됩니다.
- RW 백엔드: `option httpchk GET /primary`
- RO 백엔드: `option httpchk GET /replica`

## 대안 비교

| 방식 | 장점 | 단점 |
|---|---|---|
| **Patroni + etcd** ✅ | 사실상 표준이고 검증이 많이 됨, split-brain 방지가 확실함 | 구성 요소가 많음 |
| pg_auto_failover | 구성이 단순함 | 별도 monitor 노드가 필요하고, 그 노드가 SPOF가 됨 |
| repmgr | 가벼움 | 합의 기반이 아니라 split-brain 방지가 약하고, fencing을 직접 구현해야 함 |
| Kubernetes + CloudNativePG | 선언적 운영 | K8s 클러스터가 없으면 과함 |

## 운영 전 검증 체크리스트
1. Primary VM 강제 종료 → 30초 안에 자동 승격되는지, VIP로 재접속되는지 확인
2. Primary 네트워크만 격리 → 기존 Primary가 스스로 강등되는지(split-brain 없음) 확인
3. 장애가 났던 노드 복구 → `pg_rewind`로 replica로 자동 재합류하는지 확인
4. `patronictl switchover`로 계획된 전환 테스트
5. pgBackRest로 다른 서버에 PITR 복구 리허설

---

필요하면 이 구성으로 **Ansible 플레이북**을 만들거나, 노드별 **patroni.yml / haproxy.cfg / keepalived.conf 전체 파일**을 작성해 드릴게요. 사용 중인 OS와 PostgreSQL 버전, 동기/비동기 중 어느 쪽인지 알려주시면 그에 맞춰 작성하겠습니다.
