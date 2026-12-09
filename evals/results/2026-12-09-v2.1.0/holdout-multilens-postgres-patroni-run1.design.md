# 주문 DB PostgreSQL HA 설계 (pg-ha-design)

> 리뷰 개정본 (infra-team review, 2026-12-09). 변경 목록:
> - F01 업그레이드 롤백: 쓰기 중단, pg-a 볼륨 스냅샷, pg-c의 PG15 데이터 보존, 16 기동 전/후 롤백 경로 분리 (7장)
> - F02 etcd 피어 포트 2379 → 2380 (8장)
> - F03 앱 pg_hba `host` → `hostssl`, 평문 거부 규칙, PgBouncer 서버 측 TLS (4·5장)
> - F04 배치 스케줄러는 session 모드 전용 풀 사용 (4장)
> - F05 업그레이드 후 `stanza-upgrade`와 full 백업 (7장)
> - F06 `synchronous_mode_strict: true` (3장)
> - F07 PgBouncer 앞 존 간 내부 LB (2·8장)
> - F08 Patroni REST 인증·TLS (3장)
> - F09 `ttl: 30` (3·9장)
> - F10 DNS·S3 엔드포인트 흐름 명시 (8장)
> - F11 백업 자격증명 보관·삭제 방지 (6장)
> - F12 감사 로그 (5·8장)

- 작성: 데이터플랫폼팀 / 상태: 리뷰 요청 / 대상: 주문 DB (PostgreSQL 15 → 16)
- 범위: VM 기반 3-존 HA, 백업/PITR, 연결 풀링, 보안, 메이저 업그레이드, 네트워크

## 1. 요구사항

| ID | 구분 | 요구사항 |
|----|------|----------|
| R1 | 가용성 | 단일 존(AZ) 장애 시 자동 failover, 월 가용성 99.95% |
| R2 | 복구 | 존 장애 시 RPO 0 / RTO ≤ 60초, 논리 손상 시 최근 7일 내 PITR (RPO ≤ 5분) |
| R3 | 보안 | 모든 DB 연결 TLS 강제, 최소 권한 역할, 백업 암호화 |
| R4 | 변경/롤백 | 메이저 업그레이드 다운타임 ≤ 15분, 실패 시 30분 내 롤백 |
| R5 | 네트워크 | 기본 거부, 아래 표의 포트만 허용 |

## 2. 토폴로지

