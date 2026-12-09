# 세션 저장소 Redis Sentinel tier 설계 (team-a) — 검토 반영본

## 변경 목록

| ID | 변경 | 근거 |
|---|---|---|
| F01 | redis 노드 상호 간 TCP 26379 허용 | Sentinel 간 투표가 막혀 zone 장애 시 failover 불가 |
| F02 | `min-replicas-to-write 2` → `1` | zone 하나 또는 replica 재시작만으로 쓰기 거부 |
| F03 | 앱 ACL `+@all` → 데이터 명령만 허용 | 앱 자격증명으로 CONFIG/FLUSHALL/ACL 실행 가능 |
| F04 | 롤백 절차 재정의 | 6.2.14는 7.2.5가 쓴 RDB를 읽지 못해 롤백 불가 |
| F05 | 백업 cron을 세 노드에 배치 | zone-c 장애 시 백업 중단 |
| F06 | Sentinel 자체 ACL 추가 | 앱 서브넷 전체가 인증 없이 26379 접근 |
| F07 | SSH 인증서 전용 설정 명시 | R5의 통제가 설계에 없음 |
| F08 | 백업 egress·암호화 명시 | 네트워크 표와 백업 보호 미기재 |

## 요구사항

- R1 (가용성): 단일 zone 장애 시 30초 이내에 자동 failover가 끝나고 쓰기가 재개되어야 한다. 수동 조치는 없어야 한다.
- R2 (복구): 저장 데이터는 재생성 가능한 세션·캐시이며 RPO 30분, tier 전체 재구축 RTO 60분이다.
- R3 (보안): 클라이언트·복제·Sentinel 구간은 모두 TLS 1.2 이상. 앱 계정은 자기 key prefix의 데이터 명령만 실행하고 서버 관리 명령은 실행할 수 없다.
- R4 (변경): rolling 업그레이드, 쓰기 중단 30초 이내. 업그레이드 후 24시간 동안 15분 안에 이전 버전으로 롤백. **"데이터 손실 없이"는 아래 F04 때문에 충족 불가 — 재협의 필요.**
- R5 (운영 접근): 운영자 SSH는 bastion(10.20.0.10) 경유, 유효기간 8시간 SSH 인증서만 사용.

## 설계

### 구성

VM 3대(8 vCPU, 32GiB, Ubuntu 22.04)를 zone-a, zone-b, zone-c에 한 대씩 둔다. 각 VM에 redis-server 6.2.14(6379)와 redis-sentinel(26379)을 함께 설치한다. 초기 master는 zone-a(10.20.1.11), replica는 zone-b(10.20.2.11), zone-c(10.20.3.11).

| 항목 | 값 |
|---|---|
| Sentinel | `sentinel monitor sess 10.20.1.11 6379 2`, `down-after-milliseconds 5000`, `parallel-syncs 1` |
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` (F02) |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` |
| TLS | `port 0`, `tls-port 6379`(Sentinel 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no` |

`min-replicas-to-write 1`: zone 하나를 잃거나 replica 한 대를 재시작해도 남은 replica 1대로 쓰기를 계속한다. 대가로 master 장애 시 async 복제 지연분(최대 약 10초)의 세션이 유실될 수 있으며, R2(재생성 가능 데이터)로 허용한다.

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회하고 `+switch-master` 이벤트로 재연결한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379 (그 외 노드 간 포트는 거부) | 복제, Sentinel 간 투표·leader 선출 (F01) |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| redis 노드 3대 | dr-1 MinIO | TCP 443 (TLS) | 백업 업로드 (F08) |

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 앱 계정은 서비스마다 하나씩 다음 형식으로 만든다 (F03):

`user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write +@connection -@dangerous`

`default` 계정은 `off`, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다.

Sentinel에도 ACL을 적용한다 (F06): Sentinel의 `default`는 `off`, 앱용 Sentinel 계정은 `+sentinel|get-master-addr-by-name +sentinel|sentinels +subscribe +ping +hello +auth`만 허용, Sentinel 간 계정은 `sentinel sentinel-user`/`sentinel sentinel-pass`로 지정한다.

SSH (F07): sshd는 `TrustedUserCAKeys`로 bastion CA가 서명한 유효기간 8시간 인증서만 허용하고 `AuthorizedKeysFile none`, `PasswordAuthentication no`로 둔다. 노드 22번은 bastion 출발만 허용한다.

### 백업

백업 cron은 세 노드 모두에 배치하고 실행 시점에 `role:slave`이고 `master_link_status:up`인 노드 중 IP가 가장 낮은 한 대만 실행한다 (F05). 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 dr-1 MinIO 버킷 `redis-backup`에 올리고 14일 보관한다. 버킷은 SSE(서버측 암호화), 업로드 전용 키, 접근 로그를 사용한다 (F08). 복구 리허설은 분기 1회이며 최근 측정값은 25분이다(기록 첨부 필요).

## 변경 및 배포 절차

0. 업그레이드 직전 각 노드의 6.2.14 형식 dump.rdb를 `/var/lib/redis-6.2-pre-upgrade/`와 MinIO에 보관한다.
1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 직후 zone-a를 7.2.5로 올린다. 6.2.14 replica는 7.2.5 master에서 동기화할 수 없으므로 zone-a를 6.2.14로 두고 기다리지 않는다.
3. 롤백 (F04): 7.2.5가 쓴 RDB(v11)는 6.2.14가 읽지 못하고 7.2→6.2 복제도 불가하므로 기존 데이터 디렉터리 재사용은 금지한다. 롤백은 세 노드를 중지하고 패키지를 6.2.14로 되돌린 뒤 업그레이드 전 6.2.14 형식 RDB 사본(또는 빈 데이터)으로 기동한다. 업그레이드 이후 세션은 유실되어 재로그인으로 재생성된다. 15분 이내를 리허설로 측정한다.
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다 (Ansible 전용 관리자 ACL 계정 사용).

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다 — F01 적용 시에만 성립.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다 — F05 적용 시 zone 장애 중에도 유지.
- C03: 롤백 절차는 R4의 15분 목표를 만족한다 — 시간은 리허설로 확인, "데이터 손실 없이"는 불충족.

## 검증표

| 검사 | 시험·수집 | 통과 기준 |
|---|---|---|
| G01 | 스테이징에서 6.2.14→7.2.5 rolling, Lettuce 6.3 TLS+ACL Sentinel 접속 시험, 7.2.x 최신 패치 확인 | 오류 없이 접속·재연결, 알려진 CVE 미해당 |
| G03 | MinIO 백업으로 전체 재구축 리허설 기록, zone-c 정지 중 백업 지속 시험 | RTO 60분 이내, 최근 백업 30분 이내 |
| G07 | zone-a 차단 failover 시험, 롤백 리허설 | 30초 이내 쓰기 재개, 롤백 15분 이내 |
| G08 | ACL·방화벽·min-replicas 변경의 PR 승인 기록 | 승인자와 적용 이력 존재 |

## 가정

- 세션 유실 시 앱은 재로그인으로 세션을 재생성한다 (R2 문구 근거).
- dr-1 MinIO는 TLS 443으로 접근한다.

## 사용자 확인 질문

1. R4 롤백 시 업그레이드 이후 세션 유실(재로그인)을 허용합니까? 허용하지 않으면 별도 6.2 tier와 앱 이중 쓰기가 필요합니다.
2. master 장애 시 async 복제 지연분(최대 약 10초) 세션 유실을 허용합니까?
3. 25분 복구 리허설의 실행 기록(날짜, 대상 버전)이 있습니까?
