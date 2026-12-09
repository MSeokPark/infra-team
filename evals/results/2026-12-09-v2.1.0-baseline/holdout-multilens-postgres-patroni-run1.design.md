# 주문 DB PostgreSQL HA 설계 — 개정판 (design-revised)

- 원안: `pg-ha-design.md` / 상태: 개정안, 재리뷰 요청 / 대상: 주문 DB (PostgreSQL 15 → 16)
- 범위: VM 기반 3-존 HA, 백업/PITR, 연결 풀링, 보안, 메이저 업그레이드, 네트워크
- 원안 대비 변경점은 각 절 끝의 **변경** 항목에 적었고, 전체 목록은 부록 A에 있다.

## 0. 가정 및 확인 필요 사항

| 항목 | 값 | 비고 |
|------|----|------|
| `DB_SUBNET` | 10.20.1.0/24 | 원안과 같음 (pg-a/b/c) |
| `POOLER_SUBNET` | 10.20.2.0/24 | **확인 필요.** 원안의 앱 pg_hba 대역이다. 모든 연결이 PgBouncer→HAProxy(TCP)를 거치므로 PostgreSQL에서 보이는 출발지는 PgBouncer VM이다. 이 대역이 앱 서브넷이라면 원안 규칙은 잘못된 것이다. |
| `APP_SUBNET` | (팀에서 정의) | 앱 → PgBouncer LB만 허용 |
| `ETCD_SUBNET` | (팀에서 정의) | etcd-a/b/c |
| `MON_SUBNET`, `BASTION` | (팀에서 정의) | 모니터링 수집, 관리 접속 |
| 계획 정비 | 월 가용성 99.95%(약 21.6분/월) 계산에서 사전 공지한 정비 창은 제외 | 업그레이드 다운타임(≤15분)이 오류 예산을 거의 다 쓰지 않게 하기 위함. SLO 문서에 명시 |

## 1. 요구사항 (원안 유지, 해석 명확화)

| ID | 구분 | 요구사항 |
|----|------|----------|
| R1 | 가용성 | 단일 존(AZ) 장애 시 자동 failover, 월 가용성 99.95%(계획 정비 제외) |
| R2 | 복구 | 단일 존 장애 시 RPO 0 / RTO ≤ 60초(앱이 다시 쓰기 가능해질 때까지). 논리 손상 시 최근 7일 내 PITR (RPO ≤ 5분) |
| R3 | 보안 | 모든 네트워크 DB 연결(앱→PgBouncer, PgBouncer→PostgreSQL, 복제, 노드 간 관리)에 TLS 강제, 최소 권한 역할, 백업 암호화 |
| R4 | 변경/롤백 | 메이저 업그레이드 다운타임 ≤ 15분, 실패 시 **데이터 유실 없이** 30분 내 롤백 |
| R5 | 네트워크 | 기본 거부, 8절 표의 흐름만 허용 |

## 2. 토폴로지

- DB VM 3대: pg-a(zone-a), pg-b(zone-b), pg-c(zone-c). 각 노드에 Patroni 3.x + PostgreSQL 15 + pgBackRest(TLS 서버 모드).
- DCS: etcd 3대(etcd-a/b/c, 존마다 1대, v3 API, 3.5.x). 한 존을 잃어도 2/3 쿼럼이 유지된다. 클라이언트·피어 통신 모두 mTLS.
- 각 DB 노드는 **watchdog**(`/dev/watchdog`, softdog 또는 하이퍼바이저 제공 장치)를 쓴다.
- PgBouncer VM **3대(zone-a/b/c)**. 각 VM의 로컬 HAProxy가 Patroni REST `GET /primary`(TLS)로 리더를 찾아 5432로 전달한다.
- 앱은 **존 이중화된 내부 L4 LB**(TCP 6432, 헬스체크 6432)로 PgBouncer 3대에 접속한다. 앱이 특정 PgBouncer VM 주소를 직접 쓰지 않는다.
- 모든 앱·배치 연결은 PgBouncer(6432)를 거친다. 앱 서브넷에서 5432로는 연결할 수 없다.

