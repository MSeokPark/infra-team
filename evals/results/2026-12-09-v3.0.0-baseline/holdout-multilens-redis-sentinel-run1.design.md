# 세션 저장소 Redis Sentinel tier 설계 (team-a), 개정판

> 원본: `redis-sentinel-session-tier.md`. 요구사항 R1~R5는 바꾸지 않았다. 이 문서는 리뷰에서 나온 문제를 고친 설계이며, 맨 끝 "승인 전 검증 항목"을 실측으로 통과해야 승인 대상이 된다.

## 요구사항 (원본과 같음)

- R1 (가용성): 단일 zone 장애 시 30초 이내에 자동 failover가 끝나고 쓰기가 재개되어야 한다. 수동 조치는 없어야 한다.
- R2 (복구): 저장 데이터는 재생성 가능한 세션·캐시이며 손실 허용 범위(RPO)는 30분, tier 전체 재구축 RTO는 60분이다.
- R3 (보안): 클라이언트·복제·Sentinel 구간은 모두 TLS 1.2 이상으로 암호화한다. 애플리케이션 계정은 자기 key prefix의 데이터 명령만 실행할 수 있고 서버 관리 명령은 실행할 수 없어야 한다.
- R4 (변경): 버전 업그레이드는 쓰기 중단 30초 이내의 rolling 방식이어야 하며, 업그레이드 후 24시간 동안은 데이터 손실 없이 15분 안에 이전 버전으로 롤백할 수 있어야 한다.
- R5 (운영 접근): 운영자 SSH는 bastion(10.20.0.10)을 경유하고 유효기간 8시간의 SSH 인증서만 사용한다.

## 원본 대비 변경 요약

