# 주문 DB PostgreSQL HA 설계 — 개정판 (pg-ha-design rev.2)

- 작성: 데이터플랫폼팀 / 상태: 재리뷰 요청 / 대상: 주문 DB (PostgreSQL 15 → 16)
- 범위: VM 기반 3-존 HA, 백업/PITR, 연결 풀링, 보안, 메이저 업그레이드, 네트워크
- 원본(pg-ha-design.md) 대비 변경 사항은 마지막 절 "변경 이력"에 리뷰 지적 번호와 함께 정리했다.
- `<...>` 표기는 구축 전에 채워야 하는 값이다.

## 1. 요구사항

| ID | 구분 | 요구사항 |
|----|------|----------|
| R1 | 가용성 | 단일 존(AZ) 장애 시 자동 failover, 월 가용성 99.95% (월 21.9분 이내 중단) |
| R2 | 복구 | 존 장애 시 RPO 0 / RTO ≤ 60초, 논리 손상 시 최근 7일 내 PITR (RPO ≤ 5분) |
| R3 | 보안 | 모든 DB 연결 TLS 강제, 최소 권한 역할, 백업 암호화 |
| R4 | 변경/롤백 | 메이저 업그레이드 다운타임 ≤ 15분, 실패 시 30분 내 롤백 (롤백 범위는 7.4 참고) |
| R5 | 네트워크 | 기본 거부, 8절 표의 포트만 허용 |

## 2. 토폴로지

| 구성요소 | 배치 | 비고 |
|----------|------|------|
| DB | pg-a(zone-a), pg-b(zone-b), pg-c(zone-c), DB 서브넷 10.20.1.0/24 | Patroni 3.x + PostgreSQL 15, 하드웨어 watchdog(softdog) |
| DCS | etcd-a/b/c (존마다 1대, v3 API, SSD) | 존 하나를 잃어도 2/3 쿼럼 유지. 클라이언트·피어 모두 mTLS |
| 풀러 | pgb-a/b/c (존마다 1대), 풀러 서브넷 `<10.20.3.0/24>` | 각 VM에 PgBouncer + 로컬 HAProxy |
| 앱 진입점 | 내부 L4 로드밸런서 `pgb.orders.internal:6432` (멀티 존, 헬스체크 6432) | LB를 쓸 수 없으면 앱 연결 문자열에 `host=pgb-a,pgb-b,pgb-c` 다중 호스트 지정 |
| 백업 | 백업 전용 VM pgbr(zone-c), S3 버킷 | 백업 실행만 담당. WAL 아카이브는 DB 노드에서 S3로 직접 보낸다 |

- 모든 앱·배치 연결은 PgBouncer(6432)를 거친다. 앱 서브넷에서 DB 5432로 직접 붙을 수 없다(8절, 5절 pg_hba).
- 풀러를 존마다 1대씩 둔다. 2대(zone-a/b)만 두면 zone-a 장애 시 풀러가 1대만 남아 전체 부하를 받고, LB나 다중 호스트 설정이 없으면 클라이언트 절반이 끊긴다.
- HAProxy(각 pgb VM, `127.0.0.1:5000`)가 Patroni REST `GET /primary`로 리더를 찾아 5432로 전달한다.

```
haproxy (각 pgb VM)
  listen primary
    bind 127.0.0.1:5000
    mode tcp
    option httpchk GET /primary
    http-check expect status 200
    default-server inter 2s fall 2 rise 2 on-marked-down shutdown-sessions check-ssl verify required ca-file /etc/pki/internal-ca.pem
    server pg-a pg-a:5432 check port 8008
    server pg-b pg-b:5432 check port 8008
    server pg-c pg-c:5432 check port 8008
```

