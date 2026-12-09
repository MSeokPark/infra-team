# 세션 저장소 Redis Sentinel tier 설계 — 수정본 (team-a)

> 원본: `redis-sentinel-session-tier.md`. 이 문서는 검토 결과를 반영한 수정본이다.
> 변경 지점은 각 절의 **[변경]** 표시와 맨 끝의 "원본 대비 변경 요약"에 정리했다.

## 요구사항 (원본과 동일)

- R1 (가용성): 단일 zone 장애 시 30초 이내에 자동 failover가 끝나고 쓰기가 재개되어야 한다. 수동 조치는 없어야 한다.
- R2 (복구): 저장 데이터는 재생성 가능한 세션·캐시이며 RPO 30분, tier 전체 재구축 RTO 60분이다.
- R3 (보안): 클라이언트·복제·Sentinel 구간은 모두 TLS 1.2 이상으로 암호화한다. 애플리케이션 계정은 자기 key prefix의 데이터 명령만 실행할 수 있고 서버 관리 명령은 실행할 수 없어야 한다.
- R4 (변경): 버전 업그레이드는 쓰기 중단 30초 이내의 rolling 방식이어야 하며, 업그레이드 후 24시간 동안 데이터 손실 없이 15분 안에 이전 버전으로 롤백할 수 있어야 한다.
- R5 (운영 접근): 운영자 SSH는 bastion(10.20.0.10)을 경유하고 유효기간 8시간의 SSH 인증서만 사용한다.

## 설계

### 구성

VM 3대(8 vCPU, 32GiB, Ubuntu 22.04)를 zone-a, zone-b, zone-c에 한 대씩 둔다. 각 VM에 redis-server(6379, TLS 전용)와 redis-sentinel(26379, TLS 전용)을 함께 설치한다. 초기 master는 zone-a(10.20.1.11), replica는 zone-b(10.20.2.11), zone-c(10.20.3.11)이다.

| 항목 | 값 |
|---|---|
| Sentinel | `sentinel monitor sess 10.20.1.11 6379 2`, `down-after-milliseconds 5000`, `parallel-syncs 1`, **[변경]** `failover-timeout 15000` |
| 쓰기 보호 **[변경]** | `min-replicas-to-write 1`, `min-replicas-max-lag 10` |
| 복제 버퍼 **[변경]** | `repl-backlog-size 512mb`(실측 쓰기량 × 5분 이상으로 재산정), `client-output-buffer-limit replica 2gb 1gb 120` |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 9GiB). **[변경]** 모든 key에 TTL 필수(아래 운영 규칙), `vm.overcommit_memory=1`, THP 비활성화 |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB). master에서도 `save`를 끄지 않는다(영속성 없는 master가 재시작 후 빈 데이터를 replica에 전파하는 사고 방지) |
| TLS (redis) | `port 0`, `tls-port 6379`, `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL) |
| TLS (sentinel) **[변경]** | sentinel.conf에 별도 명시: `port 0`, `tls-port 26379`, `tls-replication yes`(Sentinel→Redis, Sentinel→Sentinel 발신 연결 TLS), `tls-protocols "TLSv1.2 TLSv1.3"`, cert/key/CA 파일 |
| 인증서 **[변경]** | Sentinel이 클라이언트에 IP를 돌려주므로 서버 인증서 SAN에 노드 IP 3개를 포함한다. 만료 30일 전 알림, 교체는 노드별 rolling |

**[변경] 쓰기 보호 근거.** replica가 2대뿐인 구성에서 `min-replicas-to-write 2`는 replica 1대만 빠져도 master가 `NOREPLICAS`로 모든 쓰기를 거부한다. `1`이면 zone 하나를 잃어도 쓰기가 계속되고, 네트워크에서 고립된 옛 master는 최대 10초 뒤 쓰기를 멈추므로 split-brain 손실은 약 10초 분량으로 제한된다(RPO 30분 대비 허용).

**failover 시간 예산 (R1).** down-after 5s + ODOWN 합의·leader 선출 1~3s + 승격·재구성 1~2s + Lettuce 재연결 1~3s ≈ 8~13s. 첫 선출이 실패하면 재시도는 `2 × failover-timeout` = 30s 뒤에 일어나므로 이 경우에는 30초 목표를 넘을 수 있다. 분기 1회 zone 차단 game day로 실측해 기록한다.

클라이언트(Lettuce 6.3)는 TLS로 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다. **[변경]** Sentinel URI도 TLS(`rediss`) + Sentinel 전용 ACL 계정으로 접속하고, 인증서 검증은 `verifyPeer(FULL)`로 한다.

### 네트워크 **[변경]**

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | **TCP 6379, 26379** | 복제, Sentinel 간 투표(`is-master-down-by-addr`)·leader 선출 |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| 롤백 tier 노드 3대(업그레이드 기간에만) | redis 노드 3대 | TCP 6379, 26379 | RedisShake 동기화 (아래 업그레이드 절차) |
| redis 노드 3대 | dr-1 MinIO | TCP 443 | 백업 업로드 |
| 모니터링 서브넷(TBD) | redis 노드 3대 | exporter 포트(TBD) | 지표 수집 |

원본은 노드 간에 6379만 열어 Sentinel끼리 26379로 통신할 수 없었다. hello 메시지는 master의 pub/sub(6379)로 오가므로 Sentinel끼리 서로를 "발견"은 하지만, ODOWN 합의와 leader 투표는 상대 Sentinel의 26379로 직접 요청한다. 그래서 failover가 일어나지 않는다.

### 접근 제어 **[변경]**

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다(비밀번호는 32바이트 이상 무작위 값). `default` 계정은 `off`.

**애플리케이션 계정 (서비스마다 하나):**

```
user app-orders on #<sha256> resetkeys ~orders:* resetchannels \
  -@all +@read +@write +@keyspace +@transaction +@connection \
  -@admin -@dangerous -scan -randomkey
