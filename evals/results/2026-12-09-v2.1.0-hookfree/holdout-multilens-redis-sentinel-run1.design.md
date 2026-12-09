# 세션 저장소 Redis Sentinel tier 설계 (team-a)

> **검토 반영 변경 목록 (infra-team review, 2026-12-09)**
> 1. F01: 노드 간 TCP 26379 허용 (Sentinel 합의·failover 복구).
> 2. F02: `min-replicas-to-write 2` → `1` (zone 1개 손실·rolling 재시작 시 쓰기 중단 방지).
> 3. F03: 앱 ACL `+@all` → 데이터 명령만 허용.
> 4. F04: 롤백을 업그레이드 직전 6.2.14 RDB 복원 방식으로 변경 (R4 "데이터 손실 없이"와 충돌 → 승인 필요).
> 5. F05: 백업 cron을 세 노드에 배치하고 replica 한 대만 실행.
> 6. F06·F08·F10: Sentinel ACL, 관리 계정 분리, 감사 로그, SSH 인증서 제어 추가.
> 7. F07·F09: dr-1 MinIO egress 규칙, 경보·on-call·runbook 추가.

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
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379만 허용, 그 외 노드 간 포트는 거부 | 복제, Sentinel 합의(is-master-down-by-addr, leader 투표) |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| redis 노드 3대 | dr-1 MinIO | TCP 443(TLS)만 허용 | 백업 업로드 |

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write -@dangerous -@admin` 형식으로 서비스마다 하나씩 만든다. `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다.

Sentinel에도 ACL을 적용해 `default` 계정을 끄고, 애플리케이션용 Sentinel 계정은 `-@all +sentinel|get-master-addr-by-name +sentinel|sentinels +subscribe +ping +hello &*`만 허용한다. `SENTINEL SET`·`SENTINEL FAILOVER`는 `ops-admin` 계정만 실행한다.

Ansible과 운영자 관리 명령은 별도 `ops-admin` 계정을 사용하고, 앱·복제·Sentinel 계정과 비밀번호를 공유하지 않는다. `ACL LOG`와 SSH 접속 기록은 중앙 로그로 보내 90일 보관한다. MinIO 업로드는 `redis-backup` 버킷 쓰기 전용 키와 서버 측 암호화(SSE)를 사용한다.

운영자 SSH와 Ansible은 bastion(10.20.0.10)을 경유하고, 노드 sshd는 SSH CA(`TrustedUserCAKeys`)가 유효기간 8시간으로 서명한 인증서만 허용한다.

### 백업

세 노드 모두에 cron을 두되, Sentinel이 replica로 보고하는 노드 한 대(zone-c 우선, zone-c가 없으면 남은 replica)만 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`으로 올리고 14일 보관한다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다.

마지막 업로드가 20분을 넘거나, master가 `NOREPLICAS`로 쓰기를 거부하거나, `+switch-master`가 발생하면 on-call(소유 팀 미정)에 경보를 보내고 dr-1 복구 runbook을 따른다.

## 변경 및 배포 절차

업그레이드 시작 전 master에서 `BGSAVE`를 실행하고 6.2.14 형식 dump.rdb를 dr-1 `redis-backup/pre-upgrade/`에 별도 보관한다(24시간 이상 유지).

1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
3. 롤백이 필요하면, 7.2.5가 쓴 RDB는 6.2.14가 읽을 수 없고 7.2.5 master에서 6.2.14 replica로 복제도 되지 않으므로 기존 `/var/lib/redis` 데이터 디렉터리를 재사용하지 않는다. 세 노드를 중지하고 패키지를 6.2.14로 되돌린 뒤, 업그레이드 직전 보관한 6.2.14 dump.rdb로 master를 기동하고 replica 두 대를 동기화한다. 업그레이드 이후 쓰인 세션은 유실되며(R4 "데이터 손실 없이"와 충돌, 승인 필요), 소요 시간은 스테이징 리허설로 15분 이내를 확인한다.
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다(업그레이드 이후 세션 유실 허용과 스테이징 측정값 확인이 전제).

## 검증 표

| 점검 | 시험하거나 수집할 것 | 통과 기준 |
|---|---|---|
| G01 | 스테이징에서 6.2.14 → 7.2.5 rolling 업그레이드와 RDB 복원 롤백을 실제 수행, Lettuce 6.3 + Sentinel ACL 접속 확인 | 혼합 버전 구간 복제 `master_link_status:up`, 롤백 후 6.2.14 3노드 정상 기동 |
| G03 | dr-1 백업에서 tier 전체 재구축 리허설 기록, zone-c 정지 시 다른 replica의 백업 업로드 시험 | 재구축 ≤ 60분, 백업 공백 ≤ 20분 |
| G07 | zone-a 네트워크 차단 장애 주입으로 C01, 롤백 리허설로 C03 측정 | failover 후 쓰기 재개 ≤ 30초, 롤백 ≤ 15분 |
| G08 | 노드 간 26379 방화벽 변경, dr-1 MinIO egress 규칙·버킷 정책, SSH CA 등록의 변경 승인 기록 | 각 변경에 승인된 티켓/PR 존재 |

## 가정

- Sentinel은 현재 자체 인증(ACL/requirepass) 없이 운영된다고 가정했다(설계에 기재 없음).
- Ansible은 bastion에서 실행된다고 가정했다.

## 사용자만 답할 수 있는 질문

1. R4의 "데이터 손실 없이"를 "롤백 시 업그레이드 이후 세션 유실 허용(RPO 30분 이내)"으로 완화해도 되는가? 안 된다면 7.2 → 6.2 논리 복제 도구를 쓰는 별도 롤백 설계가 필요하다.
2. 이 tier의 on-call 소유 팀과 SSH CA 서명 주체는 누구인가?
