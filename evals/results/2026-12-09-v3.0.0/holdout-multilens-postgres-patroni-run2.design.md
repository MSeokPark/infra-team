# 주문 DB PostgreSQL HA 설계 (pg-ha-design)

## 변경 요약 (추가)

| 원문 위치 | 새 값 | 이유 |
|---|---|---|
| §2 토폴로지 | 앱 → 존 간 L4 로드밸런서 → PgBouncer 2대, HAProxy 헬스체크 주기 명시 | zone 장애 시 앱 진입점 전환 경로 부재 |
| §3 DCS 타이밍 | `ttl: 20`, `loop_wait: 5`, `retry_timeout: 5` | loop_wait + 2×retry_timeout ≤ ttl 조건 위반 |
| §4 인증 | `auth_user = pgbouncer_auth`, `server_tls_sslmode = verify-full` | PgBouncer→DB 구간 TLS 강제 |
| §4 배치 락 | 배치 전용 session 풀 | transaction 풀에서 세션 advisory lock 깨짐 |
| §5 pg_hba | `hostssl` 전환, `hostnossl` 거부, auth_user·rewind 항목 추가 | TLS 강제(R3, C02), 누락 접속 경로 |
| §5 보안 | Patroni REST 인증·TLS, 감사 로그 | 무인증 관리 API, 변경 추적 부재 |
| §6 백업 | 분기 1회 PITR 복원 리허설 | 복원 가능성 미검증 |
| §7 업그레이드 | 직전 full 백업, pg-c 15 보존, stanza-upgrade, 롤백 절차 교체 | `--link` 모드에서 15 재기동 불가, 업그레이드 후 WAL 보관 중단 |
| §8 네트워크 | etcd 피어 TCP 2380, DNS·NTP·모니터링·로그·관리·LB 흐름 | 기본 거부에서 필수 흐름 누락 |
| §9 주장 C03 | 보존한 15 노드 승격으로 롤백 | 기존 롤백 경로가 성립하지 않음 |
| §10~11 | 검증 표, 가정·질문 | 구현 전 확인 항목 |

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
- Patroni는 정확한 버전(예: 3.3.x)으로 고정하고, 업그레이드 시 `bin_dir`·`data_dir` 변경분을 설정 diff로 남긴다. (추가, 버전은 확인 필요 기본값)
- DCS는 etcd 3대(etcd-a/b/c, 존마다 1대, v3 API)로 구성한다. 한 존을 잃어도 2/3 쿼럼이 유지된다.
- PgBouncer VM 2대(zone-a, zone-b). 각 VM의 로컬 HAProxy가 Patroni REST `GET /primary`로 리더를 찾아 5432로 전달한다.
- HAProxy 헬스체크는 `inter 2s fall 2 rise 2`, `on-marked-down shutdown-sessions`로 둔다. (추가, 확인 필요 기본값)
- 앱 진입점: 앱은 존 간 L4 로드밸런서(TCP 6432, 헬스체크 5초 간격)를 통해 PgBouncer 2대에 접속하며, 한 존의 PgBouncer가 죽으면 LB가 남은 쪽으로만 보낸다. (추가, 확인 필요 기본값)
- 모든 앱·배치 연결은 PgBouncer(6432)를 경유한다.

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 |
|------|----|
| DCS | `etcd3`, 클라이언트 인증서 TLS |
| Patroni DCS 타이밍 | `ttl: 20`, `loop_wait: 5`, `retry_timeout: 5` (loop_wait + 2×retry_timeout ≤ ttl) (변경)
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: false`, `synchronous_node_count: 1` |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums` |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` |

## 4. 연결 풀링 (PgBouncer 1.23)

| 항목 | 값 |
|------|----|
| 풀 모드 | `pool_mode = transaction` |
| 용량 | `max_client_conn = 5000`, `default_pool_size = 40`, PostgreSQL `max_connections = 200` |
| 인증 | `auth_query`로 `pgbouncer.get_auth()`(SECURITY DEFINER, owner 전용 `search_path` 고정, EXECUTE는 `pgbouncer_auth`만) 호출, `auth_user = pgbouncer_auth`, `client_tls_sslmode = require`, `server_tls_sslmode = verify-full`, `server_tls_ca_file` = 사내 CA (변경)
| 배치 풀 | `[databases]`에 배치 전용 별칭 `orders_batch`를 두고 `pool_mode = session`, `pool_size = 5` (추가, 확인 필요 기본값)

배치 스케줄러는 배치 전용 session 풀로 접속해 `pg_advisory_lock(42)` 세션 락을 잡은 뒤 같은 서버 세션에서 작업을 여러 트랜잭션으로 나눠 실행하고, 끝나면 `pg_advisory_unlock(42)`로 해제해 중복 실행을 막는다. (변경)

## 5. 보안

| 항목 | 값 |
|------|----|
| pg_hba (비TLS 거부, 첫 줄) | `hostnossl all all 0.0.0.0/0 reject` (추가)
| pg_hba (앱) | `hostssl all app_rw,app_ro 10.20.2.0/24 scram-sha-256` (변경)
| pg_hba (PgBouncer auth_user) | `hostssl all pgbouncer_auth 10.20.2.0/24 scram-sha-256` (추가)
| pg_hba (복제) | `hostssl replication replicator 10.20.1.0/24 scram-sha-256` |
| pg_hba (pg_rewind) | `hostssl all rewind_user 10.20.1.0/24 scram-sha-256`, Patroni `authentication.rewind`에 `rewind_user` 지정 (추가)
| pg_hba (관리) | `local all postgres peer` |
| 서버 TLS | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서 |
| 역할 | app_rw(DML), app_ro(SELECT), replicator(REPLICATION). 앱 역할은 SUPERUSER/CREATEROLE 없음 |
| Patroni REST | `restapi.authentication`(쓰기 API 인증), `restapi.certfile`/`keyfile`(TLS), `restapi.allowlist` = pg-a/b/c·PgBouncer VM (추가)
| 감사 로그 | `log_connections = on`, `log_disconnections = on`, `pgaudit.log = 'ddl,role'`, PostgreSQL·Patroni·etcd 로그를 중앙 로그 시스템으로 전송 (추가)

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`(타 리전 복제), `repo1-cipher-type=aes-256-cbc` |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full=2` |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y` |
| 복원 검증 | 분기 1회 PITR 복원 리허설(별도 VM, 임의 시점 복원), 소요 시간과 복원 시점 차이를 기록 (추가, 주기는 확인 필요 기본값)

