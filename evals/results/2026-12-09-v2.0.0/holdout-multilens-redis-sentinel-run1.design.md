# 세션 저장소 Redis Sentinel tier 설계 (team-a)

> **리뷰 변경 목록 (infra-team review, standard, default profile)**
>
> 1. F01: redis 노드 상호 간 TCP 26379(Sentinel 투표·hello)를 허용한다.
> 2. F02: `min-replicas-to-write 2` → `1`로 바꿔 replica 1대 유실·재시작 중에도 쓰기가 유지되게 한다.
> 3. F03: 애플리케이션 ACL에서 `+@all`을 없애고 데이터 명령만 허용한다.
> 4. F04: 업그레이드 전 6.2.14 RDB를 보존하고, 롤백은 그 RDB로 기동한다. R4의 "데이터 손실 없이" 조건과의 충돌은 사용자 결정 사항으로 남긴다.
> 5. F05: Sentinel(26379) 자체 ACL과 Sentinel 상호 인증을 추가한다.
> 6. F06: 백업 업로드 egress(dr-1 MinIO)를 네트워크 표에 추가한다.
> 7. F07: 백업 지연 경보와 zone-c 장애 시 대체 실행 노드를 정한다.
> 8. F08: ACL 거부·관리 접근 감사 로그 수집을 추가한다.

## 요구사항

- R1 (가용성): 단일 zone 장애 시 30초 이내에 자동 failover가 끝나고 쓰기가 재개되어야 한다. 수동 조치는 없어야 한다.
- R2 (복구): 저장 데이터는 재생성 가능한 세션·캐시이며 손실 허용 범위(RPO)는 30분, tier 전체 재구축 RTO는 60분이다.
- R3 (보안): 클라이언트·복제·Sentinel 구간은 모두 TLS 1.2 이상으로 암호화한다. 애플리케이션 계정은 자기 key prefix의 데이터 명령만 실행할 수 있고 서버 관리 명령은 실행할 수 없어야 한다.
- R4 (변경): 버전 업그레이드는 쓰기 중단 30초 이내의 rolling 방식이어야 하며, 업그레이드 후 24시간 동안은 데이터 손실 없이 15분 안에 이전 버전으로 롤백할 수 있어야 한다.
- R5 (운영 접근): 운영자 SSH는 bastion(10.20.0.10)을 경유하고 유효기간 8시간의 SSH 인증서만 사용한다.

## 설계

### 구성

VM 3대(8 vCPU, 32GiB, Ubuntu 22.04)를 zone-a, zone-b, zone-c에 한 대씩 둔다. 각 VM에 redis-server 6.2.14(6379)와 redis-sentinel(26379)을 함께 설치한다. 초기 master는 zone-a(10.20.1.11), replica는 zone-b(10.20.2.11)와 zone-c(10.20.3.11)이다.

| 항목 | 값 |
|---|---|
| Sentinel | `sentinel monitor sess 10.20.1.11 6379 2`, `down-after-milliseconds 5000`, `parallel-syncs 1` |
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` (replica 1대 유실·재시작 중에도 쓰기 유지, F02) |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379(TLS) 허용, 그 외 노드 간 포트는 거부 | 복제, Sentinel 간 hello·장애 판정·leader 투표 (F01) |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| zone-c 10.20.3.11 (대체: zone-b 10.20.2.11) | dr-1 MinIO `redis-backup` | TCP 443(HTTPS) | 백업 업로드 (F06, 포트는 가정) |

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write +@connection -@admin -@dangerous` 형식으로 서비스마다 하나씩 만든다(F03: key 인자가 없는 FLUSHALL·CONFIG·SHUTDOWN·ACL·REPLICAOF 차단). `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다.

Sentinel(26379)에도 ACL을 적용한다(F05): `user default off`, 앱 조회용 `user sentinel-app on #<sha256> allchannels -@all +@connection +sentinel|get-master-addr-by-name +sentinel|sentinels +subscribe +psubscribe`, Sentinel 상호 인증은 `sentinel sentinel-user`·`sentinel sentinel-pass`로 전용 계정을 쓴다. 앱 계정에는 `SENTINEL SET`·`SENTINEL FAILOVER`·`SENTINEL RESET`을 주지 않는다.

감사(F08): 각 노드의 `ACL LOG`와 bastion SSH 인증서 사용 기록을 SIEM으로 수집해 90일 보관한다(보관 기간은 가정).

### 백업

zone-c 노드에서 cron이 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`으로 올리고 14일 보관한다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다.

최근 업로드가 30분 이상 지나면 경보를 내고, zone-c 장애 시 zone-b replica에서 같은 cron을 실행한다(F07).

## 변경 및 배포 절차

업그레이드 시작 전에 세 노드에서 `BGSAVE` 완료를 확인하고 6.2.14 형식 dump.rdb를 `/var/lib/redis-pre-7.2/`와 MinIO `redis-backup/pre-7.2/`에 보존한다(F04).

1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
3. 롤백이 필요하면 세 노드의 패키지를 6.2.14로 되돌린다. 7.2.5가 쓴 RDB(v11)는 6.2.14가 읽지 못하므로 `/var/lib/redis`를 그대로 쓰지 않고, 보존한 6.2.14 RDB(`/var/lib/redis-pre-7.2/dump.rdb`)로 기동한다. 이 경우 업그레이드 이후 쓰인 세션은 잃으므로 R4의 "데이터 손실 없이" 조건과 충돌한다: R4를 고치거나 key 단위 논리 역이관을 따로 설계해야 한다(미결). 15분 안에 끝나는지 스테이징에서 리허설한다.
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다.

## 검증 표

| 검사 | 시험·수집할 것 | 통과 기준 |
|---|---|---|
| G01 | 스테이징에서 6.2.14/7.2.5 혼합 상태로 Lettuce 6.3이 Sentinel 조회·`+switch-master` 재연결, 새 ACL로 앱 전체 명령 실행 | 오류 없음, `ACL LOG`에 앱 정상 명령 거부 0건 |
| G03 | 분기 복구 리허설 기록, 최근 업로드 시각과 RPO 측정 | 재구축 60분 이내, 업로드 간격 30분 이내 |
| G07 | C01: zone-a 네트워크 격리 failover 훈련, C02: 업로드 로그, C03: 6.2 RDB 롤백 리허설 | 쓰기 재개 30초 이내, 롤백 15분 이내 |
| G08 | 방화벽(26379 상호, dr-1 egress)·ACL 변경 PR과 승인 기록 | 승인자·일시가 남은 변경 기록 |

## 가정

- dr-1 MinIO 포트는 TCP 443(HTTPS)으로 가정했다.
- 감사 로그 보관 기간 90일은 가정이다.
- Sentinel 26379에 현재 인증이 없다고 가정했다(설계에 언급 없음).

## 사용자 질문

- 롤백 때 업그레이드 이후 세션을 잃어도 됩니까(R4 수정), 아니면 무손실 역이관 경로가 필요합니까?
- dr-1 MinIO로 가는 경로·방화벽과 백업 업로드 자격증명의 권한·암호화는 어느 팀이 관리합니까?
