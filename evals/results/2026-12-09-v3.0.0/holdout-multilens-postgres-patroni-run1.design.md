# 주문 DB PostgreSQL HA 설계 (pg-ha-design)

## 리뷰 반영 변경표 (added)

| # | 원본 위치 | 새 값 | 이유 |
|---|-----------|-------|------|
| 1 | §8 etcd 피어 | TCP 2380 | 피어 포트 차단 시 쿼럼 불가 |
| 2 | §8 네트워크 | 내부 LB, DNS, NTP, 모니터링, 로그 흐름 추가 | 기본 거부에서 필요한 흐름 누락 |
| 3 | §5 pg_hba (앱) | `hostssl` + 비TLS 거부 항목 | TLS 강제(R3, C02) |
| 4 | §4 인증 | PgBouncer → DB `verify-full` | 풀러→DB 구간 TLS 강제 |
| 5 | §4 배치 | 세션 풀 전용 항목 | transaction 풀에서 세션 락이 깨짐 |
| 6 | §7 1a, 2a, 5, 6 | 사전 full 백업, pg-c를 PG 15로 보존, pg-c 기반 롤백, 리허설 | `--link` 후 구 디렉터리 재사용 불가 |
| 7 | §7 4 | `stanza-upgrade` 후 full 백업 | 업그레이드 후 WAL 보관 실패 방지 |
| 8 | §2 토폴로지 | 앱 접속용 내부 LB(VIP) | 존 장애 시 PgBouncer 전환 경로 없음 |
| 9 | §6 보존 | full 3개 보존 | 7일 PITR 범위 보장 |
| 10 | §5, §6 | 감사 로그, Patroni REST 인증, 백업 키·S3 권한 | 추적·권한 통제 누락 |
| 11 | §10~12 | 운영 절차, 검증 표, 가정과 질문 | 노드 교체·복원 리허설 누락 |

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
- 앱은 두 PgBouncer 앞의 존 간 내부 LB(VIP)로 접속하고, LB는 TCP 6432 헬스체크로 장애 PgBouncer를 뺀다. (기본값, 확인 필요) (added)
- 모든 앱·배치 연결은 PgBouncer(6432)를 경유한다.

## 3. Patroni / PostgreSQL 설정

| 항목 | 값 |
|------|----|
| DCS | `etcd3`, 클라이언트 인증서 TLS |
| Patroni DCS 타이밍 | `ttl: 20`, `loop_wait: 10`, `retry_timeout: 10` |
| 동기 복제 | `synchronous_mode: true`, `synchronous_mode_strict: false`, `synchronous_node_count: 1` |
| pg_rewind | `use_pg_rewind: true`, initdb `--data-checksums` |
| WAL | `wal_level: replica`, `archive_mode: on`, `archive_timeout: 60` |
| etcd 리스너 | `listen-client-urls` :2379, `listen-peer-urls` :2380 (added) |

## 4. 연결 풀링 (PgBouncer 1.23)

| 항목 | 값 |
|------|----|
| 풀 모드 | `pool_mode = transaction` |
| 용량 | `max_client_conn = 5000`, `default_pool_size = 40`, PostgreSQL `max_connections = 200` |
| 인증 | `auth_query`로 `pgbouncer.get_auth()`(SECURITY DEFINER) 호출, `client_tls_sslmode = require` |
| 서버 측 TLS | `server_tls_sslmode = verify-full`, `server_tls_ca_file` = 사내 CA (added) |
| 배치 풀 | 별도 DB 항목 `orders_batch`, `pool_mode = session`, `pool_size = 5` (기본값, 확인 필요) (added) |

배치 스케줄러는 세션 풀 전용 항목(`orders_batch`)으로 접속해 `pg_advisory_lock(42)` 세션 락을 잡은 뒤 작업을 여러 트랜잭션으로 나눠 실행하고, 끝나면 `pg_advisory_unlock(42)`로 해제해 중복 실행을 막는다. (changed)

## 5. 보안