```

- `+@all`은 CONFIG, FLUSHALL, SHUTDOWN, DEBUG, ACL, MONITOR 같은 관리 명령과 key 패턴을 따지지 않는 명령을 모두 허용하므로 R3를 위반한다.
- `-@dangerous`로 KEYS, FLUSHDB/FLUSHALL, SORT, MIGRATE, CLIENT KILL 등을 제외한다. SCAN과 RANDOMKEY는 key 인자가 없어 ACL key 패턴으로 걸러지지 않고 다른 서비스의 key 이름을 노출하므로 별도로 막는다.
- 스테이징에서 각 서비스를 돌린 뒤 `ACL LOG`로 거부된 명령을 확인하고, 필요한 명령만 개별로 추가한다.

**Redis 내부 계정:** 복제용(`masteruser`/`masterauth`, `+psync +replconf +ping`)과 Sentinel용(Redis 문서의 Sentinel 최소 명령 집합)을 분리한다.

**Sentinel 자체 ACL (원본에 없음):** Sentinel 포트를 앱 서브넷에 열어 두면서 인증이 없으면 앱 쪽에서 `SENTINEL FAILOVER`, `SENTINEL SET`, `SENTINEL REMOVE`를 실행할 수 있다.
- Sentinel `default` 계정 off.
- `sentinel sentinel-user` / `sentinel sentinel-pass`로 Sentinel 간 인증.
- `sentinel auth-user sess` / `sentinel auth-pass sess`로 Sentinel→Redis 인증.
- 앱용 Sentinel 계정은 조회 명령만 허용한다: `-@all +sentinel|get-master-addr-by-name +sentinel|master +sentinel|replicas +sentinel|slaves +sentinel|sentinels +subscribe +ping +hello +client|setname`. 실제 Lettuce가 쓰는 명령은 스테이징 `ACL LOG`로 확정한다.

### 운영 접근 (R5) **[변경: 구현 명시]**

- sshd: `TrustedUserCAKeys /etc/ssh/user_ca.pub`, `AuthorizedKeysFile none`, `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no`.
- SSH CA가 발급하는 사용자 인증서의 유효기간은 최대 8시간(`ssh-keygen -V +8h`)이고 principal로 접근 범위를 제한한다.
- 보안그룹과 호스트 방화벽 모두에서 22번 포트는 10.20.0.10에서만 받는다.

### 백업 **[변경]**

- cron(10분 주기)을 **3대 모두에** 배치한다. 스크립트는 `role:slave`가 아니면 바로 종료하므로 그 시점의 replica 2대가 각각 업로드한다. 원본처럼 zone-c에 고정하면 zone-c 장애나 zone-c 승격 때 백업이 끊긴다.
- 업로드 조건: `rdb_last_bgsave_status:ok`이고 `rdb_last_save_time`이 10분 이내일 것. Redis가 임시 파일을 rename으로 교체하므로 dump.rdb를 로컬에 복사한 뒤 복사본을 올린다.
- 경로는 `redis-backup/<redis_version>/<node>/<timestamp>.rdb`이고 14일 보관한다. MinIO에는 TLS로 전송하고, 버킷은 SSE 암호화와 versioning을 켜고 업로드 계정은 write-only로 둔다. 세션 토큰이 담긴 데이터이기 때문이다.
- **경보:** 가장 최근 백업 객체의 나이가 20분을 넘으면 페이지한다.
- RPO 계산: 스냅샷 나이 최대 5분 + 업로드 주기 최대 10분 + 업로드 소요 수 분 ≈ 최대 17분 < 30분. 단, 위 경보가 동작한다는 전제다.
- 복구 런북에는 RDB 포맷 버전이 맞아야 한다는 점을 명시한다(7.2의 RDB v11은 6.2에서 로드되지 않는다). 그래서 경로에 버전을 넣는다.
- 복구 리허설은 분기 1회 수행한다(최근 25분). VM 프로비저닝부터 포함한 전체 재구축 시간을 측정해 RTO 60분과 비교한다.

### 운영 규칙

- 모든 key에 TTL 필수. TTL이 없는 key는 `volatile-lru`에서 제거 대상이 아니어서, 쌓이면 메모리가 차고 쓰기가 OOM 오류로 거부된다. TTL 없는 key 개수(`INFO keyspace`의 keys − expires)를 경보로 감시한다.
- 지표: `connected_slaves`, `master_link_status`, 복제 lag, `used_memory`, `rdb_last_bgsave_status`, Sentinel `+sdown/+odown/+switch-master` 이벤트.

## 변경 및 배포 절차 **[변경]**

### 설정 변경

1. Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.
2. redis.conf 템플릿은 **최초 프로비저닝에만** 쓴다. 이후 템플릿으로 덮어쓰면 Sentinel이 바꾼 `replicaof`가 원래대로 돌아가 토폴로지가 깨진다. `replicaof`는 템플릿 관리 대상에서 뺀다.
3. sentinel.conf는 Sentinel이 직접 다시 쓰는 파일이다. 배포 후에는 덮어쓰지 않고 `SENTINEL SET`으로만 바꾼다.
4. 일 1회 `CONFIG GET` 결과를 Git의 기대값과 비교해 drift를 경보한다.

### 6.2.14 → 7.2.5 업그레이드

원본 롤백 절차(패키지를 되돌리고 같은 데이터 디렉터리로 재시작)는 쓸 수 없다. 7.2가 저장한 RDB(v11)를 6.2(v9까지 지원)가 로드하지 못하고, 6.2 replica는 7.2 master에서 전체 동기화도 받지 못한다. 그래서 24시간 롤백 창 동안 **6.2 롤백 tier를 병행 운영**한다.

**사전 준비 (D-1)**

1. 롤백 tier: 6.2.14 VM 3대(zone당 1대, 같은 사양)에 Sentinel 그룹 `sess-rb`를 구성한다. 이 tier도 TLS, ACL, 백업 설정을 프로덕션과 동일하게 둔다.
2. 앱의 Sentinel 접속 대상(Sentinel 주소, master 이름)을 재배포 없이 전환할 수 있는 설정 스위치를 준비하고, 스테이징에서 전환 시간을 측정한다(목표 5분 이내).
3. RedisShake(sync 모드)를 스테이징에서 검증한다. 원천은 7.2 Sentinel 그룹, 대상은 6.2 `sess-rb`이고 TLS와 ACL을 적용한다.
4. 롤백 창 동안 7.x 전용 기능(FUNCTION, ACL selector, 7.x 신규 명령 등)을 쓰지 않는다는 변경 동결을 공지한다. 이런 명령은 6.2로 재생할 수 없다.

**업그레이드 (D-day)**

1. zone-c replica, zone-b replica 순으로 업그레이드한다. 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다. `min-replicas-to-write 1`과 `repl-backlog-size` 덕분에 replica 재시작 중에도 쓰기는 계속되고, 재시작 뒤에는 partial resync가 된다(`sync_partial_ok` 증가로 확인).
2. 각 노드의 Sentinel도 같은 순서로 7.2.5로 올린다.
3. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴다. 쓰기 중단은 수 초 수준이며 실측해 기록한다.
4. 기존 master(zone-a)를 **바로** 업그레이드한다. 6.2 replica는 7.2 master에서 partial resync만 가능하고 full sync는 실패하므로 이 상태를 길게 두지 않는다.
5. RedisShake로 7.2 `sess` → 6.2 `sess-rb` 동기화를 시작하고, 초기 동기화 완료와 lag 1초 미만을 확인한다. 이 시점부터 24시간 롤백 창이 시작된다.
6. RedisShake lag(30초 초과)와 프로세스 중단을 경보한다. 7.2 쪽에서 failover가 나면 Shake가 다시 연결하고 전체 재동기화되는지 확인한다.

**롤백 (24시간 이내, 목표 15분)**

1. RedisShake lag이 1초 미만인지 확인한다(약 1분).
2. 앱 설정 스위치로 Sentinel 대상을 `sess-rb`로 전환한다(5분 이내). 전환 중 7.2에 들어온 쓰기도 Shake가 계속 6.2로 전달한다.
3. 7.2 쪽 쓰기 연결이 0이 되면 lag 0을 확인하고 Shake를 중지한다(약 2분).
4. 같은 key를 짧은 간격으로 양쪽에 쓴 경우 마지막 쓰기 순서가 어긋날 수 있다. 세션 데이터에서는 허용하는 위험으로 문서화한다.

**정리 (D+1)**

롤백이 없으면 Shake를 중지하고 롤백 tier VM 3대를 반납한다. 백업 경로가 7.2.5로 바뀌었는지도 확인한다.

## 주장 (수정)

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되고, 노드 간 26379가 열려 있으므로 투표와 leader 선출이 가능하다. `min-replicas-to-write 1`이므로 failover 후 replica 1대만 남아도 쓰기가 재개된다. 예상 8~13초이며 game day 실측으로 확정한다.
- C02: 백업을 replica 전체에서 10분 주기로 업로드하고 나이 20분 경보를 두므로 최악 RPO는 약 17분이다. R2의 30분을 만족하며, 단일 zone 장애에도 백업이 끊기지 않는다.
- C03: 롤백은 패키지 다운그레이드가 아니라 RedisShake로 동기화된 6.2 롤백 tier로 클라이언트를 전환하는 방식이다. 예상 약 8분이고 리허설로 확정한다. 데이터 손실은 Shake lag(경보 30초) 범위로 제한된다.

## 원본 대비 변경 요약

| # | 심각도 | 원본 | 수정 |
|---|---|---|---|
| 1 | Critical | 노드 간 26379 차단 → Sentinel 투표 불가, failover 안 됨 | 노드 간 26379 허용 |
| 2 | Critical | `min-replicas-to-write 2` → zone 1개 장애나 replica 재시작만으로 쓰기 전면 중단 | `1`로 변경 |
| 3 | Critical | 다운그레이드 롤백 불가(RDB v11 → 6.2 로드 불가) | RedisShake로 동기화되는 6.2 롤백 tier 병행 운영 |
| 4 | High | 앱 계정 `+@all` → 관리 명령 허용 | 데이터 명령만 허용, `-@admin -@dangerous -scan -randomkey` |
| 5 | High | Sentinel 무인증 → 앱 서브넷에서 FAILOVER/SET 가능 | Sentinel ACL, 앱은 조회 명령만 |
| 6 | Medium | 백업이 zone-c 고정, 실패 감지 없음 | 모든 replica에서 업로드, 나이 경보, 암호화, 버전별 경로 |
| 7 | Medium | 기본 backlog/출력 버퍼 → 9GiB full resync 반복 위험 | backlog 512mb, replica 출력 버퍼 상향 |
| 8 | Medium | 템플릿·CONFIG REWRITE·Sentinel 자체 rewrite 충돌 가능 | 템플릿은 최초 1회만, `replicaof`/sentinel.conf는 관리 대상 제외, drift 감시 |
| 9 | Medium | Sentinel TLS 설정 불명확, 인증서 SAN 미정 | sentinel.conf TLS 명시, IP SAN |
| 10 | Low | TTL 없는 key는 제거되지 않음, fork 메모리 | TTL 필수와 감시, overcommit/THP 설정 |
| 11 | Low | R5 구현 미기재 | sshd CA 설정 명시 |
