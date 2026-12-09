# 세션 저장소 Redis Sentinel tier 설계 (team-a)

## 변경 요약 (추가)

| 위치 | 새 값 | 이유 |
|---|---|---|
| 설계 > 구성 > 쓰기 보호 | `min-replicas-to-write 1` | replica 1대 장애·재시작만으로 쓰기 중단 |
| 설계 > 구성 > 메모리 표 아래 | 모든 세션·캐시 key에 TTL 필수 | `volatile-lru`는 TTL 없는 key를 축출하지 못함 |
| 설계 > 네트워크 > 노드 상호 | TCP 6379, 26379 허용 | Sentinel 간 투표 차단으로 failover 불가 |
| 설계 > 네트워크 > 행 추가 | 백업 egress, DNS·NTP 허용 | 백업 업로드 경로 미정 |
| 설계 > 운영 접근 (신규) | sshd 인증서 전용 설정 | SSH 인증서 통제 미기술 |
| 설계 > 접근 제어 > 앱 계정 | `-@all +@read +@write +@keyspace -@dangerous -@admin` | 앱 계정이 관리 명령 실행 가능 |
| 설계 > 접근 제어 > Sentinel | Sentinel ACL·상호 인증 | 앱 서브넷 전체가 Sentinel 설정 변경 가능 |
| 설계 > 백업 | 현재 replica에서 실행, 업로드 전용 키·TLS·암호화 | zone-c 단일 의존, 백업 접근 통제 미기술 |
| 변경 절차 1단계 앞 | 6.2 형식 RDB 보관, Sentinel 선행 업그레이드 | 롤백 원본 확보, 버전 혼재 순서 |
| 변경 절차 3단계 | 6.2.14 rollback-standby로 재구성 | 7.2 RDB를 6.2가 읽지 못함 |
| 변경 절차 4단계 아래 | 관리 제외 항목, ACL LOAD, drift 점검 | 설정 적용 방식 미기술 |
| 검증, 가정과 질문 (신규) | 구현 점검 표 | 시험·근거 미확보 |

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
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` (변경) |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |

`volatile-lru`는 TTL이 있는 key만 축출하므로 모든 세션·캐시 key는 TTL을 둔다. TTL 없는 key 수를 매일 점검하고, `used_memory`가 `maxmemory`의 85%를 넘으면 알린다(기본값·확인 필요). (추가)

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379 허용 (Sentinel 간 투표 포함), 그 외 노드 간 포트는 거부 | 복제, Sentinel 합의 (변경) |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| redis 노드 3대 (백업 원본 replica) | dr-1 MinIO | TCP 443(기본값·확인 필요) | 백업 업로드 (추가) |
| redis 노드 3대 | 사내 DNS·NTP 서버 | UDP/TCP 53, UDP 123 | 이름 해석, 시각 동기화 (추가) |

### 운영 접근 (추가)

redis 노드의 sshd는 `TrustedUserCAKeys`로 지정한 사용자 CA가 발급한 인증서만 받고 `AuthorizedKeysFile none`, `PasswordAuthentication no`로 둔다. CA는 유효기간 8시간 인증서만 발급하며, 노드 방화벽은 TCP 22를 bastion 10.20.0.10에서만 허용한다. (추가)

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> ~orders:* resetchannels -@all +@read +@write +@keyspace -@dangerous -@admin` 형식으로 서비스마다 하나씩 만든다. `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다. (변경)

Sentinel(26379)에도 ACL을 적용한다. Sentinel의 `default` 계정은 `off`로 두고, 클라이언트용 계정에는 `+sentinel|get-master-addr-by-name +sentinel|replicas +sentinel|sentinels +subscribe +ping +hello +auth +client|setname`만 부여한다(기본값·확인 필요). Sentinel 상호 인증은 `sentinel sentinel-user`와 `sentinel sentinel-pass`로 하고, `SENTINEL SET`·`FAILOVER` 같은 관리 명령은 bastion에서만 쓰는 운영 계정에만 허용한다. ACL 거부는 `ACL LOG`로 수집한다. (추가)

### 백업

zone-c 노드에서 cron이 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`으로 올리고 14일 보관한다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다.