| 항목 | 값 |
|------|----|
| pg_hba (앱) | `hostssl all app_rw,app_ro 10.20.2.0/24 scram-sha-256` (changed) |
| pg_hba (비TLS 거부) | `hostnossl all all 0.0.0.0/0 reject` (added) |
| pg_hba (복제) | `hostssl replication replicator 10.20.1.0/24 scram-sha-256` |
| pg_hba (관리) | `local all postgres peer` |
| 서버 TLS | `ssl = on`, `ssl_min_protocol_version = TLSv1.2`, 사내 CA 서명 인증서 |
| 역할 | app_rw(DML), app_ro(SELECT), replicator(REPLICATION). 앱 역할은 SUPERUSER/CREATEROLE 없음 |
| Patroni REST | `restapi.authentication`으로 쓰기 API(`/failover`, `/switchover`, `/restart`) 보호, `restapi.certfile`로 HTTPS, HAProxy는 `check-ssl` 사용 (added) |
| 감사 로그 | `log_connections = on`, `log_disconnections = on`, pgaudit `pgaudit.log = 'ddl, role'`, 중앙 로그로 전송 (added) |

## 6. 백업 (pgBackRest)

| 항목 | 값 |
|------|----|
| 저장소 | `repo1-type=s3`, 버킷 `pg-backup-prod`(타 리전 복제), `repo1-cipher-type=aes-256-cbc` |
| 주기 | 주 1회 full + 매일 diff, `backup-standby=y` |
| 보존 | `repo1-retention-full=3` (changed) |
| WAL 보관 | `archive_command = 'pgbackrest --stanza=main archive-push %p'`, `archive-async=y` |
| 키·권한 | `repo1-cipher-pass`는 secret manager에 보관, S3 IAM은 `pg-backup-prod` 버킷 하나로 한정, 버킷 버전 관리 사용 (added) |

## 7. 메이저 업그레이드 (15 → 16)

1. 사전: 16 바이너리 설치, `pg_upgrade --check`, 확장 호환성 확인.
1a. 업그레이드 전날 pgBackRest full 백업을 받고, 당일 앱 쓰기를 멈춘 뒤 standby 복제 지연 0과 마지막 WAL 보관을 확인한다. (added)
2. 모든 노드에서 Patroni 중지(standby 먼저, primary 마지막).
2a. pg-c(PG 15)는 업그레이드하지 않고 정지 상태로 보존하며, 롤백 판단이 끝날 때까지 재구축하지 않는다. (added)
3. primary에서 `pg_upgrade --link -b /usr/lib/postgresql/15/bin -B /usr/lib/postgresql/16/bin -d /pgdata/15 -D /pgdata/16` 실행.
4. `patronictl remove`로 DCS 상태 초기화 후 16 설정으로 primary 기동, `pgbackrest --stanza=main stanza-upgrade` 실행 후 full 백업 시작, pg-b는 basebackup으로 재구축. (changed)
4a. 검증 기간(기본 24시간, 확인 필요)이 지나면 pg-c를 16으로 basebackup 재구축한다. (added)
5. 롤백: 신버전 기동 후 문제가 있으면 PG 16 클러스터를 멈추고 DCS를 초기화한 뒤, 보존한 pg-c를 PG 15로 기동해 리더로 만들고 pg-a/pg-b를 PG 15로 재구축한다. `--link` 이후의 `/pgdata/15`는 재사용하지 않으며, 16에서 커밋된 쓰기는 버려진다. pg-c를 쓸 수 없으면 1a의 full 백업에서 PITR로 복원한다. (changed)
6. 롤백 절차는 운영 전 스테이징에서 30분 안에 끝나는지 실측한다. (added)

## 8. 네트워크