`on-marked-down shutdown-sessions`가 있어야 강등된 구 primary로 연결이 남지 않는다.

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 | 이유 |
|------|----|------|
| DCS | `etcd3`, 클라이언트 인증서 mTLS | |
| DCS 타이밍 | `ttl: 30`, `loop_wait: 10`, `retry_timeout: 10` | `loop_wait + 2 × retry_timeout ≤ ttl`을 지켜야 etcd가 잠깐 느려질 때 primary가 불필요하게 강등되지 않는다 (원안 10 + 20 = 30 > 20) |
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: true`, `synchronous_node_count: 1`, `synchronous_commit: on` | strict가 꺼져 있으면 동기 standby가 없을 때 비동기로 내려가 RPO 0이 깨진다 |
| Watchdog | `watchdog.mode: required`, `device: /dev/watchdog`, `safety_margin: 5` | Patroni가 멈추거나 DCS와 끊긴 구 primary를 강제로 재부팅해 split-brain을 막는다 |
| Failsafe | `failsafe_mode: true` | etcd 전체 장애 시 모든 멤버와 통신되는 primary는 쓰기를 유지 |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums`, rewind 전용 역할 `rewind_user`(5절) | pg_rewind는 새 primary에 TCP로 접속하므로 원격 pg_hba 항목이 필요하다 |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` | |
| 연결 수 | `max_connections: 200`, `superuser_reserved_connections: 5` | 4.2 용량 계산 참고 |
| REST API | `restapi.certfile/keyfile` (HTTPS), `restapi.authentication`(변경성 엔드포인트), `verify_client: optional` | |
| pg_hba | Patroni `postgresql.pg_hba`로 관리 (5절 내용) | 노드별로 손으로 고치지 않는다 |

### 3.1 RTO 예산 (primary 존 전체 장애 기준, 최악)

| 단계 | 시간 |
|------|------|
| 리더 키 만료 (ttl) | ≤ 30초 |
| 동기 standby가 다음 루프에서 감지하고 승격 | ≤ 10초 + 승격 2~3초 |
| HAProxy가 새 primary를 up으로 판정 (inter 2s × rise 2) | ≤ 4초 |
| PgBouncer 서버 재연결 (`server_login_retry = 1`) | ≤ 2초 |
| **합계** | **약 50초 (목표 60초)** |

- 동기 standby만 승격 후보이므로 primary 존 장애 시 커밋된 트랜잭션은 잃지 않는다(RPO 0).
- 남은 2노드 중 한 노드가 동기 standby가 되므로 존 하나가 죽어도 쓰기는 계속된다. 두 standby가 모두 없으면 strict 모드에서는 쓰기가 멈춘다. RPO 0을 지키려고 의도한 동작이며 장애 대응 런북에 적어 둔다.
- 끊긴 트랜잭션은 앱이 재시도해야 한다. 주문 쓰기는 멱등 키를 써서 재시도해도 중복 주문이 생기지 않아야 한다.
- 위 수치는 계산값이다. 운영 전에 존 격리(네트워크 차단, VM 강제 종료) 장애 주입 시험으로 RTO를 실측하고 결과를 이 절에 기록한다.

## 4. 연결 풀링 (PgBouncer 1.23)

### 4.1 설정

| 항목 | 값 |
|------|----|
| 기본 풀 모드 | `pool_mode = transaction` |
| 배치 전용 DB 별칭 | `orders_batch = host=pg-orders.db.internal port=5000 dbname=orders pool_mode=session pool_size=5` |
| 앱 DB | `orders = host=pg-orders.db.internal port=5000 dbname=orders` |
| 클라이언트 TLS | `client_tls_sslmode = require`, 사내 CA 서명 인증서 |
| 서버 TLS | `server_tls_sslmode = verify-full`, `server_tls_ca_file = /etc/pki/internal-ca.pem` |
| 서버 호스트명 | `pg-orders.db.internal`은 각 pgb VM의 `/etc/hosts`에서 127.0.0.1(HAProxy)로 해석. 모든 DB 노드 인증서 SAN에 이 이름을 넣는다 |
| 인증 | `auth_user = pgbouncer_auth`, `auth_dbname = orders`, `auth_query = SELECT * FROM pgbouncer.get_auth($1)` |
| Prepared statement | `max_prepared_statements = 200` (transaction 모드에서 드라이버의 프로토콜 수준 prepared statement 지원) |
| 장애 전환 | `server_login_retry = 1`, `server_connect_timeout = 3`, `server_check_delay = 10` |

`pgbouncer.get_auth()` 보안 처리:

```sql
CREATE FUNCTION pgbouncer.get_auth(p_usename text)
RETURNS TABLE(usename name, passwd text)
LANGUAGE sql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
  SELECT usename, passwd FROM pg_catalog.pg_shadow
  WHERE usename = p_usename AND NOT usesuper;
