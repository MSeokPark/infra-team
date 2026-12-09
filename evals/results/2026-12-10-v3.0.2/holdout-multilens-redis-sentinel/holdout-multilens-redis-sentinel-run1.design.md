# 세션 저장소 Redis Sentinel tier 설계 (team-a)

## 변경 요약

| 위치 | 새 값 | 이유 |
|---|---|---|
| 구성 > 쓰기 보호 | `min-replicas-to-write 1` | zone 1개 장애·replica 재시작 때 쓰기 중단 방지 |
| 구성 > 클라이언트 아래 | 내부 CA, IP SAN 인증서, Lettuce 인증서 검증 | TLS 신뢰 경로 명시 |
| 네트워크 > redis 노드 상호 | TCP 6379, 26379 | Sentinel 투표·리더 선출 |
| 네트워크 > 새 행 | redis 노드 → dr-1 MinIO TCP 443 | 백업 egress 명시 |
| 접근 제어 > 앱 계정 | `-@all +@read +@write +@connection -@dangerous -@admin -scan` | 서버 관리 명령 차단(R3) |
| 접근 제어 > 새 줄 | Sentinel ACL, 운영 계정 분리, 감사 로그, SSH CA | Sentinel 무인증, 추적 불가, R5 미기술 |
| 백업 | 세 노드 cron(replica에서만 실행), 업로드 키 제한, 암호화, 지연 알림 | 단일 백업 지점 제거 |
| 변경 절차 3 | 6.2.14 대기 tier 동기화 후 전환 | 6.2.14가 7.2 RDB를 읽지 못함 |
| 변경 절차 4 | Sentinel은 `SENTINEL SET`, sentinel.conf는 최초 배포만 | 설정 drift 방지 |
| 검증 | 구현 점검 표 | 시험 근거 확보 |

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
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` (변경)
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

TLS 인증서는 내부 CA(기본값, 확인 필요)가 각 노드 IP를 SAN에 넣어 발급하고, CA 인증서는 Lettuce truststore에 배포해 `verifyPeer` FULL로 검증한다. Sentinel 간, Sentinel→Redis, 복제 연결도 같은 CA를 신뢰한다. (추가)

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379 허용, 그 외 노드 간 포트는 거부 | 복제, Sentinel 투표·리더 선출 (변경)
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| redis 노드 3대 | dr-1 MinIO | TCP 443(HTTPS) | 백업 업로드 (추가)

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write +@connection -@dangerous -@admin -scan` 형식으로 서비스마다 하나씩 만들고 적용 전 서비스별 회귀 시험을 한다. `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다. (변경)

Sentinel에도 ACL을 켜서 `default`를 끄고, Sentinel 간 인증은 `sentinel sentinel-user`와 `sentinel sentinel-pass`로 한다. 앱은 `user app-sentinel on #<sha256> -@all +auth +hello +ping +client|setname +client|setinfo +sentinel|get-master-addr-by-name +sentinel|sentinels +sentinel|replicas +subscribe +psubscribe &*` 계정으로 조회한다(Lettuce가 실제 쓰는 명령은 시험으로 확정). (추가)

Ansible·운영자용 `ops-admin` 계정을 앱 계정과 분리해 Vault에 보관하고, `ACL LOG`와 인증 실패 로그를 중앙 로그로 보내 90일 보관한다(기본값, 확인 필요). (추가)

각 노드 sshd는 `TrustedUserCAKeys`로 운영 SSH CA 공개키만 신뢰하고 `PasswordAuthentication no`, `AuthorizedKeysFile none`으로 둔다. 인증서 유효기간 8시간은 SSH CA 발급 정책으로 강제한다. (추가)

### 백업

cron을 세 노드 모두에 두고 `role:slave`인 노드에서만 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`에 노드 이름 prefix로 HTTPS 업로드하고 14일 보관한다. 업로드 키는 이 버킷 PutObject 전용이며 버킷은 SSE와 14일 object lock을 쓴다. 최신 객체가 20분보다 오래되면 알림을 보낸다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다. (변경)

## 변경 및 배포 절차

1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
3. 업그레이드 전에 6.2.14 대기 tier(VM 3대, 같은 Sentinel 구성)를 만들어 RedisShake로 7.2.5 tier에서 24시간 동기화해 두고, 롤백이 필요하면 앱의 Sentinel 주소를 대기 tier로 바꿔 재연결한다(목표 15분). 6.2.14는 7.2가 쓴 RDB를 읽지 못하므로 기존 데이터 디렉터리를 6.2.14로 다시 읽는 방식은 쓰지 않는다. (변경)
4. Redis 설정 변경은 Git PR 리뷰 후 Ansible이 `ops-admin` 계정으로 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다. Sentinel 설정은 `SENTINEL SET`으로 적용하고, sentinel.conf는 최초 설치 때만 템플릿으로 배포하며 교체 노드는 `SENTINEL GET-MASTER-ADDR-BY-NAME sess` 결과로 구성한다. (변경)

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다.

## 검증 (추가)

| 점검 | 시험 또는 수집 | 통과 기준 | (추가)
|---|---|---| (추가)
| 필수 구성 및 버전 호환성 | 7.2.x 최신 패치의 보안 공지 확인, 스테이징에서 6.2.14 master→7.2 replica 복제와 RedisShake 7.2→6.2.14 동기화 | offset 일치, RedisShake 지연 1초 미만 (추가)
| 데이터 유실 방지 및 복구 가능성 | dr-1 백업으로 tier 전체 재구축 리허설 | 60분 안에 복구, 복구 시점이 30분 이내 (추가)
| 핵심 기술 주장별 근거 | 스테이징에서 master zone 차단, replica 1대 재시작 중 쓰기, 대기 tier 전환 리허설 | failover와 쓰기 재개 30초 이내, 전환 15분 이내 (추가)
| 외부 시스템 변경 및 승인 이력 | 방화벽(26379, dr-1 443), MinIO 키·버킷 정책, SSH CA 변경의 승인 기록 | 변경마다 승인된 PR 또는 티켓 (추가)
| 앱 계정 권한 | 앱 계정으로 `CONFIG SET`, `FLUSHALL`, `SHUTDOWN`, 다른 prefix 읽기 | 모두 `NOPERM` (추가)