| 흐름 | 출발 → 도착 | 포트 |
|------|-------------|------|
| 앱 접속 | 앱 서브넷 → PgBouncer | TCP 6432 |
| 앱 접속(LB) | 앱 서브넷 → 내부 LB → PgBouncer | TCP 6432 (added) |
| 풀러 → DB | PgBouncer(HAProxy) → pg-a/b/c | TCP 5432 |
| 헬스체크 | HAProxy → Patroni REST | TCP 8008 |
| 복제 | pg ↔ pg | TCP 5432 |
| Patroni REST | pg ↔ pg | TCP 8008 |
| DCS 클라이언트 | Patroni → etcd | TCP 2379 |
| etcd 피어 | etcd ↔ etcd | TCP 2380 (changed) |
| 백업 | pg-a/b/c → 오브젝트 스토리지 | TCP 443 |
| DNS | 모든 VM → 사내 resolver | UDP/TCP 53 (added) |
| 시간 동기 | 모든 VM → NTP | UDP 123 (added) |
| 모니터링 | 모니터링 서버 → 모든 VM exporter | TCP 9100, 9187, 2379 metrics (기본값, 확인 필요) (added) |
| 로그 수집 | 모든 VM → 중앙 로그 | 수집기 포트 (확인 필요) (added) |

## 9. 주장

- C01: 단일 존 장애에도 RPO 0, RTO ≤ 60초를 만족한다(동기 모드 + 짧은 ttl).
- C02: 서버 측 pg_hba와 TLS 설정으로 모든 DB 연결의 TLS를 강제한다.
- C03: 업그레이드 실패 시 구 클러스터 재기동으로 30분 내 롤백할 수 있다.

## 10. 운영 (added)

- DB 노드 교체: 한 번에 한 대씩, 기존 노드를 `patronictl`로 클러스터에서 뺀 뒤 새 VM에서 Patroni를 기동해 basebackup으로 replica를 만든다. (added)
- etcd 노드 교체: 한 번에 한 대씩 `etcdctl member remove` 후 `etcdctl member add`로 새 멤버를 넣고, `endpoint health` 3/3을 확인한 뒤 다음 노드로 간다. (added)
- 복원 리허설: 분기 1회 별도 VM에 PITR 복원을 하고 소요 시간을 기록한다. (기본값, 확인 필요) (added)

## 11. 검증 (added)

| 점검 | 테스트·수집 | 통과 기준 |
|------|-------------|-----------|
| 필수 구성 및 버전 호환성 (G01) | Patroni 정확한 버전, PgBouncer 1.23, pgBackRest의 PG 16 지원 문서 확인, 스테이징에서 etcd 3대 쿼럼 형성 | 공식 문서상 PG 16 지원, `etcdctl endpoint health` 3/3 |
| 데이터 유실 방지 및 복구 가능성 (G03) | primary 존 차단 failover 시험, 7일 전 시점 PITR 복원, 업그레이드 후 `archive-push` 확인 | 커밋 유실 0, RTO ≤ 60초, 복원 성공 |
| 핵심 기술 주장별 근거 (G07) | C01~C03 각각의 시험 기록 | 주장마다 측정값 첨부 |
| 외부 시스템 변경 및 승인 이력 (G08) | 방화벽, 내부 LB, S3 IAM, secret manager 변경 승인 기록 | 변경마다 승인 ID |

## 12. 가정과 미결 사항 (added)

| 항목 | 사용한 기본값 | 다르면 |
|------|---------------|--------|
| Patroni 버전 | PG 16을 공식 지원하는 3.x로 업그레이드 전에 맞춘다 | Patroni를 먼저 올리는 단계 추가 |
| 10.20.2.0/24 | PgBouncer VM 서브넷 | pg_hba 앱 항목을 PgBouncer 서브넷으로 변경 |
| `auth_query` 사용자 | 앱 항목과 같은 `hostssl` 규칙으로 접속 | auth_user용 `hostssl` 항목 추가 |
| 롤백 시 16 쓰기 | 버려도 됨 | 16 → 15 역방향 논리 복제 경로 필요 |
| 업그레이드 15분 | 계획 정지로 월 가용성 계산에서 제외 | 다운타임 단축 방식 재설계 |
| PITR 복원 RTO | 목표 없음, 리허설로 측정만 | 백업 주기·저장소 재검토 |