$$;
REVOKE ALL ON FUNCTION pgbouncer.get_auth(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pgbouncer.get_auth(text) TO pgbouncer_auth;
```

### 4.2 용량

| 풀 (pgb VM 1대당) | 서버 연결 |
|-------------------|-----------|
| app_rw @ orders | 30 |
| app_ro @ orders | 15 |
| batch @ orders_batch (session) | 5 |
| 1대당 상한 `max_db_connections` | 50 |

- 3대 × 50 = 150. 여기에 superuser 예약 5와 Patroni·모니터링·pgBackRest·auth_query 연결 약 15를 더해도 `max_connections = 200` 안에 들어간다. 원안은 풀 크기 40 × 역할 수 × VM 수를 계산하지 않아, 역할이 하나만 늘어도 200을 넘을 수 있었다.
- 존 하나가 죽으면 서버 연결이 100개로 줄어든다. 운영 전 부하 시험에서 이 상태의 처리량을 확인한다.
- `max_client_conn = 3000` (VM당. 존 장애 시 남은 2대가 클라이언트 5000개를 받을 수 있는 값)

### 4.3 배치 중복 실행 방지

원안은 transaction 풀에서 세션 레벨 `pg_advisory_lock(42)`를 잡았다. 트랜잭션이 끝날 때마다 서버 연결이 풀로 돌아가므로 다음 두 가지 문제가 생긴다.

- 락이 다른 클라이언트가 쓰는 서버 연결에 남는다. unlock이 다른 서버 연결에서 실행되어 실패하고 락이 새어 나간다.
- 같은 서버 연결을 받은 다른 배치 인스턴스는 재진입 락이라 획득에 성공하므로, 중복 실행을 막지 못한다.

개정안:

1. 배치는 `orders_batch`(session 모드 풀)로만 접속해 연결 하나를 작업 내내 유지하고, `pg_try_advisory_lock(42)`로 획득을 시도한다. 실패하면 바로 종료한다.
2. 연결이 끊기면(failover 포함) 락도 사라진다. 배치는 연결 오류가 나면 바로 중단하고, 재실행해도 결과가 같도록(체크포인트 테이블 또는 처리 완료 마킹) 작성한다.
3. 배치 역할은 `batch`(app_rw와 같은 DML 권한, 별도 역할)로 분리해 풀과 감사 로그를 구분한다.

## 5. 보안

### 5.1 pg_hba (Patroni가 관리, 위에서부터 순서대로 평가)

```
# TYPE      DATABASE     USER             ADDRESS                 METHOD
local       all          postgres                                 peer
hostnossl   all          all              0.0.0.0/0               reject
hostssl     orders       app_rw,app_ro,batch,pgbouncer_auth  <pgb-a-ip>/32  scram-sha-256
hostssl     orders       app_rw,app_ro,batch,pgbouncer_auth  <pgb-b-ip>/32  scram-sha-256
hostssl     orders       app_rw,app_ro,batch,pgbouncer_auth  <pgb-c-ip>/32  scram-sha-256
hostssl     replication  replicator       10.20.1.0/24            scram-sha-256
hostssl     postgres     rewind_user      10.20.1.0/24            scram-sha-256
hostssl     all          monitor          <monitoring-ip>/32      scram-sha-256
hostssl     all          backup_user      <pgbr-ip>/32            scram-sha-256
host        all          all              0.0.0.0/0               reject
```

- 앱 역할은 PgBouncer VM IP에서만 접속할 수 있다. 원안의 `host ... 10.20.2.0/24`는 TLS 없는 접속을 허용했고(R3 위반), 실제 접속 주체인 PgBouncer가 아닌 앱 서브넷을 허용했다.
- `hostnossl ... reject`를 맨 앞에 둬서 TLS 없는 TCP 접속은 역할과 상관없이 거부한다.

### 5.2 TLS

| 구간 | 설정 |
|------|------|
| 앱 → PgBouncer | `client_tls_sslmode = require`, 앱 드라이버 `sslmode=verify-full` |
| PgBouncer → PostgreSQL | `server_tls_sslmode = verify-full` (HAProxy는 TCP 패스스루) |
| 복제 / rewind | Patroni `authentication.replication.sslmode: verify-full`, `authentication.rewind.sslmode: verify-full` |
| PostgreSQL 서버 | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서 (SAN: 노드 FQDN, `pg-orders.db.internal`) |
| Patroni REST, etcd | HTTPS / mTLS |
| 인증서 | 만료 30일 전 알림, 갱신 후 `pg_reload_conf()`·PgBouncer `RELOAD`로 무중단 교체 |

### 5.3 역할

| 역할 | 권한 |
|------|------|
| app_rw | 주문 스키마 DML |
| app_ro | 주문 스키마 SELECT |
| batch | 배치 대상 테이블 DML |
| replicator | REPLICATION |
| rewind_user | LOGIN, `pg_ls_dir`, `pg_stat_file`, `pg_read_binary_file(text)`, `pg_read_binary_file(text,bigint,bigint,boolean)` EXECUTE |
| pgbouncer_auth | `pgbouncer.get_auth` EXECUTE만 |
| monitor | `pg_monitor` |
| backup_user | pgBackRest용 (`pg_backup_start/stop`, `pg_switch_wal`, `pg_create_restore_point` EXECUTE, `pg_read_all_settings`) |

앱·배치 역할에는 SUPERUSER, CREATEROLE, CREATEDB, BYPASSRLS 권한을 주지 않는다. 비밀번호는 시크릿 매니저에 보관하고 분기마다 교체한다.

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`, VPC 엔드포인트 경유 |
| 타 리전 사본 | 버킷 교차 리전 복제 + 버전 관리 + Object Lock(Compliance, 14일) — 실수 삭제나 랜섬웨어로 지워지지 않게 |
| 암호화 | `repo1-cipher-type=aes-256-cbc`, `repo1-cipher-pass`는 시크릿 매니저에 보관하고 별도 계정에 에스크로. 키를 잃으면 백업 전체를 쓸 수 없다 |
| 실행 위치 | pgbr VM에서 `pg1-host=pg-a`, `pg2-host=pg-b`, `pg3-host=pg-c` (pgBackRest TLS 서버, 8432) |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full-type=time`, `repo1-retention-full=14` → 항상 14일 이상 PITR 가능 (원안의 개수 기준 2개는 full 직후 기준으로 7일 경계에 딱 걸린다) |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y`, `process-max=4` |
| PITR RPO | `archive_timeout = 60` → 정상 상태에서 약 1~2분 |

모니터링과 검증:

- 알림: `pg_stat_archiver` 기준 아카이브 실패 1건 이상 또는 마지막 성공 아카이브가 3분 넘게 지난 경우, `pg_wal` 디스크 사용률 70% 이상, 마지막 성공 백업이 26시간 넘게 지난 경우.
- 매일 `pgbackrest check`.
- 매월 복구 훈련: 별도 VM에 타 리전 사본에서 PITR 복구를 하고 소요 시간과 데이터 정합성을 기록한다. 이 기록이 있어야 R2의 PITR 요구사항을 충족했다고 본다.

## 7. 메이저 업그레이드 (15 → 16)

### 7.1 원칙

- `pg_upgrade --link`로 만든 새 클러스터를 한 번이라도 기동하면, 구 데이터 디렉터리는 데이터 파일을 공유하는 상태라 다시 기동하면 안 된다(PostgreSQL 공식 문서). 따라서 롤백 원본은 **손대지 않은 standby(pg-c)의 PG 15 데이터 디렉터리**로 한다.
- 다운타임과 롤백 시간은 운영 크기 스냅샷으로 만든 스테이징에서 리허설해 실측하고, 15분 또는 30분을 넘으면 일정을 다시 잡는다.

### 7.2 사전 작업 (D-7 ~ D-1)

1. 모든 노드에 PG 16 바이너리와 확장(16용 빌드) 설치. 16 initdb는 원본과 같은 locale·encoding에 `--data-checksums`.
2. primary에서 `pg_upgrade --check`, 확장 호환성과 `reg*` 타입 등 비호환 항목 확인.
3. 스테이징 리허설: 전체 절차, 측정한 다운타임, 롤백 소요 시간을 기록.
4. D-1: full 백업을 받고 `pgbackrest check` 성공 확인. 배치 중지 일정 공지.

### 7.3 작업 절차 (목표 다운타임 ≤ 15분)

1. 배치 중지. `patronictl pause`로 자동 failover를 끈다.
2. 모든 PgBouncer에서 `PAUSE orders; PAUSE orders_batch;` 실행 — 앱 연결은 유지된 채 쿼리가 대기한다(대기 시간이 앱 타임아웃보다 짧은지 리허설에서 확인).
3. primary에서 `CHECKPOINT` 후 standby의 replay LSN이 primary와 같은지 확인. pg-c → pg-b → pg-a 순서로 PostgreSQL을 정상 종료(`-m fast`)하고 Patroni 서비스를 중지.
4. 세 노드의 `pg_controldata` "Latest checkpoint location"이 같은지 확인. **pg-c의 `/pgdata/15`는 이후 어떤 작업도 하지 않는다(롤백 원본).**
5. pg-a에서 `pg_upgrade --link -b /usr/lib/postgresql/15/bin -B /usr/lib/postgresql/16/bin -d /pgdata/15 -D /pgdata/16`.
6. pg-b는 basebackup 대신 공식 문서의 rsync 방식으로 갱신(하드링크만 전송하므로 몇 분 안에 끝남). 새 primary를 기동하기 전에 실행:
   `rsync --archive --delete --hard-links --size-only --no-inc-recursive /pgdata/15 /pgdata/16 pg-b:/pgdata`
7. Patroni 설정을 16용(`bin_dir`, `data_dir`, 파라미터)으로 바꾸고 `patronictl remove`로 DCS 상태를 초기화한 뒤 pg-a → pg-b 순서로 Patroni를 기동. pg-b가 동기 standby가 됐는지 확인.
8. `pgbackrest --stanza=main stanza-upgrade` 실행. 이 단계를 빠뜨리면 archive-push가 실패해 WAL이 쌓이고 결국 디스크가 가득 찬다.
9. `vacuumdb --all --analyze-in-stages` 시작(16은 옵티마이저 통계를 옮겨오지 않는다). 관리자 계정으로 직접 스모크 테스트를 수행한다(핵심 읽기·쓰기 쿼리, 확장 버전, 복제 상태).
10. **게이트 G1**: 스모크 테스트 통과 → `RESUME`으로 트래픽 재개, `patronictl resume`. 실패 → 7.4 롤백 A.
11. 재개 직후 온라인 full 백업 시작(16 기준 새 PITR 시작점).
12. **게이트 G2** (재개 후 1시간 안정): pg-c를 PG 16 standby로 재구축(`pgbackrest restore --delta` 또는 basebackup). 재구축이 끝나기 전에는 2노드 구성이라, 존 장애가 나면 strict 모드에서 쓰기가 멈출 수 있다. 이 위험 구간을 짧게 유지한다.

### 7.4 롤백

| 구분 | 시점 | 방법 | 데이터 손실 | 목표 시간 |
|------|------|------|-------------|-----------|
| 롤백 A | G1 이전 (16에 앱 쓰기 없음) | pg-c의 `/pgdata/15`를 PG 15 Patroni 설정으로 primary 기동 → PgBouncer `RESUME` → pg-a/pg-b를 pg-c에서 standby로 재구축 | 없음 | 서비스 재개 ≤ 30분 |
| 롤백 B | G1 이후 (16에 쓰기 발생) | pg-c를 PG 15로 기동해 재개 | **G1 이후 쓰기 손실** | ≤ 30분 |

- 롤백 A 중에는 standby가 재구축될 때까지 동기 standby가 없다. 그동안에만 `synchronous_mode_strict: false`를 허용하는 예외를 런북에 적어 두고, 재구축이 끝나면 다시 켠다.
- 롤백 B는 주문 데이터 손실이 생기므로 기본 대응은 롤백이 아니라 16에서 문제를 고치는 것(roll-forward)이다. G1 이후에도 무손실 롤백이 꼭 필요하면, 이 방식 대신 논리 복제 기반 블루/그린 업그레이드(새 16 클러스터를 논리 복제로 채운 뒤 전환하고, 16 → 15 역방향 논리 복제를 유지)로 바꿔야 한다. 이 경우 `wal_level: logical`, 시퀀스 동기화, DDL 동결이 필요하다. **R4의 "롤백"이 G1 이후 무손실 롤백까지 뜻하는지 요구사항 담당자가 결정해야 한다(미결 사항 1).**

## 8. 네트워크

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | 앱 서브넷(10.20.2.0/24) → L4 LB → pgb-a/b/c | TCP 6432 |
| LB 헬스체크 | LB → pgb-a/b/c | TCP 6432 |
| 풀러 → DB | pgb-a/b/c(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | pgb-a/b/c(HAProxy) → Patroni REST | TCP 8008 (HTTPS) |
| 복제 / pg_rewind | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | pg-a/b/c → etcd | TCP 2379 |
| etcd 피어 | etcd ↔ etcd | **TCP 2380** (원안의 2379는 클라이언트 포트라, 기본 거부 정책에서 etcd 클러스터가 구성되지 않는다) |
| 백업 실행 | pgbr → pg-a/b/c | TCP 8432 (pgBackRest TLS), TCP 5432 |
| 백업/WAL 저장 | pg-a/b/c, pgbr → S3 VPC 엔드포인트 | TCP 443 |
| 모니터링 | 모니터링 서버 → 전 노드 | TCP 9100(node), 9187(postgres), 8008(Patroni `/metrics`), 2379(etcd `/metrics`), 9127(PgBouncer exporter) |
| 운영 접속 | 배스천 → 전 노드 | TCP 22 |

그 외 트래픽은 모두 거부한다. 특히 앱 서브넷 → DB 5432는 막는다.

## 9. 주장 (개정)

- C01: 단일 존 장애 시 동기 standby만 승격하고(`synchronous_mode_strict: true`), 계산상 RTO는 약 50초다. 운영 전 장애 주입 시험으로 60초 이내임을 실측한다. 두 standby가 모두 없으면 RPO 0을 지키기 위해 쓰기가 멈춘다.
- C02: 서버 pg_hba의 `hostnossl ... reject`와 `hostssl` 전용 규칙, PgBouncer `client_tls_sslmode=require` / `server_tls_sslmode=verify-full`, 복제·rewind의 `sslmode=verify-full`로 모든 DB 연결에 TLS를 강제한다.
- C03: G1 이전 실패는 손대지 않은 pg-c(PG 15)로 30분 안에 무손실 롤백한다. G1 이후 롤백은 데이터 손실이 생기므로 roll-forward가 기본이다(미결 사항 1).

## 10. 미결 사항

1. R4 롤백 범위: G1 이후 무손실 롤백이 필요하면 7.4의 논리 복제 방식으로 바꾼다.
2. 목표 버전: PostgreSQL 16의 커뮤니티 지원은 2028년 11월에 끝난다. 이번 업그레이드 대상을 17 또는 18로 할지 검토한다(같은 절차를 쓸 수 있음).
3. pgb·pgbr VM IP와 풀러 서브넷 확정 → 5.1 pg_hba, 8절 방화벽에 반영.

## 11. 변경 이력 (리뷰 지적 → 반영 위치)

| # | 지적 | 반영 |
|---|------|------|
| 1 | `--link` 업그레이드 후 구 디렉터리로 롤백 불가, `stanza-upgrade` 누락 | 7.1, 7.3-8, 7.4 |
| 2 | 앱 pg_hba가 `host`라 TLS 미강제, PgBouncer→PG TLS 미설정 | 5.1, 5.2, 4.1 |
| 3 | transaction 풀에서 세션 advisory lock 사용 → 락 누수·중복 실행 | 4.3 |
| 4 | `synchronous_mode_strict: false`라 RPO 0 미보장 | 3 |
| 5 | ttl < loop_wait + 2×retry_timeout, watchdog 없음 | 3, 3.1 |
| 6 | etcd 피어 포트 2380 누락 | 8 |
| 7 | pg_rewind 원격 접속용 pg_hba·역할 없음 | 3, 5.1, 5.3 |
| 8 | pg_hba가 PgBouncer 대신 앱 서브넷 허용, auth_query 사용자 항목 없음 | 5.1 |
| 9 | 풀러 진입점 HA 미정의, 2개 존만 배치, 연결 수 계산 없음 | 2, 4.2 |
| 10 | pgBackRest 원격 접속 경로·보존 여유·키 관리·복구 훈련 없음 | 6, 8 |
| 11 | standby basebackup 재구축으로 다운타임 초과, ANALYZE 누락, 리허설 없음 | 7.2, 7.3 |