## 7. 메이저 업그레이드 (15 → 16)

1. 사전: 16 바이너리 설치, `pg_upgrade --check`, 확장 호환성 확인.
   - 업그레이드 직전 `pgbackrest --stanza=main --type=full backup`을 받고 성공을 확인한다. (추가)
2. 모든 노드에서 Patroni 중지(standby 먼저, primary 마지막). 이때 pg-c는 PG 15 상태로 중지해 보존하고 Patroni 자동 기동을 끈다. (변경)
3. primary에서 `pg_upgrade --link -b /usr/lib/postgresql/15/bin -B /usr/lib/postgresql/16/bin -d /pgdata/15 -D /pgdata/16` 실행.
4. `patronictl remove`로 DCS 상태 초기화 후 16 설정으로 primary 기동, standby는 pg-b만 basebackup으로 재구축하고 pg-c는 검증 기간(24시간, 확인 필요 기본값)이 끝난 뒤 재구축한다. (변경)
   - primary 기동 직후 `pgbackrest --stanza=main stanza-upgrade`를 실행하고 `pgbackrest check` 통과 후 즉시 full 백업을 받는다. (추가)
5. 롤백: `--link` 모드로 16을 기동한 뒤에는 `/pgdata/15`를 다시 기동할 수 없으므로, 16 primary를 중지하고 보존한 pg-c를 PG 15로 기동해 새 클러스터로 승격한 뒤 pg-a·pg-b를 15로 재구축한다. 16에서 커밋된 쓰기는 잃는다. (변경)

## 8. 네트워크

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | 앱 서브넷 → PgBouncer | TCP 6432 |
| LB 헬스체크 | 존 간 L4 LB → PgBouncer | TCP 6432 (추가)
| 풀러 → DB | PgBouncer(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | HAProxy → Patroni REST | TCP 8008 |
| 복제 | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | Patroni → etcd | TCP 2379 |
| etcd 피어 | etcd ↔ etcd | TCP 2380 (변경)
| 백업 | pg-a/b/c → 오브젝트 스토리지 | TCP 443 |
| DNS | DB·PgBouncer·etcd VM → 사내 DNS | UDP/TCP 53 (추가)
| 시간 동기화 | 모든 VM → 사내 NTP | UDP 123 (추가)
| 모니터링 | 모니터링 서버 → 모든 VM exporter | TCP 9100, 9187, 8008 (추가, 확인 필요 기본값)
| 로그 전송 | 모든 VM → 중앙 로그 수집기 | 수집기 포트(확인 필요) (추가)
| 관리 접속 | 배스천 → 모든 VM | TCP 22 (추가)

## 9. 주장

- C01: 단일 존 장애에도 RPO 0, RTO ≤ 60초를 만족한다(동기 모드 + 짧은 ttl).
- C02: 서버 측 pg_hba와 TLS 설정으로 모든 DB 연결의 TLS를 강제한다.
- C03: 업그레이드 실패 시 보존한 PG 15 노드(pg-c) 승격으로 30분 내 롤백할 수 있다. 단, 업그레이드 뒤 커밋된 쓰기는 잃는다. (변경)

## 10. 검증 (추가)

| 항목 | 시험 또는 수집할 것 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | etcd 클러스터 구성 후 `etcdctl endpoint health --cluster`, Patroni·PgBouncer·pgBackRest·확장의 PG 16 호환 버전 목록, `pg_upgrade --check` | 3/3 healthy, 호환 버전 표 확정, check 통과 |
| 데이터 유실 방지 및 복구 가능성 (G03) | PITR 복원 리허설, 업그레이드 리허설 후 `pgbackrest check`, 동기 standby 승격 시 커밋 유실 시험 | 복원 시점 차이 ≤ 5분, check 통과, 유실 0건 |
| 핵심 기술 주장별 근거 (G07) | zone-a 네트워크 차단 시험(C01), `sslmode=disable` 접속 시도(C02), 스테이징 롤백 리허설(C03) | 쓰기 재개 ≤ 60초, 비TLS 접속 거부, 롤백 ≤ 30분 |
| 외부 시스템 변경 및 승인 이력 (G08) | 방화벽 규칙, LB, DNS, 업그레이드 작업의 변경 요청 번호와 승인자 | 모든 변경에 승인 기록 존재 |

## 11. 가정과 질문 (추가)

- 가정: 10.20.2.0/24는 PgBouncer VM 서브넷, 10.20.1.0/24는 DB VM 서브넷이다.
- 가정: 앱은 단일 LB 주소로 접속한다. 앱 측 다중 호스트 연결 문자열을 쓰면 LB 대신 그 설정을 명시한다.
- 질문: 롤백 시 16에서 커밋된 쓰기를 잃어도 되는가? 안 되면 논리 복제 기반 업그레이드로 바꿔야 한다.
- 질문: `repo1-cipher-pass`와 S3 자격 증명은 어디에 보관하고 누가 읽을 수 있는가?
