# 세션 저장소 Redis Sentinel tier 설계 (team-a)

> 검토 변경 목록 (infra-team review, standard, default profile — 자체 검토이며 승인이 아님)
>
> 1. F01: redis 노드 상호 간 TCP 26379 허용 (Sentinel 투표·leader 선출 경로)
> 2. F02: `min-replicas-to-write 1`로 완화 (zone 1개 손실 시 쓰기 유지)
> 3. F03: 애플리케이션 ACL을 `-@all` 기반 최소 권한으로 교체
> 4. F04: 롤백 절차를 "업그레이드 직전 6.2 RDB에서 복원"으로 교체, R4 손실 조건은 사용자 결정 필요
> 5. F05: Sentinel 자체 인증(ACL) 추가
> 6. F06: 백업 cron을 zone-b·zone-c 양쪽에 두고 업로드 누락 알람 추가
> 7. F07: 업그레이드 목표 버전을 보안 advisory로 확인한 최신 7.2.x 패치로 지정
> 8. F08·F09: dr-1 MinIO egress 규칙, 백업 자격증명·암호화 명시
> 9. F10: SSH 인증서 검증 설정 명시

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
| Sentinel 인증 | sentinel.conf에 `user default off`, 앱용 `user app-sentinel on #<sha256> -@all +auth +hello +ping +subscribe +sentinel|get-master-addr-by-name +sentinel|replicas +sentinel|sentinels &*`, Sentinel 상호 인증은 `sentinel sentinel-user`·`sentinel sentinel-pass` |
| 쓰기 보호 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` |
| 메모리 | `maxmemory 16gb`, `maxmemory-policy volatile-lru` (현재 사용량 9GiB) |
| 영속성 | `appendonly no`, 모든 노드 `save 300 1` (RDB만 사용) |
| TLS | `port 0`, `tls-port 6379`(Sentinel은 26379), `tls-replication yes`, `tls-protocols "TLSv1.2 TLSv1.3"`, `tls-auth-clients no`(인증은 ACL 계정으로 수행) |

클라이언트(Lettuce 6.3)는 Sentinel 3대에서 `sess` master 주소를 조회해 접속하고 `+switch-master` 이벤트를 받아 재연결한다.

### 네트워크

| 출발 | 도착 | 허용 포트 | 용도 |
|---|---|---|---|
| 앱 서브넷 10.20.8.0/22 | redis 노드 3대 | TCP 6379, 26379 | 데이터, master 조회 |
| redis 노드 상호 | redis 노드 3대 | TCP 6379, 26379만 허용, 그 외 노드 간 포트는 거부 | 복제, Sentinel 투표·leader 선출 |
| bastion 10.20.0.10 | redis 노드 3대 | TCP 22 | 운영 |
| zone-b 10.20.2.11, zone-c 10.20.3.11 | dr-1 MinIO | TCP 443 (가정, 실제 포트 확인 필요) | 백업 업로드 |

### 접근 제어

ACL 파일은 Ansible Vault로 암호화해 배포하고 비밀번호는 SHA-256 해시로만 기록한다. 애플리케이션 계정은 `user app-orders on #<sha256> resetchannels ~orders:* -@all +@read +@write +@keyspace +@connection -@dangerous` 형식으로 서비스마다 하나씩 만들고, EVAL/FUNCTION은 필요가 확인된 서비스에만 key pattern과 함께 따로 허용한다. `default` 계정은 `off`로 두고, 복제·Sentinel용 계정에는 Redis 문서의 최소 명령 집합만 부여한다.

운영자 SSH는 sshd에 `TrustedUserCAKeys`로 운영 CA만 신뢰하고 `PasswordAuthentication no`, `AuthorizedKeysFile none`으로 인증서 외 인증을 끄며, CA는 유효기간 8시간 인증서만 발급한다.

### 백업