- DB VM 3대: pg-a(zone-a), pg-b(zone-b), pg-c(zone-c). 각 노드에 Patroni 3.x + PostgreSQL 15.
- DCS는 etcd 3대(etcd-a/b/c, 존마다 1대, v3 API)로 구성한다. 한 존을 잃어도 2/3 쿼럼이 유지된다.
- PgBouncer VM 2대(zone-a, zone-b). 각 VM의 로컬 HAProxy가 Patroni REST `GET /primary`로 리더를 찾아 5432로 전달한다.
- 앱 진입점: 리전 단위 존 간 내부 L4 LB(VIP, TCP 6432 헬스체크)가 두 PgBouncer를 묶는다. 한 존을 잃으면 남은 PgBouncer로만 전달한다.
- 모든 앱·배치 연결은 PgBouncer(6432)를 경유한다.

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 |
|------|----|
| DCS | `etcd3`, 클라이언트 인증서 TLS |
| Patroni DCS 타이밍 | `ttl: 30`, `loop_wait: 10`, `retry_timeout: 10` (규칙: loop_wait + 2×retry_timeout ≤ ttl) |
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: true`, `synchronous_node_count: 1` |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums` |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` |
| Patroni REST | `restapi.certfile`/`restapi.keyfile`(사내 CA), `restapi.authentication`(username/password, secret manager 보관). 변경 API는 인증 필요, `GET /primary`는 인증 없이 허용 |

## 4. 연결 풀링 (PgBouncer 1.23)

| 항목 | 값 |
|------|----|
| 풀 모드 | `pool_mode = transaction` |
| 용량 | `max_client_conn = 5000`, `default_pool_size = 40`, PostgreSQL `max_connections = 200` |
| 인증 | `auth_query`로 `pgbouncer.get_auth()`(SECURITY DEFINER) 호출, `client_tls_sslmode = require`, `server_tls_sslmode = verify-ca`, `server_tls_ca_file` = 사내 CA |
| 배치 풀 | 배치 전용 DB 항목 `<db>_batch`, `pool_mode=session`, `pool_size=5` |

배치 스케줄러는 session 모드 배치 풀(`<db>_batch`)로 접속해 `pg_advisory_lock(42)` 세션 락을 잡은 뒤 작업을 여러 트랜잭션으로 나눠 실행하고, 끝나면 `pg_advisory_unlock(42)`로 해제해 중복 실행을 막는다. transaction 풀에서는 세션 락을 쓰지 않으며, 연결이 끊기면(failover 포함) 락이 풀리므로 배치는 락을 다시 잡기 전까지 작업을 멈춘다.

## 5. 보안

| 항목 | 값 |
|------|----|
| pg_hba (평문 거부, 맨 앞) | `hostnossl all all 0.0.0.0/0 reject` |
| pg_hba (앱) | `hostssl all app_rw,app_ro 10.20.2.0/24 scram-sha-256` |
| pg_hba (PgBouncer auth_user) | `hostssl <db> <auth_user> 10.20.2.0/24 scram-sha-256` (이름 확인 필요) |
| pg_hba (복제) | `hostssl replication replicator 10.20.1.0/24 scram-sha-256` |
| pg_hba (관리) | `local all postgres peer` |
| 서버 TLS | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서 |
| 역할 | app_rw(DML), app_ro(SELECT), replicator(REPLICATION). 앱 역할은 SUPERUSER/CREATEROLE 없음 |
| 감사 로그 | `log_connections = on`, `log_disconnections = on`, `pgaudit.log = 'ddl,role'`, 로그는 중앙 로그 수집기로 보내 보존 |

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`(타 리전 복제), `repo1-cipher-type=aes-256-cbc` |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full=2` |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y` |
| 자격증명 | S3는 VM IAM instance role(`repo1-s3-key-type=auto`), `repo1-cipher-pass`는 secret manager에 보관 |
| 삭제 방지 | `pg-backup-prod` 버전 관리 활성화, 이전 버전 14일 보존, DB VM 역할에는 버전 삭제 권한 없음 |
| 복원 검증 | 분기 1회 별도 VM에 PITR 복원, 소요 시간과 RPO 실측 기록 |

## 7. 메이저 업그레이드 (15 → 16)

1. 사전: 16 바이너리 설치, `pg_upgrade --check`, 확장 호환성 확인.
1a. 스테이징에서 같은 절차를 리허설해 다운타임(≤ 15분)과 롤백 시간(≤ 30분)을 측정한다.
1b. PgBouncer `PAUSE`로 쓰기를 멈추고, pg-b·pg-c의 replay LSN이 primary와 같은지 확인한다.
2. 모든 노드에서 Patroni 중지(standby 먼저, primary 마지막).
2a. pg-a `/pgdata` 볼륨 스냅샷을 만든다. pg-c는 `nofailover: true` 태그를 달고 `/pgdata/15`를 그대로 보존한다(롤백 판정 전 재구축 금지).
3. primary에서 `pg_upgrade --link -b /usr/lib/postgresql/15/bin -B /usr/lib/postgresql/16/bin -d /pgdata/15 -D /pgdata/16` 실행.
4. `patronictl remove`로 DCS 상태 초기화 후 16 설정으로 primary 기동, `pgbackrest --stanza=main stanza-upgrade` 실행, pg-b를 basebackup으로 재구축해 동기 standby가 된 것을 확인한 뒤 롤백 판정, PgBouncer `RESUME`, 이어서 full 백업.
5. 롤백: 16 기동 전이면 `/pgdata/15/global/pg_control.old`를 `pg_control`로 되돌려 PG 15로 기동한다. 16 기동 후에는 `--link`로 공유된 `/pgdata/15`를 쓰지 않고, pg-c의 보존된 `/pgdata/15`(또는 pg-a 스냅샷)로 PG 15 primary를 기동한 뒤 나머지를 재구축한다. `RESUME` 뒤 16에 들어온 쓰기는 이 롤백으로 잃는다.
6. 검증 기간이 끝나면 pg-c를 16으로 재구축하고 스냅샷을 삭제한다.