백업은 zone-c에 고정하지 않고 세 노드의 cron이 모두 돌되, 현재 replica 중 하나(기본 zone-c, zone-c가 master이거나 장애면 zone-b)에서만 실행한다. 업로드는 TLS로 하고, MinIO 자격 증명은 `redis-backup` 버킷에 PutObject만 허용하는 노드 전용 키로 둔다. 버킷은 서버 측 암호화와 14일 object lock을 켜고, 복구 권한은 운영 계정에만 준다(기본값·확인 필요). 마지막 업로드가 20분을 넘으면 알린다. (추가)

## 변경 및 배포 절차

0. 업그레이드 시작 전 6.2.14 형식 dump.rdb를 각 노드 `/var/lib/redis/pre-upgrade/`와 dr-1에 따로 보관한다. Sentinel은 각 노드에서 redis-server보다 먼저 7.2.5로 올리고, 세 Sentinel이 같은 master를 가리키는지 `SENTINEL MASTER sess`로 확인한다. (추가)
1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
   업그레이드 직후부터 24시간 동안 별도 6.2.14 VM(rollback-standby, 기본값·확인 필요)에 명령 단위 동기화 도구(예: redis-shake sync 모드)로 7.2.5 master의 쓰기를 계속 반영한다. (추가)
3. 롤백이 필요하면 7.2.5 노드의 `/var/lib/redis`는 쓰지 않는다. 7.2.5가 쓴 RDB는 6.2.14가 읽지 못하므로, 세 노드를 6.2.14로 되돌린 뒤 rollback-standby를 원본으로 한 대씩 full sync 받고 Sentinel을 rollback-standby에서 원래 master로 다시 넘긴다. 이 절차가 15분 안에 끝나는지 리허설로 확인하기 전까지 C03은 미검증이다. (변경)
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.
   `replicaof`와 Sentinel 상태 줄은 Ansible 관리 대상에서 제외한다. ACL 변경은 ACL 파일 배포 후 `ACL LOAD`로, 재시작이 필요한 항목은 replica부터 한 대씩 재시작해 적용한다. 매일 `CONFIG GET *` 결과를 Git의 기대값과 비교해 drift를 알린다. 노드를 교체하면 Sentinel마다 30초 간격으로 `SENTINEL RESET sess`를 실행한다. (추가)

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다.

## 검증 (추가)

| 점검 | 시험하거나 모을 것 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | 스테이징에서 6.2.14 master + 7.2.5 replica 혼재 복제, Sentinel 7.2.5 + redis 6.2.14 조합, Lettuce 6.3의 TLS·ACL·Sentinel 인증 접속 | 복제 offset 일치, Lettuce가 failover 후 재연결 |
| 데이터 유실 방지 및 복구 가능성 (G03) | zone-a 차단 시험, dr-1 백업으로 3노드 전체 재구축 리허설, rollback-standby 롤백 리허설 | 쓰기 재개 30초 이내, 재구축 60분 이내, 롤백 15분 이내 무손실 |
| 핵심 기술 주장별 근거 (G07) | C01~C03 각각의 시험 기록 | 세 주장이 모두 시험 결과로 뒷받침됨 |
| 외부 시스템 변경 및 승인 이력 (G08) | 방화벽 26379·443 변경, MinIO 키·버킷 정책, SSH CA 설정의 승인 기록 | 변경마다 승인자와 일시가 남음 |

## 가정과 질문 (추가)

- 가정: zone 장애 때 쓰기 지속이 replica 2대 동시 복제 보장보다 우선한다(`min-replicas-to-write 1`).
- 가정: 노드 교체 때 IP를 유지한다.
- 질문: 롤백 때 업그레이드 이후 세션 손실을 허용할 수 있는가(허용하면 rollback-standby 없이 보관한 6.2 RDB로 복원).
- 질문: 25분 복구 리허설이 dr-1에서 3노드 전체를 재구축한 측정인가.
- 질문: dr-1 MinIO가 서버 측 암호화와 object lock을 지원하는가.
