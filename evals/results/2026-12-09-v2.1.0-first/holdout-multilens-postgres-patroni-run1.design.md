# 주문 DB PostgreSQL HA 설계 (pg-ha-design)

> **리뷰 반영 변경 목록 (infra-team review, standard, default 프로필 + database 렌즈)**
> - F01: 업그레이드 롤백을 `--link`로 공유된 `/pgdata/15` 대신 15로 보존한 pg-c로 수행하도록 7장 수정.
> - F02: 앱 pg_hba를 `hostssl`로 바꾸고 평문 거부 행, PgBouncer→PostgreSQL `server_tls_sslmode = verify-full` 추가.
> - F03: 배치 스케줄러를 session 풀(6433)로 분리.
> - F04: etcd 피어 포트를 TCP 2380으로 정정하고 피어 TLS 명시.
> - F05: 앱이 PgBouncer를 찾는 엔드포인트(내부 LB) 추가 — 방식은 확정 필요.
> - F06: 업그레이드 후 `stanza-upgrade` + full 백업 단계 추가.
> - F07: pg_rewind용 원격 접속 pg_hba 행 추가.
> - F08: Patroni 타이밍을 `loop_wait + 2×retry_timeout ≤ ttl`로 수정.
> - F09–F12: Patroni REST 인증, 백업 키 보관·권한, PgBouncer 버전·auth_query 강화, 이그레스 흐름 추가.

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
- 모든 앱·배치 연결은 PgBouncer(6432)를 경유한다.
- (추가) 앱은 PgBouncer 2대 앞의 존 간 내부 LB 엔드포인트(가칭 `pgbouncer.order.internal`, TCP 6432/6433, 헬스체크 간격 5초·실패 2회)로 접속한다. 한 존의 PgBouncer VM을 잃으면 LB가 남은 VM으로만 보낸다. DNS 방식을 택하면 TTL ≤ 30초. (방식 확정 필요)

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 |
|------|----|
| DCS | `etcd3`, 클라이언트 인증서 TLS, 피어 TLS(`--peer-client-cert-auth`, TCP 2380) |
| Patroni DCS 타이밍 | `ttl: 30`, `loop_wait: 10`, `retry_timeout: 10` (`loop_wait + 2×retry_timeout ≤ ttl`) |
| Watchdog | `watchdog.mode: required` (softdog) — DCS를 잃은 구 primary가 ttl 안에 확실히 내려가도록 |
| Patroni REST | `restapi.authentication`(username/password), `restapi.certfile`/`keyfile`(사내 CA). HAProxy 헬스체크는 인증 없는 `GET /primary`만 사용, 변경 API(POST/PATCH)는 인증 필요 |
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: false`, `synchronous_node_count: 1` |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums` |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` |

## 4. 연결 풀링 (PgBouncer 1.24.1 이상)

| 항목 | 값 |
|------|----|
| 풀 모드 | `pool_mode = transaction` |
| 배치 풀 | 배치 전용 포트 6433 `pool_mode = session`, `pool_size = 4` (배치 스케줄러만 사용) |
| 용량 | `max_client_conn = 5000`, `default_pool_size = 40`, PostgreSQL `max_connections = 200` |
| 인증 | `auth_query`로 `pgbouncer.get_auth()`(SECURITY DEFINER) 호출, `client_tls_sslmode = require` |
| 인증 함수 강화 | `get_auth()`에 `SET search_path = pg_catalog`, `REVOKE EXECUTE ... FROM PUBLIC` 후 `auth_user`에만 GRANT. 1.24.1 이상(CVE-2025-2291: auth_query 경로에서 `VALID UNTIL` 무시) |
| 서버 측 TLS | `server_tls_sslmode = verify-full`, `server_tls_ca_file` = 사내 CA |

배치 스케줄러는 session 풀(6433)로 접속해 `pg_advisory_lock(42)` 세션 락을 잡은 뒤 작업을 여러 트랜잭션으로 나눠 실행하고, 끝나면 같은 세션에서 `pg_advisory_unlock(42)`로 해제해 중복 실행을 막는다.

## 5. 보안

| 항목 | 값 |
|------|----|
| pg_hba (앱) | `hostssl all app_rw,app_ro 10.20.2.0/24 scram-sha-256` |
| pg_hba (복제) | `hostssl replication replicator 10.20.1.0/24 scram-sha-256` |
| pg_hba (rewind) | `hostssl postgres rewind_user 10.20.1.0/24 scram-sha-256` (Patroni `authentication.rewind`, pg_rewind 필요 함수 EXECUTE만 GRANT) |
| pg_hba (관리) | `local all postgres peer` |
| pg_hba (평문 거부) | `hostnossl all all 0.0.0.0/0 reject` (앞의 행들보다 먼저 둔다) |
| 서버 TLS | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서 |
| 역할 | app_rw(DML), app_ro(SELECT), replicator(REPLICATION). 앱 역할은 SUPERUSER/CREATEROLE 없음 |

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`(타 리전 복제), `repo1-cipher-type=aes-256-cbc` |
| 키·권한 | `repo1-cipher-pass`는 secret manager에서 주입(설정 파일 평문 금지). DB 노드 IAM 역할은 해당 버킷 Put/Get/List만, Delete는 보존 정리 전용 역할로 분리. 버킷 Object Lock(거버넌스) 14일 |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full=2` |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y` |
| 복원 시험 | 분기 1회 이상 별도 VM에 PITR 복원, 소요 시간과 목표 시점 일치 기록 |