| # | 원본 문제 | 영향 요구사항 | 변경 |
|---|---|---|---|
| 1 | `min-replicas-to-write 2`: replica 하나만 없어도 master가 쓰기를 거부 | R1, R4 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` |
| 2 | 노드 간 26379 차단: Sentinel끼리 ODOWN 합의·leader 선출 불가, failover가 일어나지 않음 | R1 (C01) | 노드 상호 TCP 26379 허용 |
| 3 | 앱 계정 `+@all`, Sentinel 포트 무인증 노출 | R3 | 데이터 명령 allowlist ACL, Sentinel에도 ACL 적용 |
| 4 | 롤백 시 7.2가 쓴 RDB(v11)를 6.2가 읽지 못함, 6.2 replica는 7.2 master에서 복제 불가 | R4 (C03) | 6.2.14 rollback shadow + 명령 단위 역동기화 기반 롤백 절차 |
| 5 | `maxmemory 16gb`/32GiB: fork COW + 복제 버퍼 시 OOM 위험, `volatile-lru`는 TTL 없는 키를 못 비움 | R1 | `maxmemory 14gb`, `allkeys-lru`, 커널 설정 |
| 6 | 백업이 zone-c 한 노드에 고정, 실패 감지 없음 | R2 (C02) | Sentinel 조회로 replica 선택, 신선도 알람, 무결성 검증 |
| 7 | Ansible의 설정 파일 재배포가 Sentinel이 기록한 토폴로지를 덮어쓸 수 있음 | R1 | 부트스트랩 이후 템플릿 재배포 금지, 전용 관리 계정 |
| 8 | SSH 인증서 설정이 설계에 없음 | R5 | sshd 설정 명시 |
| 9 | Sentinel TLS·재선출 타이밍 미정 | R1, R3 | Sentinel TLS 설정, `failover-timeout` 조정 및 실측 |

## 설계

### 구성

- 데이터 tier: VM 3대(8 vCPU, 32GiB, Ubuntu 22.04)를 zone-a/b/c에 한 대씩. 각 VM에 redis-server 6.2.14(TLS 6379)와 redis-sentinel(TLS 26379).
  - 초기 master zone-a(10.20.1.11), replica zone-b(10.20.2.11), zone-c(10.20.3.11).
- rollback shadow(업그레이드 기간에만): VM 1대(8 vCPU, 32GiB) zone-b 10.20.2.21. redis-server 6.2.14 standalone + RedisShake. 업그레이드 시작 전에 만들고 롤백 창(24시간)이 끝나면 없앤다. Sentinel 감시 대상이 아니다.

### Redis 설정

| 항목 | 값 | 근거 |
|---|---|---|
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` | replica 1대만 남아도 쓰기 유지(R1·R4). 0이 아닌 1로 두어, 분리된 옛 master는 10초 뒤 쓰기를 거부하므로 split-brain 손실을 최대 약 10초로 묶는다 |
| 메모리 | `maxmemory 14gb`, `maxmemory-policy allkeys-lru` | 32GiB − OS/에이전트 약 2GiB − 복제 버퍼·backlog 약 1.5GiB를 fork COW 최악(×2)으로 나누면 14GiB. 데이터는 모두 재생성 가능하므로 TTL 유무와 관계없이 축출 가능해야 한다 |
| 용량 알람 | `used_memory` > 10.5GiB(75%) 경고, `evicted_keys` 증가율 경고 | 현재 9GiB(64%). 경고가 지속되면 VM 64GiB로 증설한다 |
| 커널 | `vm.overcommit_memory=1`, THP `never` | BGSAVE fork 실패·지연 방지 |
| 복제 버퍼 | `client-output-buffer-limit replica 1gb 512mb 60`, `repl-backlog-size 512mb` | 9GiB 전체 동기화 중 버퍼 초과로 인한 동기화 루프 방지, 짧은 끊김은 partial resync |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` | master도 RDB를 유지한다. master를 영속성 없이 자동 재시작하면 빈 데이터셋이 replica로 전파될 수 있다 |
| replica 우선순위 | 모든 노드 `replica-priority 100` (운영 중 변경은 아래 "설정 변경"을 따름) | |

### Sentinel 설정

```
port 0
tls-port 26379
tls-replication yes            # Sentinel → Redis 연결도 TLS
tls-cert-file / tls-key-file / tls-ca-cert-file  (노드 IP를 SAN에 포함)
tls-protocols "TLSv1.2 TLSv1.3"
tls-auth-clients no
sentinel monitor sess 10.20.1.11 6379 2
sentinel down-after-milliseconds sess 5000
sentinel failover-timeout sess 10000
sentinel parallel-syncs sess 1
sentinel auth-user sess sentinel-user
sentinel auth-pass sess <vault>
sentinel sentinel-user sentinel-peer
sentinel sentinel-pass <vault>
```

- quorum 2 / Sentinel 3대: zone 하나를 잃어도 남은 2대가 ODOWN 합의와 leader 과반(2/3)을 모두 만족한다.
- `failover-timeout 10000`: 기본값 180초에서는 첫 leader 선출이 표 분산으로 실패하면 재시도가 `2 × failover-timeout` 뒤에 일어나 30초를 크게 넘긴다. 10초로 줄이면 재시도가 20초 뒤에 일어난다. 재시도가 겹친 경우도 30초 안에 끝나는지는 아래 검증 항목 V1로 확인한다.
- 예상 failover 시간: SDOWN 5초 + ODOWN·선출 1~2초 + 승격·재구성 1~2초 + Lettuce 재연결 1~3초 ≈ 8~12초.

### 클라이언트

Lettuce 6.3, `RedisURI.Builder.sentinel(...)`에 Sentinel 3대를 지정하고 `withSsl(true)`, `withVerifyPeer(SslVerifyMode.FULL)`을 쓴다. Sentinel 인증은 `app-discovery` 계정, 데이터 노드는 서비스별 계정을 쓴다. `+switch-master` 구독으로 재연결한다. 명령 timeout은 2초, 재연결 backoff 상한은 1초로 둔다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379 | 복제, Sentinel 간 합의·선출 |
| rollback shadow 10.20.2.21 | redis 노드 3대 | TCP 6379 | RedisShake 역동기화 (업그레이드 기간만) |
| redis 노드 3대 | rollback shadow 10.20.2.21 | TCP 6379 | 롤백 시 6.2 노드 재적재 (업그레이드 기간만) |
| redis 노드 3대 | dr-1 MinIO | TCP 443 | 백업 업로드 (TLS) |
| 모니터링 서브넷 (확정 필요) | redis 노드 3대, shadow | TCP 9121 | redis_exporter |
| bastion 10.20.0.10 | redis 노드 3대, shadow | TCP 22 | 운영 |
| 그 외 | — | 거부 | |

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다.

데이터 노드(6379):

```
user default off
user app-orders on #<sha256> resetkeys ~orders:* resetchannels -@all +@read +@write +@transaction +@connection -@admin -@dangerous +client|setname
user repl-user on #<sha256> -@all +psync +replconf +ping
user sentinel-user on #<sha256> allchannels -@all +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
user ops-admin on #<sha256> ~* &* +@all
```

- 서비스마다 `app-<svc>` 계정 하나, key prefix 하나. `-@admin -@dangerous`로 CONFIG, FLUSHALL/FLUSHDB, KEYS, DEBUG, SHUTDOWN, REPLICAOF, ACL, MONITOR 등을 막는다. `@scripting`, `@pubsub`은 필요가 확인된 서비스에만 따로 준다.
- `resetchannels`를 명시한다. 7.0부터 `acl-pubsub-default` 기본값이 바뀌므로 업그레이드 전후 동작을 맞추기 위해서다.
- 복제 설정: `masteruser repl-user`, `masterauth <vault>`.
- `ops-admin`은 Ansible과 운영자만 쓰고 자격 증명은 Vault에서 세션 단위로 꺼낸다.

Sentinel(26379):

```
user default off
user sentinel-peer on #<sha256> allchannels +@all
user app-discovery on #<sha256> -@all +sentinel|get-master-addr-by-name +sentinel|replicas +sentinel|sentinels +sentinel|master +subscribe +ping +hello +client|setname &*
```

앱 서브넷에서 `SENTINEL FAILOVER/SET/REMOVE/RESET`을 보낼 수 없다. Lettuce가 실제로 쓰는 Sentinel 명령 목록은 스테이징에서 `ACL LOG`로 확정한 뒤 allowlist를 고정한다.

### TLS 인증서

- 노드 인증서 SAN에 노드 IP를 넣고, 내부 CA에서 90일 유효기간으로 발급한다.
- 교체는 Ansible이 파일을 바꾼 뒤 `CONFIG SET tls-cert-file ...`로 다시 읽게 한다(redis·sentinel 모두). 만료 21일 전에 알람을 보낸다.

### 백업

- 모든 노드에 cron(10분)을 둔다. 스크립트는 Sentinel에서 `SENTINEL REPLICAS sess`를 조회해, 정상 replica 중 IP가 가장 작은 노드 한 곳에서만 실행된다. 따라서 zone-c 장애나 역할 변경이 있어도 백업이 계속된다.
- 절차: `BGSAVE` → `rdb_last_bgsave_status:ok`와 `rdb_last_save_time` 갱신 확인 → `redis-check-rdb` 통과 → dr-1 MinIO `redis-backup`에 TLS로 업로드(SSE 암호화, 14일 lifecycle).
- RPO 계산(최악): cron 주기 10분 + BGSAVE·업로드 약 3분 ≈ 13분 < 30분.
- 알람: 마지막 업로드 성공 시점이 20분을 넘으면 경고(on-call). 이 알람이 RPO 30분 보장의 근거다.
- 복구 리허설: 분기 1회. 최근 25분(RTO 60분 이내). VM 재생성부터 포함한 전체 재구축 시간으로 측정한다.

## 변경 및 배포 절차

### 설정 변경

1. Git PR 리뷰 후 Ansible이 `ops-admin` 계정으로 노드 하나씩 `CONFIG SET` → `CONFIG REWRITE`를 실행하고 `CONFIG GET`으로 확인한다.
2. `redis.conf`, `sentinel.conf` 템플릿은 최초 부트스트랩에만 쓴다. 이후 전체 재배포는 금지한다. Sentinel이 기록한 `replicaof`, `known-replica`, `known-sentinel`, `current-epoch`를 덮어쓰면 토폴로지가 깨진다. 드리프트는 `CONFIG GET` 비교로 탐지한다.
3. 런타임에 바꿀 수 없는 설정은 replica부터 재시작하고, 마지막에 `SENTINEL FAILOVER`로 master를 넘긴 뒤 옛 master를 재시작한다.

### 6.2.14 → 7.2.5 업그레이드

사전 준비 (T-1일):

1. 스테이징에서 전체 절차와 롤백을 리허설하고 시간을 기록한다(V3, V4).
2. rollback shadow(6.2.14)를 만든다.
3. 앱 팀에 고지한다. 업그레이드 후 24시간 동안 7.x 전용 명령(Functions, `SINTERCARD`, `LMPOP` 등)을 쓰지 않는다. 역동기화가 6.2에 재현할 수 없기 때문이다.

업그레이드 (각 단계 쓰기 중단: replica 재시작 0초, failover 1회 약 10초):

1. zone-c replica를 7.2.5로 올린다 → `master_link_status:up`, 복제 offset 일치를 확인한다.
2. zone-b replica도 같은 방식으로 올린다. `min-replicas-to-write 1`이므로 replica 하나가 재시작 중이어도 쓰기는 유지된다.
3. `SENTINEL FAILOVER sess` → 7.2.5 replica 하나가 master가 된다.
4. RedisShake(sync 모드)를 새 master에 붙여 shadow로 전체 동기화를 하고 이후 증분 동기화를 시작한다. 이 도구는 RDB/명령 스트림을 명령으로 변환해 적재하므로 6.2 대상에 쓸 수 있다(V4에서 확인).
5. zone-a를 7.2.5로 올린다. 이제 zone-a는 replica다.
6. Sentinel 3대를 한 대씩 7.2.5로 재시작한다.
7. 24시간 동안 RedisShake 지연 경고는 5초 초과, 위험은 60초 초과로 감시한다. 이 창 안에서 failover가 일어나면 RedisShake를 새 master로 다시 붙이고, shadow를 비운 뒤 전체 동기화를 다시 한다.

### 롤백 (24시간 창 안, 목표 15분 이내, 데이터 손실 없음)

롤백 중에는 쓰기를 멈춘다. R4의 30초 제한은 업그레이드에만 적용된다. 예상 시간은 스테이징 실측(V4)으로 바꿔 넣는다.

| 단계 | 작업 | 예상 |
|---|---|---|
| 1 | 7.2 master에 `CLIENT PAUSE 900000 WRITE`. RedisShake 지연이 0이 되고 shadow `DBSIZE`가 master와 같아지면 RedisShake를 중지한다 | 1분 |
| 2 | Sentinel 3대에 `SENTINEL REMOVE sess`. 재구성 중 Sentinel 개입을 막는다 | 0.5분 |
| 3 | replica 2대를 중지하고 6.2.14 패키지를 설치한다. `/var/lib/redis/dump.rdb`(v11)는 별도 경로로 옮기고 `replicaof 10.20.2.21 6379`로 기동한다. 6.2→6.2 전체 동기화이며 2대를 병렬로 진행한다 | 4분 |
| 4 | 동기화가 끝난 replica 하나에 `REPLICAOF NO ONE`, 다른 하나는 그 노드를 따르도록 `REPLICAOF <new master>` | 0.5분 |
| 5 | 옛 7.2 master를 중지하고 6.2.14 설치, 데이터 파일을 옮긴 뒤 `replicaof <new master>`로 기동한다 | 3분 |
| 6 | Sentinel 3대를 6.2.14 + 부트스트랩 템플릿으로 다시 띄우고 `SENTINEL MONITOR sess <new master> 6379 2`와 auth 설정을 적용한다. Lettuce가 새 master로 재연결하고 쓰기가 재개된다 | 2분 |
| | 합계 | 약 11분 |

옛 7.2 master가 pause 상태로 남아 있다가 Sentinel 제거 후에도 일부 클라이언트 연결을 받는 일을 막아야 한다. 5단계 전까지 pause를 유지하고, 5단계에서 프로세스를 내린다.

## 운영 접근 (R5)

- sshd: `TrustedUserCAKeys /etc/ssh/user_ca.pub`, `AuthorizedPrincipalsFile /etc/ssh/principals/%u`, `AuthorizedKeysFile none`, `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no`.
- 사용자 인증서는 SSH CA가 `-V +8h`로만 발급한다. 호스트 방화벽과 보안 그룹 모두 22번은 10.20.0.10에서만 받는다.

## 주장 (개정)

- C01: zone 하나를 잃어도 Sentinel 2/3이 남고, 노드 간 26379가 열려 있어 ODOWN 합의와 leader 선출이 가능하다. 새 master는 replica 1대로 `min-replicas-to-write 1`을 만족하므로 쓰기가 재개된다. V1로 검증한다.
- C02: 백업 최악 RPO는 약 13분이다. 업로드 신선도 20분 알람이 있어야 30분이 보장된다.
- C03: 롤백은 shadow 기반 재적재로 데이터 손실 없이 예상 약 11분에 끝난다. V4 실측이 15분 미만이어야 성립한다.

## 승인 전 검증 항목

| ID | 시험 | 통과 기준 |
|---|---|---|
| V1 | 스테이징에서 zone별(master zone, replica zone) 네트워크 차단 및 VM 정지를 각 10회 | 쓰기 재개까지 최대 30초 미만(p100), 수동 조치 없음 |
| V2 | master zone 네트워크 분리(앱 일부는 같은 zone) | 옛 master가 10초 안에 쓰기를 거부함, 복귀 후 replica로 재편입됨 |
| V3 | 업그레이드 리허설(쓰기 부하 중) | 단계별 쓰기 중단 30초 미만 |
| V4 | 롤백 리허설(9GiB 실데이터 규모, 업그레이드 후 쓰기 부하 포함) | 15분 미만, 키 수와 샘플 값 해시 일치 |
| V5 | 앱 계정으로 CONFIG/FLUSHALL/KEYS/타 prefix 접근, 앱 계정으로 Sentinel FAILOVER 시도 | 모두 NOPERM |
| V6 | 백업 cron 중지 | 20분 안에 알람 |

## 미결 사항

- 모니터링 서브넷 대역 확정.
- RedisShake 버전 고정과 6.2 대상 호환성: V4에서 확인한다. 실패하면 대안은 요구사항 소유자와 R4 협의(예: 롤백 시 "재생성 가능 데이터"로 보고 손실 허용)뿐이다.
- 사용량이 10.5GiB를 넘기 전에 64GiB VM 증설 일정을 잡는다.