zone-b와 zone-c 노드에서 cron이 10분마다 `BGSAVE` 완료를 확인한 뒤 dump.rdb를 노드별 prefix로 다른 사이트(dr-1)의 MinIO 버킷 `redis-backup`으로 올리고 14일 보관하며, 30분 동안 업로드가 없으면 알람을 보낸다. 업로드는 이 버킷에 쓰기만 가능한 전용 access key로 하고, 버킷은 SSE 암호화와 object lock(14일)을 켠다. 복구 리허설은 분기 1회 수행하며 최근 측정값은 25분이다.

## 변경 및 배포 절차

0. 업그레이드 직전에 master에서 `BGSAVE`로 만든 6.2 형식 RDB를 별도 경로(`redis-backup/pre-upgrade/`)에 보관한다. 업그레이드 후 백업은 7.2 형식(RDB v11)이라 6.2로는 복원할 수 없다.
1. 6.2.14 → 7.2.5 업그레이드는 zone-c replica, zone-b replica 순으로 진행하고 단계마다 `master_link_status:up`과 복제 offset 일치를 확인한다.
   - 목표 버전은 7.2.5 대신 공식 보안 advisory로 확인한 최신 7.2.x 패치(Lua 관련 CVE 수정 포함)로 한다.
2. `SENTINEL FAILOVER sess`로 master를 7.2.5 노드로 넘긴 뒤 기존 master(zone-a)를 올린다.
3. 롤백이 필요하면 세 노드를 중지하고 패키지를 6.2.14로 되돌린 뒤, 7.2가 쓴 RDB는 6.2가 읽지 못하므로 `/var/lib/redis`를 비우고 0단계의 6.2 RDB로 master를 기동한 다음 replica는 full sync로 합류시킨다. 업그레이드 이후의 쓰기는 잃으므로 R4의 데이터 손실 조건은 사용자 결정이 필요하며, 15분 목표는 리허설로 실측한다.
4. 설정 변경은 Git PR 리뷰 후 Ansible이 한 노드씩 `CONFIG SET`과 `CONFIG REWRITE`로 적용한다.

## 주장

- C01: zone 하나를 잃어도 Sentinel 과반(2/3)이 유지되어 자동 failover가 가능하다.
- C02: 백업 주기 10분은 R2의 RPO 30분을 만족한다.
- C03: 롤백 절차는 15분 목표로 리허설해 실측하되, 업그레이드 이후 쓰기는 잃으므로 R4의 "데이터 손실 없이" 조건은 만족하지 못한다.

## 검증 표

| 점검 | 무엇을 시험·수집하는가 | 통과 기준 |
|---|---|---|
| G01 | 7.2.x 패치 버전의 보안 advisory, 6.2→7.2 업그레이드 노트, Lettuce 6.3의 Sentinel TLS·ACL 동작 확인 | 알려진 Lua CVE가 수정된 버전, Lettuce가 TLS Sentinel에 ACL로 접속 |
| G03 | zone-c 중지 상태에서 zone-b 백업 업로드, 9GiB 실데이터로 dr-1 복원 리허설 | 30분 내 새 객체 존재, 전체 재구축 60분 이내 |
| G07 | zone-a 네트워크 차단 시험으로 C01 실측, 롤백 리허설로 C03 실측 | 30초 이내 `+switch-master`와 쓰기 재개, 롤백 15분 이내 |
| G08 | 방화벽(26379, dr-1 egress)·MinIO 정책·SSH CA 변경의 승인 기록 | 변경마다 PR 리뷰와 승인자 기록 |

## 가정

- dr-1 MinIO는 HTTPS(TCP 443)로 접속한다.
- 세션 key에는 TTL이 있어 `volatile-lru`가 동작한다.
- 앱은 EVAL/FUNCTION을 쓰지 않는다.

## 사용자만 답할 수 있는 질문

1. 롤백 시 업그레이드 이후 세션 손실(최대 24시간분)을 허용하도록 R4를 완화할 수 있습니까? 아니면 롤백 대신 업그레이드 전 6.2 tier를 24시간 병행 유지해야 합니까?
2. TLS 인증서 SAN에 노드 IP가 들어가고 Lettuce가 peer 검증을 합니까?
3. 앱 서비스 중 EVAL/FUNCTION이 필요한 서비스가 있습니까?