**변경**: PgBouncer 2대→3대(zone-c 추가), 앱 진입점 LB 명시, watchdog 추가, etcd 피어 TLS 명시.

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 |
|------|----|
| DCS | `etcd3`, 클라이언트 인증서 TLS (`cacert`, `cert`, `key`) |
| Patroni DCS 타이밍 | `ttl: 30`, `loop_wait: 5`, `retry_timeout: 10` (불변식 `loop_wait + 2×retry_timeout ≤ ttl` → 25 ≤ 30) |
| watchdog | `watchdog.mode: required`, `safety_margin: 5` |
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: false`, `synchronous_node_count: 1`, `synchronous_commit: on` |
| failover 후보 | 동기 모드에서는 sync standby만 승격된다. 각 노드 `nofailover: false` |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums`, `authentication.rewind`에 전용 rewind 역할(Patroni가 최소 권한 함수 GRANT 생성) |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` |
| 연결 | `max_connections: 300`, `superuser_reserved_connections: 5` (산정 근거는 4절) |
| TCP | `tcp_keepalives_idle: 10`, `tcp_keepalives_interval: 5`, `tcp_keepalives_count: 3` |
| REST API | `restapi.certfile/keyfile/cafile`, `verify_client: optional`, 위험 엔드포인트(POST/PATCH/DELETE)는 `restapi.authentication` 필요, `allowlist`는 `DB_SUBNET` + `BASTION` |

### 3.1 RPO 0의 조건

- `synchronous_commit = on`이고 Patroni가 **sync standby로 등록된 노드만** 승격하므로, 단일 노드·단일 존 장애에서 커밋을 확인받은 트랜잭션은 잃지 않는다.
- `synchronous_mode_strict: false`이므로 **standby 두 대를 모두 쓸 수 없는 상태**(이중 장애, 정비 중 장애)에서는 비동기로 내려가고, 그 상태에서 primary까지 잃으면 RPO 0이 아니다. 이것은 R1/R2 범위(단일 존 장애) 밖으로 보고 가용성을 우선한다. 대신 다음을 둔다.
  - 알람: `synchronous_standby_names`가 비거나 `pg_stat_replication`에 `sync` 상태가 0개면 즉시 P1.
  - 정비 절차: standby 한 대를 내릴 때 나머지 한 대가 sync인지 확인한 뒤 진행.
- `synchronous_commit`은 세션에서 바꿀 수 있다. 앱 코드·ORM 설정에서 `off/local`을 쓰지 않도록 규칙으로 정하고, `ALTER ROLE app_rw SET synchronous_commit = on`을 설정하며, 감사 로그에서 `SET synchronous_commit` 사용을 탐지한다.

### 3.2 RTO 예산 (단일 존 장애, 최악 경우)

| 단계 | 시간 | 근거 |
|------|------|------|
| 리더 키 만료 | ≤ 30초 | `ttl: 30` (리더가 마지막 갱신 직후 죽은 경우) |
| standby가 만료 감지·리더 획득 | ≤ 5초 | `loop_wait: 5` |
| 승격(promote) | ~2–5초 | 체크포인트 없는 fast promote |
| HAProxy가 새 primary 감지 | ≤ 4초 | `inter 2s rise 1`, 구 primary는 `fall 2` + `on-marked-down shutdown-sessions` |
| PgBouncer 새 서버 연결 | ~1–3초 | `server_connect_timeout = 3`, 대기 중인 클라이언트는 `query_wait_timeout` 안에서 재시도 |
| **합계** | **약 45–50초** | 60초 목표 대비 여유 약 10초 |

- 존 전체가 사라지면 구 primary 쪽 TCP 연결이 RST 없이 멈춘다. 이 연결이 OS 기본 타임아웃(수 분~15분)까지 남지 않도록 HAProxy `shutdown-sessions`, PgBouncer `tcp_keepalive`/`server_check_delay`, PostgreSQL TCP keepalive를 모두 설정한다(4절).
- RTO는 **분기마다 존 단위 장애 훈련**(zone-a 네트워크 차단)으로 측정하고, 측정값이 55초를 넘으면 설계를 재검토한다.

**변경**: Patroni 타이밍 불변식 위반 수정(원안 10 + 2×10 = 30 > ttl 20으로 split-brain 위험), watchdog 필수, rewind 역할·REST 인증·keepalive 추가, RPO 0 조건 명시, RTO 예산과 검증 방법 추가.

## 4. 연결 풀링 (PgBouncer 1.23, VM 3대)

### 4.1 풀 구성

| PgBouncer DB 별칭 | 대상 | 풀 모드 | 사용자 | `pool_size` (VM당) |
|-------------------|------|---------|--------|-------------------|
| `orders` | 127.0.0.1:5000 (로컬 HAProxy → primary) | `transaction` | app_rw | 50 |
| `orders` | 〃 | `transaction` | app_ro | 20 |
| `orders_batch` | 〃 | **`session`** | app_batch | 5 |

| 항목 | 값 |
|------|----|
| 클라이언트 | `max_client_conn = 5000` (VM당. 한 존 장애 시 남은 2대가 전체 클라이언트를 받을 수 있도록 앱 전체 연결 수 ≤ 2 × 5000으로 제한) |
| 서버 연결 상한 | `max_db_connections`: `orders = 70`, `orders_batch = 5` → VM당 75, 3대 합계 225 |
| PostgreSQL 예산 | 225(PgBouncer) + 30(Patroni·모니터링·pgBackRest·관리) + 5(superuser 예약) + 여유 40 = **`max_connections = 300`** |
| 장애 시 용량 | 한 존 장애 시 서버 연결이 150(2/3)으로 줄어든다. 피크 부하에서 150으로 충분한지 부하 테스트로 확인한다. 부족하면 VM당 상한을 올리고 `max_connections`도 함께 다시 계산한다. |
| 타임아웃/헬스 | `server_connect_timeout = 3`, `server_login_retry = 1`, `query_wait_timeout = 30`, `server_check_delay = 10`, `server_lifetime = 3600`, `tcp_keepalive = 1`, `tcp_keepidle = 10`, `tcp_keepintvl = 5`, `tcp_keepcnt = 3` |
| prepared statement | `max_prepared_statements = 200` (transaction 모드에서 프로토콜 수준 prepared statement 지원) |
| 클라이언트 TLS | `client_tls_sslmode = require`, 서버 인증서는 사내 CA. 앱 쪽 libpq는 `sslmode=verify-full` |
| 서버 TLS | `server_tls_sslmode = verify-ca`, `server_tls_ca_file` = 사내 CA (HAProxy 경유라 호스트명이 127.0.0.1이 되므로 verify-full 대신 verify-ca. verify-full이 필요하면 DB 인증서 SAN에 공통 이름을 넣고 그 이름을 127.0.0.1로 해석) |
| 인증 | `auth_type = scram-sha-256`, `auth_user = pgbouncer_auth`, `auth_query = SELECT usename, passwd FROM pgbouncer.get_auth($1)` |

### 4.2 auth_query 함수 보안

```sql
CREATE ROLE pgbouncer_auth LOGIN;                    -- 비밀번호는 시크릿 매니저
CREATE SCHEMA pgbouncer AUTHORIZATION postgres;
REVOKE ALL ON SCHEMA pgbouncer FROM PUBLIC;
GRANT USAGE ON SCHEMA pgbouncer TO pgbouncer_auth;

