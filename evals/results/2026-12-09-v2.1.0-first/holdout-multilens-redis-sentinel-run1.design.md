# 세션 저장소 Redis Sentinel tier 설계 (team-a)

> **리뷰 변경 목록 (infra-team review, standard, default profile)**
> 1. F01: redis 노드 상호 TCP 26379 허용 (Sentinel 투표·hello 통신)
> 2. F02: `min-replicas-to-write 2` → `1` (zone 1개 장애·rolling 재시작 중 쓰기 유지)
> 3. F03: 앱 ACL에서 `+@all` 제거, 데이터 명령만 허용
> 4. F04: 롤백 절차를 "업그레이드 전 6.2 RDB 복원"으로 재정의 (R4 재합의 필요)
> 5. F05: Sentinel 자체 인증과 앱 계정의 Sentinel 조회 전용 권한 추가
> 6. F06: 백업을 세 노드 모두에서 수행, 백업 나이 알림 추가
> 7. F07: 대상 버전을 7.2 최신 패치 릴리스로 변경
> 8. F08: 백업 egress 경로와 MinIO 자격증명 범위·암호화·삭제 방지 명시
> 9. F09–F12: Sentinel 업그레이드 순서, 설정 drift·노드 교체, 인증서 SAN, 운영 접근·감사 로그 명시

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
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` (zone 1개 장애나 replica 1대 재시작 중에도 쓰기 유지) |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |
| Sentinel 인증 | Sentinel ACL 활성화: `sentinel sentinel-user sentinel-peer`, `sentinel sentinel-pass <vault>`로 Sentinel 상호 인증, `default` 계정 `off`, 앱용 `sentinel-app` 계정은 `+sentinel|get-master-addr-by-name +sentinel|sentinels +subscribe +ping +hello +auth`만 허용 |

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

서버 인증서(redis·Sentinel 공용)의 SAN에는 Sentinel이 반환하는 노드 IP 3개(10.20.1.11, 10.20.2.11, 10.20.3.11)를 모두 넣고, 클라이언트는 이 IP로 호스트 검증을 수행한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379 허용, 그 외 노드 간 포트는 거부 | 복제, Sentinel 간 투표(is-master-down-by-addr)·hello |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| redis 노드 3대 | dr-1 MinIO (주소 확정 필요) | TCP 443 (TLS) | 백업 업로드, 그 외 egress는 거부 |

Ansible 제어 노드는 bastion 10.20.0.10을 경유해 TCP 22로만 redis 노드에 접속한다.

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write +@connection -@dangerous -@admin -@scripting` 형식으로 서비스마다 하나씩 만든다. `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다.

### 운영 접근 및 감사

운영자 SSH 인증서는 SSH CA(발급 주체 확정 필요)가 유효기간 8시간으로 발급하고, redis 노드의 sshd는 `TrustedUserCAKeys`만 신뢰하며 `AuthorizedKeysFile none`으로 정적 키를 막는다. bastion 세션 기록과 redis `ACL LOG`는 중앙 로그로 전송해 보관한다.

### 백업

세 노드 모두에서 cron이 10분마다 실행되어, `role:slave`이고 노드 우선순위가 가장 높은 살아 있는 replica 한 대만 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`으로 올리고 14일 보관한다. 최근 백업 객체의 나이가 20분을 넘으면 알림을 보낸다. MinIO 자격증명은 `redis-backup` 버킷 PutObject 전용으로 발급하고, 버킷은 SSE 암호화와 object lock(14일, compliance)을 적용한다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다.

## 변경 및 배포 절차

0. 업그레이드 시작 전 master에서 `BGSAVE`로 만든 6.2 형식 dump.rdb를 각 노드 `/var/lib/redis-pre-upgrade/`와 MinIO `redis-backup/pre-upgrade/`에 보관한다(업그레이드 후 24시간 이상 유지).
1. 6.2.14 → 7.2 최신 패치 릴리스(7.2.5가 아니라 공식 보안 advisory 기준 최신 7.2.x로 고정, 서명된 저장소에서 설치) 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
   - 각 노드에서 redis-sentinel도 같은 단계에서 함께 올리고, 단계마다 `SENTINEL CKQUORUM sess`가 OK인지 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