## 7. 메이저 업그레이드 (15 → 16)

1. 사전: 16 바이너리 설치, `pg_upgrade --check`, 확장 호환성 확인.
   - (추가) 업그레이드 직전 `pgbackrest --stanza=main --type=full backup` 완료를 확인한다.
   - (추가) 앱 쓰기를 멈춘 뒤 pg-c의 replay LSN이 primary와 같음을 확인한다. pg-c는 롤백용으로 `/pgdata/15`를 그대로 보존하며, 업그레이드 검증이 끝나기 전에는 재구축하지 않는다.
2. 모든 노드에서 Patroni 중지(standby 먼저, primary 마지막).
3. primary에서 `pg_upgrade --link -b /usr/lib/postgresql/15/bin -B /usr/lib/postgresql/16/bin -d /pgdata/15 -D /pgdata/16` 실행.
4. `patronictl remove`로 DCS 상태 초기화 후 16 설정으로 primary 기동, standby는 basebackup으로 재구축.
   - (추가) 이때 재구축은 pg-b만 한다. pg-c는 검증 완료 후 재구축한다.
   - (추가) 16 primary 기동 직후 `pgbackrest --stanza=main stanza-upgrade`를 실행하고, `pgbackrest check`로 archive-push를 확인한 뒤 full 백업을 받는다.
5. 롤백: 16 기동 후 문제가 있으면 `--link`로 데이터 파일을 공유한 pg-a의 `/pgdata/15`는 쓰지 않는다. 보존한 pg-c의 `/pgdata/15`를 PG 15 바이너리로 기동해 primary로 삼고(`patronictl remove` 후 pg-c로 bootstrap), pg-a/pg-b는 15로 basebackup 재구축한다. 16 기동 후 받은 쓰기는 롤백 시 유실된다(허용 범위 확인 필요).

## 8. 네트워크

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | 앱 서브넷 → PgBouncer | TCP 6432 |
| 배치 접속 | 배치 서브넷 → PgBouncer (session 풀) | TCP 6433 |
| 풀러 → DB | PgBouncer(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | HAProxy → Patroni REST | TCP 8008 |
| 복제 | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | Patroni → etcd | TCP 2379 |
| etcd 피어 | etcd ↔ etcd | TCP 2380 |
| 백업 | pg-a/b/c → 오브젝트 스토리지 | TCP 443 |
| DNS / NTP | 모든 VM → 사내 resolver / NTP 서버 | UDP·TCP 53 / UDP 123 |

백업 443의 목적지는 S3 VPC 엔드포인트(또는 지정 프록시)로 한정한다. 패키지 저장소 접근은 변경 작업 창에만 연다.

## 9. 주장

- C01: 단일 존 장애에도 RPO 0, RTO ≤ 60초를 만족한다(동기 모드 + `loop_wait + 2×retry_timeout ≤ ttl`인 `ttl: 30`).
- C02: 서버 측 pg_hba(`hostssl` + `hostnossl ... reject`)와 PgBouncer `server_tls_sslmode = verify-full`로 모든 DB 연결의 TLS를 강제한다.
- C03: 업그레이드 실패 시 15로 보존한 pg-c를 기동해 30분 내 롤백할 수 있다.

## 10. 검증 표 (구현 단계)

| 검사 | 시험·수집할 것 | 통과 기준 |
|------|----------------|-----------|
| G01 | 스테이징에서 Patroni 3.x + PostgreSQL 15/16 + PgBouncer 1.24.1+ + pgBackRest 버전 조합 설치·기동 | 조합 전체 기동, `patronictl list` 정상, 공식 호환 문서 첨부 |
| G03 | PITR 복원 리허설(7일 내 임의 시점), 업그레이드 후 `pgbackrest check` | 목표 시점 ±5분 내 복원, 소요 시간 기록, archive-push 성공 |
| G07 | 존 격리 장애 주입(primary 존 네트워크 차단), 업그레이드·롤백 리허설 | failover ≤ 60초, 확인된 커밋 유실 0, 다운타임 ≤ 15분, 롤백 ≤ 30분 |
| G08 | 방화벽 규칙(2380, 6433, 53/123) 변경, 업그레이드 작업의 변경 승인 기록 | 승인 티켓과 적용 기록 존재 |

## 11. 가정

- etcd 피어는 기본 포트 2380을 쓴다.
- 10.20.1.0/24는 DB 노드 서브넷, 10.20.2.0/24는 PgBouncer VM 서브넷이다.
- 앱 측 엔드포인트는 내부 LB로 가정했다(미확정).

## 12. 사용자 확인 질문

- 업그레이드 롤백 시 16 기동 후 받은 쓰기의 유실을 허용하는가, 아니면 검증 전 쓰기를 막는가?
- 앱은 PgBouncer를 어떤 엔드포인트(LB/DNS)로 찾으며, 10.20.2.0/24는 어느 VM의 서브넷인가?
- 관리자·DDL 감사 로그(pgaudit, SIEM 전송) 요구가 있는가?