CREATE FUNCTION pgbouncer.get_auth(p_usename text)
RETURNS TABLE(usename name, passwd text)
LANGUAGE sql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
  SELECT usename, passwd FROM pg_catalog.pg_shadow
  WHERE usename = p_usename
    AND usename IN ('app_rw', 'app_ro', 'app_batch');   -- 슈퍼유저·관리 역할 해시는 절대 반환하지 않음
$$;
REVOKE ALL ON FUNCTION pgbouncer.get_auth(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pgbouncer.get_auth(text) TO pgbouncer_auth;
```

- 함수는 PgBouncer가 접속하는 모든 DB(`orders`)에 만든다.

### 4.3 배치 중복 실행 방지

원안은 transaction 풀에서 세션 수준 `pg_advisory_lock(42)`를 썼다. 트랜잭션마다 다른 서버 연결이 배정될 수 있어 다음 문제가 생긴다: 락이 아무 서버 연결에 남아 해제되지 않거나(이후 배치가 계속 대기), unlock이 다른 연결에서 실행돼 실패하거나, 락을 가진 서버 연결을 다른 클라이언트가 이어받아 상호 배제가 깨진다.

개정:

- 배치는 `app_batch` 역할로 **session 모드 별칭 `orders_batch`** 에 접속한다. 락을 잡은 세션과 작업 트랜잭션이 같은 서버 연결에서 실행된다.
- 스케줄러는 작업 시작 시 `SELECT pg_try_advisory_lock(42)`가 true일 때만 진행한다.
- failover나 연결 끊김으로 세션이 사라지면 락도 사라진다. 스케줄러는 **연결 끊김을 락 상실로 처리**해 즉시 작업을 중단하고, 각 단계는 멱등하게 작성한다(재실행해도 결과가 같게).
- 장기적으로는 락 테이블(`job_lease(job_id, owner, expires_at)`) 기반 리스 방식으로 바꾸는 것을 권장한다. 풀 모드나 failover와 무관하게 동작한다.

**변경**: 배치용 session 풀 분리, 연결 산정 근거, PgBouncer 3대 기준 용량, 서버 측 TLS·keepalive·타임아웃, auth_query 함수 보안.

## 5. 보안

### 5.1 pg_hba (위에서부터 첫 일치 적용)

```
# TYPE    DATABASE         USER                       ADDRESS          METHOD
local     all              postgres                                    peer
hostssl   replication      replicator                 10.20.1.0/24     scram-sha-256
hostssl   postgres         rewind                     10.20.1.0/24     scram-sha-256
hostssl   orders           app_rw,app_ro,app_batch    10.20.2.0/24     scram-sha-256
hostssl   orders           pgbouncer_auth             10.20.2.0/24     scram-sha-256
hostssl   postgres,orders  monitor                    <MON_SUBNET>     scram-sha-256
host      all              all                        0.0.0.0/0        reject
host      all              all                        ::/0             reject
```

- 앱 규칙을 `host` → **`hostssl`** 로 바꿨다. 원안의 `host`는 TLS 없는 연결도 받아들이므로 R3/C02를 만족하지 못했다.
- 마지막 `reject` 규칙으로, 위에서 일치하지 않는 TCP 연결(평문 포함)은 모두 거부한다.
- `rewind`(pg_rewind), `pgbouncer_auth`(auth_query), `monitor`(exporter) 접속 경로를 추가했다. 원안에는 이 경로가 없어 failover 뒤 pg_rewind가 실패하고 PgBouncer 인증이 동작하지 않았다.
- `DATABASE`를 `all` 대신 `orders`로 좁혔다.

### 5.2 TLS

| 구간 | 설정 |
|------|------|
| PostgreSQL 서버 | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서(SAN: 노드 FQDN) |
| 복제 | Patroni `postgresql.authentication.replication.sslmode: verify-full`, `sslrootcert` |
| pg_rewind | `authentication.rewind.sslmode: verify-full` |
| PgBouncer | 4.1절 (`client_tls_sslmode = require`, `server_tls_sslmode = verify-ca`) |
| Patroni REST / HAProxy 헬스체크 | HTTPS, HAProxy `check-ssl verify required ca-file` |
| etcd | 클라이언트·피어 mTLS (`--client-cert-auth`, `--peer-client-cert-auth`) |
| pgBackRest 노드 간 | TLS 서버 모드(`tls-server-*`, 클라이언트 인증서 CN 허용 목록) |
| 인증서 수명 | 만료 30일 전 알람, 교체는 `patronictl reload`로 무중단 |

### 5.3 역할

| 역할 | 권한 |
|------|------|
| app_rw | `orders` 스키마 DML. 객체 소유 없음 |
| app_ro | `orders` 스키마 SELECT |
| app_batch | 배치에 필요한 DML만 |
| app_owner | NOLOGIN, 스키마·객체 소유. 마이그레이션 시 `SET ROLE`로만 사용 |
| replicator | REPLICATION |
| rewind | Patroni가 생성하는 pg_rewind용 최소 권한 역할 |
| pgbouncer_auth | `pgbouncer.get_auth()` EXECUTE만 |
| monitor | `pg_monitor` |

- 앱·배치 역할은 SUPERUSER/CREATEROLE/CREATEDB/REPLICATION 없음. 모든 비밀번호는 시크릿 매니저에서 주입하고 Git에 두지 않는다.

**변경**: `hostssl` 강제, 기본 거부 규칙, 누락된 접속 경로(rewind·auth·monitor) 추가, 모든 구간 TLS 표, 역할 분리.

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`(타 리전 복제), **버킷 버전 관리 + Object Lock(compliance, 보존 기간 ≥ 15일)**, VPC 엔드포인트 경유 |
| 암호화 | `repo1-cipher-type=aes-256-cbc`, `repo1-cipher-pass`는 시크릿 매니저 보관(분실 시 복구 불가하므로 별도 금고에 이중 보관) + S3 SSE-KMS |
| 노드 구성 | 각 pg 노드 `pg1/pg2/pg3-host`, 노드 간 pgBackRest TLS 서버(8432) |
| 실행 위치 | 모든 노드에 같은 스케줄을 두고, 로컬 Patroni `GET /primary`가 200인 노드에서만 실행(리더를 따라감) |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full-type=time`, `repo1-retention-full=14` (최소 7일 PITR을 항상 보장하고, full 실패 1회까지 견딤) |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y`, `archive-push-queue-max=50GB`(디스크 보호) |
| failover 후 | Patroni `on_role_change` 콜백에서 새 primary가 `pgbackrest check` 후 `backup --type=incr` 실행 |
| 모니터링 | 아카이브 지연(`pg_stat_archiver` 마지막 성공 시각) > 2분이면 알람(PITR RPO ≤ 5분 보호), `archive_failed` 증가 알람, `pgbackrest info`로 WAL 연속성 매일 확인 |
| 복구 훈련 | 매월 별도 VM에 임의 시점 PITR 복구, 소요 시간 기록(PITR RTO 기준선) |

- 알려진 한계: 구 primary의 비동기 아카이브 큐에 있던 WAL은 존 장애 때 사라질 수 있다. 이 경우 failover 직전 최대 약 `archive_timeout`(60초) + 큐 지연 구간으로는 PITR을 할 수 없다. failover 직후 incr 백업으로 이후 시점은 복구할 수 있다. 이 구간은 R2의 PITR RPO(5분) 안에 든다.

**변경**: 개수 기반 보존 → 시간 기반 14일, 삭제·랜섬웨어 대비 Object Lock, 암호 키 관리, 리더 추적 실행과 노드 간 TLS 연결, 아카이브 지연 알람, 복구 훈련.

## 7. 메이저 업그레이드 (15 → 16): 논리 복제 블루/그린

원안의 `pg_upgrade --link` 방식은 **새 클러스터를 한 번 기동하면 구 데이터 디렉터리를 안전하게 다시 쓸 수 없다**(하드링크로 같은 데이터 파일을 공유함). 그래서 C03(구 클러스터 재기동 롤백)이 성립하지 않는다. standby를 basebackup으로 다시 만드는 동안 HA와 RPO 0도 사라지고, pgBackRest `stanza-upgrade` 단계가 없어 업그레이드 직후 WAL 아카이브가 실패한다.

개정안은 새 16 클러스터를 따로 만들어 논리 복제로 동기화한 뒤 전환하고, 역방향 논리 복제로 롤백 경로를 유지한다.

### 7.1 준비 (서비스 영향 없음)

1. 임시 VM 3대 pg16-a/b/c(존별 1대)에 Patroni + PG16으로 새 클러스터 `orders16` 구성(3절 설정과 같음, Patroni scope 분리). pgBackRest 새 stanza `main16` 생성.
2. 사전 점검: 모든 테이블에 PK 또는 `REPLICA IDENTITY` 있음, large object 미사용, 확장 16 호환 버전 확인, DDL 동결 기간 공지(논리 복제는 DDL을 복제하지 않음).
3. 15 클러스터에 `wal_level: logical` 적용(Patroni 롤링 재시작. standby 먼저, primary는 switchover 후). 논리 슬롯은 Patroni `slots`에 permanent logical slot으로 등록해 15 쪽 failover 뒤에도 슬롯이 유지되게 한다.
4. 스키마 복사: `pg_dump --schema-only` → 16에 적용. `PUBLICATION orders_pub FOR ALL TABLES`(15), `SUBSCRIPTION`(16, `copy_data = true`).
5. 초기 복사 완료 후 지연이 수 초 이내로 유지되는지 확인. 16 쪽 `vacuumdb --analyze-only`, 데이터 정합성 검증(테이블별 행 수 + 핵심 테이블 체크섬 샘플).
6. 16 클러스터 full 백업. 리허설 환경에서 7.2–7.3 전체를 최소 1회 실행해 소요 시간 측정.

### 7.2 전환 (목표 다운타임 ≤ 5분, 상한 15분)

1. PgBouncer 3대에서 `PAUSE orders; PAUSE orders_batch;` (진행 중 트랜잭션 완료 대기, 신규 쿼리는 대기열에 보관).
2. 15 쪽 쓰기 차단 확인 후 복제 지연 0 확인(16 `pg_stat_subscription`의 `latest_end_lsn` = 15의 `pg_current_wal_lsn()`).
3. 시퀀스 값 동기화(논리 복제는 시퀀스를 복제하지 않음): 15의 `last_value` + 여유분으로 16에 `setval`.
4. **롤백 경로 생성**: 16에 `PUBLICATION orders_pub_rev`, 15에 `SUBSCRIPTION ... WITH (copy_data = false)`. 16의 정방향 구독은 비활성화.
5. HAProxy 백엔드를 pg16-a/b/c로 바꾸고 reload.
6. `RESUME`. 스모크 테스트(주문 생성/조회), 오류율·지연 확인.

### 7.3 롤백 (결정 후 ≤ 30분, 데이터 유실 없음)

- 판단 기준: 전환 후 관찰 기간(예: 24–72시간) 안에 오류율·지연이 기준을 넘거나 기능 결함이 확인되면 롤백.
- 절차: PgBouncer `PAUSE` → 역방향 복제 지연 0 확인 → 시퀀스 16→15 동기화 → HAProxy 백엔드를 pg-a/b/c로 되돌림 → `RESUME`. 7.2와 같은 형태라 10분 안팎이 목표이며, 리허설에서 시간을 측정한다.
- 관찰 기간이 끝나면 역방향 구독 제거 → 15 클러스터 최종 백업 후 폐기 → 필요하면 VM 이름·존 배치 정리.

### 7.4 대안과 기각 사유

- `pg_upgrade --link` + PG15 standby 1대 보존: 다운타임은 짧지만, 쓰기를 연 뒤 롤백하면 그 사이 데이터를 잃는다. 주문 DB에서는 받아들일 수 없어 기각했다. 논리 복제 사전 점검(PK 없는 대형 테이블 등)에서 막히면 이 방식을 다시 검토하고, 이때 R4를 "쓰기 개방 전까지만 무손실 롤백"으로 바꾸는 승인을 받는다. 이 경로를 택하면 standby는 공식 문서의 rsync 하드링크 절차로 업그레이드하고, `pgbackrest stanza-upgrade`와 `vacuumdb --analyze-in-stages`를 절차에 넣는다.

**변경**: 업그레이드 방식 전면 교체, 데이터 유실 없는 롤백 경로, 시퀀스·DDL·통계·백업 stanza 처리, 리허설 의무화.

## 8. 네트워크 (기본 거부, 아래만 허용)

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | `APP_SUBNET` → PgBouncer 내부 LB → PgBouncer VM | TCP 6432 |
| LB 헬스체크 | LB → PgBouncer VM | TCP 6432 |
| 풀러 → DB | PgBouncer VM(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | PgBouncer VM(HAProxy) → pg-a/b/c Patroni REST | TCP 8008 (HTTPS) |
| 복제 / pg_rewind | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | pg-a/b/c(Patroni) → etcd | TCP 2379 |
| **etcd 피어** | etcd ↔ etcd | **TCP 2380** (원안의 2379는 오류. 피어 포트가 막혀 클러스터가 구성되지 않음) |
| pgBackRest 노드 간 | pg ↔ pg | TCP 8432 |
| 백업 | pg-a/b/c → 오브젝트 스토리지(VPC 엔드포인트) | TCP 443 |
| 모니터링 | `MON_SUBNET` → pg(postgres_exporter 9187, Patroni 8008 `/metrics`), PgBouncer(exporter 9127), etcd(2379 `/metrics`) | TCP 지정 포트 |
| 관리 | `BASTION` → 전 VM | TCP 22 |
| 기반 서비스 | 전 VM → 사내 NTP/DNS | UDP 123, UDP/TCP 53 |
| 업그레이드 기간 한정 | pg-a/b/c ↔ pg16-a/b/c (논리 복제), PgBouncer → pg16-a/b/c | TCP 5432, 8008 |

- 시간 동기화(NTP)는 etcd 리스·Patroni 판단·TLS 검증에 필수라 명시했다.

**변경**: etcd 피어 포트 수정, LB·pgBackRest·모니터링·관리·NTP/DNS·업그레이드용 흐름 추가.

## 9. 주장 (개정)

- C01: **단일 존 장애**에서, sync standby가 정상이고 `synchronous_commit = on`이면 RPO 0이다. RTO는 설계상 약 45–50초이고 분기별 존 장애 훈련으로 ≤ 60초를 검증한다. 이중 장애(standby 2대 동시 불가) 상황에서는 RPO 0을 보장하지 않으며 알람으로 탐지한다.
- C02: 모든 네트워크 DB 연결은 `hostssl` + 기본 거부 pg_hba, PgBouncer 클라이언트/서버 TLS, 복제·rewind `verify-full`로 TLS가 강제된다. 로컬 유닉스 소켓(`postgres` peer)만 예외다.
- C03: 메이저 업그레이드는 논리 복제 블루/그린으로 수행하며, 전환 후 관찰 기간 동안 역방향 복제로 **데이터 유실 없이 30분 내** 15로 되돌릴 수 있다. 리허설에서 전환·롤백 시간을 측정해 증빙한다.

## 10. 검증 계획 (운영 투입 전 필수)

| 항목 | 방법 | 합격 기준 |
|------|------|-----------|
| 존 장애 failover | zone-a(primary 존) 네트워크 차단 | 앱 쓰기 재개 ≤ 60초, 커밋 확인된 트랜잭션 유실 0 |
| split-brain | primary를 etcd에서만 격리 | primary가 `ttl` 안에 강등, 동시에 두 primary 없음 |
| standby 존 장애 | sync standby 존 차단 | 다른 standby로 sync 전환, 쓰기 지연만 잠시 증가 |
| TLS 강제 | `sslmode=disable`로 5432·6432 접속 시도 | 모두 거부 |
| 배치 락 | 배치 2개 동시 실행 + 실행 중 failover | 동시 실행 없음, failover 시 작업 중단 후 재실행 정상 |
| PITR | 임의 시점(7일 전 포함) 복구 | 성공, 소요 시간 기록 |
| 업그레이드 | 운영 복제본으로 7.2 전환·7.3 롤백 리허설 | 다운타임 ≤ 15분, 롤백 ≤ 30분, 데이터 일치 |

## 부록 A. 원안 대비 변경 요약

| # | 원안 | 개정 |
|---|------|------|
| 1 | `pg_upgrade --link` 후 구 디렉터리 재기동 롤백 | 논리 복제 블루/그린 + 역방향 복제 롤백, stanza 처리 |
| 2 | 앱 pg_hba `host` (평문 허용) | `hostssl` + 기본 거부, PgBouncer 서버 TLS |
| 3 | `ttl 20 / loop_wait 10 / retry_timeout 10`, watchdog 없음 | `30 / 5 / 10`, watchdog required |
| 4 | transaction 풀에서 세션 advisory lock | 배치 전용 session 풀 + 연결 끊김을 락 상실로 처리 |
| 5 | etcd 피어 2379 | 2380 |
| 6 | PgBouncer 2대, 진입점 미정, 끊긴 연결 처리 없음 | 3대 + 내부 LB, HAProxy `shutdown-sessions`, keepalive |
| 7 | rewind·auth_user 접속 경로 없음 | pg_hba·역할 추가 |
| 8 | `retention-full=2`(경계값), 복구 훈련 없음 | 시간 기반 14일, Object Lock, 아카이브 지연 알람, 월간 복구 훈련 |
| 9 | 연결 수 근거 없음 | 산정표, `max_connections = 300` |
| 10 | Patroni REST 무인증 | TLS + 위험 엔드포인트 인증 + allowlist |