3. 롤백: 7.2가 쓴 RDB(v11)는 6.2.14가 읽지 못하고 7.2 master에서 6.2 replica로 full sync도 할 수 없으므로 기존 데이터 디렉터리를 그대로 쓰는 롤백은 불가능하다. 롤백이 필요하면 세 노드를 모두 멈추고 패키지를 6.2.14로 되돌린 뒤 단계 0에서 보관한 6.2 형식 dump.rdb를 `/var/lib/redis`에 복원하고 zone-a를 master로 시작한 다음 replica 두 대를 순서대로 붙인다. 업그레이드 이후 쓰인 세션은 잃으며(세션은 재생성 가능), 이 손실을 허용하도록 R4를 재합의해야 한다(예상 15분, 리허설로 측정).
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.
   - Ansible 템플릿은 `replicaof`와 Sentinel이 다시 쓰는 `sentinel known-*`·`sentinel monitor` 현재 주소를 관리하지 않는다(drift 방지).
   - 노드 교체 시 새 노드를 replica로 붙인 뒤 Sentinel 3대에 한 대씩 `SENTINEL RESET sess`를 실행하고 `SENTINEL CKQUORUM sess`로 확인한다.

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다.

> 리뷰 비고: C01은 노드 간 26379 허용(F01)과 `min-replicas-to-write 1`(F02) 뒤에야 성립한다. C03은 원래 절차로는 성립하지 않으며(F04), 재정의한 롤백도 데이터 손실 없는 조건은 만족하지 못한다.

## 검증 표 (구현 체크)

| ID | 시험·수집할 것 | 통과 기준 |
|---|---|---|
| G01 | 대상 7.2.x 패치 릴리스의 공식 보안 advisory 확인, 스테이징에서 6.2.14 master → 7.2.x replica 복제와 Lettuce 6.3 + Sentinel TLS 접속 시험 | 알려진 CVE 미해당, 복제 `master_link_status:up`, `+switch-master` 후 재연결 성공 |
| G03 | MinIO 백업으로 빈 VM 3대에 tier 재구축 리허설(VM 생성 포함 여부 명시), 백업 나이 알림 시험, 단계 0 RDB로 6.2 롤백 리허설 | RTO 60분 이내, 데이터 시점 30분 이내, 롤백 15분 이내 |
| G07 | C01: zone-a 네트워크 차단 시험에서 failover·쓰기 재개 시간 측정. C02: 백업 객체 타임스탬프 간격 수집. C03: 롤백 리허설 기록 | 쓰기 재개 30초 이내, 백업 간격 10분±2분, 롤백 15분 이내 |
| G08 | 방화벽 규칙 변경(26379, MinIO egress), MinIO 키 발급, SSH CA 등록의 변경 승인 기록 | 각 변경에 승인된 PR 또는 변경 티켓이 연결됨 |

## 가정

- 앱은 `EVAL`·Lua, Pub/Sub 키스페이스 알림을 쓰지 않는다(쓰면 `-@scripting`을 조정).
- 세션 key에는 모두 TTL이 있다(`volatile-lru`는 TTL 없는 key를 축출하지 않음).
- Lettuce는 Sentinel을 IP로 찾는다.
- Ansible은 bastion을 경유한다.

## 사용자 확인이 필요한 질문

1. R4의 "데이터 손실 없이" 롤백을 "업그레이드 이후 세션 손실 허용"으로 완화할 수 있는가? 아니면 롤백 대신 7.2에서 전진 수정(roll-forward)만 허용할 것인가?
2. 앱이 `EVAL`/Lua와 Pub/Sub를 실제로 사용하는가?
3. dr-1 MinIO의 주소와 redis 노드의 기본 egress 정책은 무엇인가?
4. SSH CA 발급 주체, 감사 로그 보관 기간, 백업·failover 알림의 on-call 담당자는 누구인가?