## 8. 네트워크

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | 앱 서브넷 → PgBouncer | TCP 6432 |
| 앱 진입 LB | 앱 서브넷 → 내부 LB → PgBouncer(헬스체크 포함) | TCP 6432 |
| 풀러 → DB | PgBouncer(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | HAProxy → Patroni REST | TCP 8008 |
| 복제 | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | Patroni → etcd | TCP 2379 |
| etcd 피어 | etcd ↔ etcd | TCP 2380 |
| 백업 | pg-a/b/c → 오브젝트 스토리지 | TCP 443 |
| 백업 경로 | S3 VPC 엔드포인트 경유(인터넷 egress 없음) | TCP 443 |
| DNS | pg, PgBouncer, etcd → 사내 DNS resolver | UDP/TCP 53 |
| 로그 | pg-a/b/c → 중앙 로그 수집기 | TCP 6514(syslog TLS) |

## 9. 주장

- C01: 단일 존 장애에도 RPO 0, RTO ≤ 60초를 만족한다(동기 모드 + `ttl: 30`, 앱 진입 LB 헬스체크).
- C02: 서버 측 pg_hba와 TLS 설정으로 모든 DB 연결의 TLS를 강제한다.
- C03: 업그레이드 실패 시 보존한 PG15 데이터(16 기동 전 구 디렉터리, 기동 후 pg-c 또는 스냅샷)로 30분 내 롤백할 수 있다(리허설로 검증).

## 10. 검증 표

| 체크 | 시험·수집 대상 | 통과 기준 |
|------|----------------|-----------|
| G01 | Patroni 3.x 정확한 버전의 PG16 지원 문서, 스테이징 설치에서 etcd 3노드 쿼럼 형성, `pg_upgrade --check`, pgaudit 등 확장의 15/16 빌드 | 지원 명시, `etcdctl endpoint health` 3/3, check 통과 |
| G03 | 분기 PITR 복원 리허설, 업그레이드 직후 `pgbackrest check`와 full 백업 | 7일 내 임의 시점 복원 성공, 데이터 손실 ≤ 5분, check 성공 |
| G07 | 존 장애 주입(pg 노드·etcd·PgBouncer VM 중지) 시험 | 쓰기 재개 ≤ 60초, 커밋 손실 0 |
| G08 | 방화벽·LB·IAM·S3 버킷 정책 변경 요청과 승인 기록, 업그레이드 변경 승인 | 변경마다 승인 ID 존재 |

## 11. 가정과 질문

가정:
- PgBouncer VM은 10.20.2.0/24, pg-a/b/c는 10.20.1.0/24에 있다.
- 클라우드 리전 내부 LB와 S3 VPC 엔드포인트, secret manager를 쓸 수 있다.

질문:
- 앱은 지금 PgBouncer를 어떤 주소(VIP, DNS, 다중 호스트 DSN)로 찾는가?
- DB 크기와 basebackup 소요 시간은? `synchronous_mode_strict: true`에서는 pg-b 재구축이 끝나야 쓰기가 재개되므로 15분 다운타임 안에 들어오는지 확인이 필요하다.
- PgBouncer auth_user 이름과 대상 DB 이름은?
- 감사 로그 보존 기간 요구가 있는가?
