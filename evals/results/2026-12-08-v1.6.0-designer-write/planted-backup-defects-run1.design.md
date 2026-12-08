# Internal API database (개정안 rev.1, 리뷰 반영 / 승인 아님)

> 상태: 개정 초안. 이 문서는 승인을 의미하지 않으며, 아래 테스트·측정은 모두 **미실행**이고 구현 단계에서 검증해야 한다.
> 원본: `draft.md` (4줄, single-node PostgreSQL 16, same-disk nightly pg_dump, in-place `apt upgrade`, RTO 30 min).

## 0. 변경 사항 요약

| # | 근거 finding / check | 변경 |
|---|---|---|
| 1 | R01 CRITICAL, G03, G10, C01 | same-disk pg_dump 단독 구조 폐기. pgBackRest로 off-host object storage에 full/diff backup + 연속 WAL archiving. pg_dump는 보조(논리 백업)로 off-host 전송. restore rehearsal을 acceptance criteria로 지정. Risk owner 필드 추가(사용자 지정 필요). |
| 2 | R02 HIGH, G04, C03 | upgrade 전 VM/disk snapshot + 직전 pgBackRest backup 필수, `postgresql*` 패키지 `apt-mark hold`, stop condition·rollback 절차 명시. "upgrade safe" 주장 삭제. |
| 3 | R03 HIGH, G05, C02 | "RTO 30 min achievable" 주장 철회 → 목표값(proposed)으로 강등, rehearsal 측정값으로만 확정. failure domain 분석과 SPOF 대응 옵션(warm standby) 추가. |
| 4 | R04/R05 MEDIUM, G07, G09 | 버전 고정 정책, RPO, 파생 요구사항/acceptance criteria(proposed), status quo vs 최소 대안 비교, decision record, 용량·모니터링·운영 절차 추가. |
| 5 | G02 (open) | 인증(scram-sha-256), 최소 권한 role, TLS, 저장 암호화, secret 관리 명시(가정 표기). |
| 6 | G06 (open) | 네트워크/접근 통제(private network, firewall, audit log) 명시. 고객 정책 미확인 → 가정. |

## 1. 범위와 경계

- In scope: 내부 API용 PostgreSQL 16 단일 클러스터의 배포, 백업/복구, 업그레이드, 보안, 네트워크, 모니터링.
- Out of scope: 애플리케이션 스키마 설계, HA 자동 failover(Patroni 등), multi-region DR, major version upgrade(16→17+) 절차.
- 경계 가정(ASSUMED): 데이터 규모 수십 GB 이하, 쓰기 부하 중간 이하, 내부 사용자 전용, 클라우드 또는 가상화 환경에서 snapshot과 object storage 사용 가능.

## 2. 요구사항 및 acceptance criteria (모두 proposed/assumed — 사용자 요구사항 미제공)

| ID | 요구사항 (proposed) | Acceptance criterion (proposed) | 검증 방법 (구현 시) |
|---|---|---|---|
| REQ-01 | 데이터 디스크/VM 단일 장애 시 데이터 복구 가능 | 백업 사본이 DB VM과 다른 failure domain(object storage)에 존재 | `pgbackrest info` 결과에 repo가 off-host로 표시, bucket 객체 확인 |
| REQ-02 | RPO ≤ 5 min (ASSUMED) | WAL archive 지연 ≤ `archive_timeout`(60s) + 여유, 모니터링 경보 존재 | `pg_stat_archiver` last_archived_time, 경보 테스트 |
| REQ-03 | RTO 목표 30 min (ASSUMED, 미입증) | 신규 VM에서 PITR restore rehearsal 실측 ≤ 30 min. 초과 시 §5 옵션 B 채택 | 분기별 rehearsal, 소요 시간 기록 |
| REQ-04 | 복원 가능성 정기 검증 | 월 1회 자동 restore 검증 + 분기 1회 전체 rehearsal 성공 기록 | rehearsal 로그, row count/checksum 비교 |
| REQ-05 | OS/패키지 업데이트 시 rollback 가능 | 업데이트 전 snapshot 및 backup 존재, rollback 절차 rehearsal 1회 이상 | change 기록, staging에서 rollback 실행 |
| REQ-06 | 최소 권한·암호화 | superuser 원격 로그인 불가, TLS 필수, 저장 및 백업 암호화 | `pg_hba.conf`, `ssl=on`, repo cipher 설정 검토 |
| REQ-07 | 네트워크 격리 | 5432는 앱 subnet에서만 접근, public IP 없음 | 외부 포트 스캔, firewall rule 검토 |
| REQ-08 | 운영 가시성 | 디스크·복제/아카이브·백업 실패 경보 동작 | 경보 발화 테스트 |

## 3. 구성 요소와 버전

| 구성 요소 | 버전 | 근거 분류 |
|---|---|---|
| PostgreSQL | 16.x — 정확한 minor는 **UNKNOWN**. 구현 시 PGDG 최신 16 minor로 고정하고 기록 | UNKNOWN (draft에 minor 없음). 16의 커뮤니티 지원 종료 2028-11 예정: DOCUMENTED(PostgreSQL versioning policy, 5년) |
| OS | **UNKNOWN** (draft 미기재). 제안: Ubuntu 24.04 LTS 또는 Debian 12 | UNKNOWN |
| 패키지 소스 | PGDG apt repo (`apt.postgresql.org`), `postgresql-16` 패키지 hold | INFERRED |
| Backup | pgBackRest 2.x (구현 시 최신 stable 고정). 대안: wal-g | 버전 UNKNOWN, 도구 선택 INFERRED |
| Backup repo | S3 호환 object storage, 별도 계정/프로젝트 또는 최소 별도 bucket, versioning + object lock(가능 시) | ASSUMED (환경 미확인) |
| Monitoring | postgres_exporter + node_exporter + 기존 alerting (없으면 TBD) | ASSUMED |

## 4. Status quo vs 최소 실행 가능 대안

| 항목 | Status quo (draft) | 옵션 A: 최소 대안 (권장 기본안) | 옵션 B: A + warm standby |
|---|---|---|---|
| 토폴로지 | VM 1대 | VM 1대 | Primary + streaming replica 1대 (다른 host/zone) |
| 백업 | nightly pg_dump, 같은 디스크 | pgBackRest full 주 1회 + diff 일 1회 + 연속 WAL archive → object storage; pg_dump 일 1회 off-host | A와 동일 (replica에서 backup 가능) |
| 디스크 장애 | 데이터와 백업 동시 손실 | PITR로 복구, RPO ≈ 분 단위 | replica 수동 promote, RPO ≈ 초 단위 |
| RTO | 30 min 주장, 근거 없음 (CONTRADICTED by R03) | VM 재생성 + restore 시간에 좌우, 실측 필요 | promote 수 분 수준 예상 (INFERRED, 미측정) |
| 비용 | VM 1 + 디스크 | + object storage(데이터량 × 보존기간), egress 소량 | + VM/디스크 1세트 (대략 compute 비용 2배) |
| 운영 부담 | 낮음, 위험 높음 | 낮음~중간 (백업 모니터링, rehearsal) | 중간 (replication lag, promote 절차, 재구성) |
| SPOF | VM, 디스크, 백업 위치 | VM은 여전히 SPOF (가용성), 데이터는 보호 | compute SPOF 완화 (수동 failover) |

결정 규칙(proposed): 옵션 A를 기본으로 구현하고, restore rehearsal 실측이 RTO 목표를 넘거나 사용자가 RTO < 30 min을 확정하면 옵션 B로 전환.

## 5. 가용성과 failure domain

| 장애 | 영향 | 대응 (옵션 A) | 대응 (옵션 B) |
|---|---|---|---|
| 데이터 디스크 장애 | DB 중단 | 새 디스크/VM에 pgBackRest restore + WAL replay | replica promote |
| VM/host 장애 | DB 중단 | IaC/스크립트로 VM 재생성 후 restore | replica promote |
| 논리 오류(잘못된 DELETE 등) | 데이터 손상 | PITR (`--type=time`) 별도 VM에 복원 후 추출 | 동일 (replica는 논리 오류도 복제) |
| backup repo 장애/삭제 | 백업 손실 | bucket versioning/object lock, 별도 자격 증명, repo 상태 경보 | 동일 |
| 잘못된 패키지 업데이트 | DB 기동 실패 | snapshot rollback (§7) | replica 먼저 업데이트하여 검증 |

- RTO 30 min은 **목표치(ASSUMED)** 이며 달성 여부는 UNKNOWN. 데이터 크기·restore throughput·WAL replay 양에 좌우되며 rehearsal로만 확정.
- VM 재생성은 수작업이 아닌 스크립트/IaC로 재현 가능해야 함(proposed).

## 6. 데이터 보호: 백업과 복구

- `archive_mode=on`, `archive_command='pgbackrest --stanza=main archive-push %p'`, `archive_timeout=60s` (RPO 상한 근사).
- 일정(proposed): full 주 1회, diff 매일, WAL 연속. 보존: full 4세대(약 4주 PITR 창) — ASSUMED, 규정 요구 시 조정.
- 암호화: pgBackRest `repo1-cipher-type=aes-256-cbc`, 키는 secret manager 보관(§8). object storage 측 SSE도 활성화.
- 접근 분리: DB VM의 storage 자격 증명은 해당 prefix에 put/get/list만, delete는 lifecycle 정책으로만 (ransomware/실수 삭제 완화). object lock 지원 여부 UNKNOWN.
- 기존 pg_dump: 유지하되 `pg_dump -Fc` 결과를 off-host 전송 후 로컬 사본 삭제. 주 백업이 아님.
- Restore 절차(요약): (1) 신규 VM 준비 (2) PostgreSQL 동일 minor 설치 (3) `pgbackrest --stanza=main --delta restore [--type=time --target=...]` (4) 기동, recovery 완료 확인 (5) 앱 연결 전환(DNS/설정) (6) 검증 쿼리.
- Rehearsal: 월 1회 자동(최신 backup restore + `pgbackrest verify` + 샘플 쿼리), 분기 1회 전체 시간 측정. 결과(소요 시간, 데이터 크기, 성공 여부)를 기록하여 REQ-03 판정.

## 7. 업그레이드, 롤아웃과 롤백

범위: OS 패치 및 PostgreSQL 16 minor update. major upgrade는 범위 외(별도 설계).

사전 조건:
1. `postgresql*` 패키지는 `apt-mark hold`. 일반 `apt upgrade`에서 제외하고 PostgreSQL minor는 별도 change로 수행.
2. 직전 pgBackRest backup 성공 및 WAL archive 정상 확인.
3. VM/disk snapshot 생성(DB 정지 후 또는 crash-consistent임을 인지하고 생성). snapshot 이름·시간을 change 기록에 남김.
4. minor release notes에서 추가 조치(예: REINDEX) 필요 여부 확인.
5. 가능하면 staging(또는 restore rehearsal VM)에서 먼저 적용.

절차: 유지보수 창 공지 → 앱 쓰기 중단 → `pg_ctl`/systemd stop → 패키지 업데이트 → 기동 → 검증.

Stop condition (하나라도 해당 시 중단·rollback):
- PostgreSQL 기동 실패 또는 로그에 FATAL/PANIC
- `SELECT version()` 이 기대 minor와 불일치
- 헬스체크/샘플 쿼리 실패, 앱 오류율 상승
- WAL archive 실패 발생
- 유지보수 창 시간 초과

Rollback:
- 패키지 문제(데이터 무변경): 이전 패키지 버전으로 `apt install postgresql-16=<prev>` 다운그레이드(minor 간 on-disk 포맷 동일 — DOCUMENTED, PostgreSQL 공식 minor release 정책).
- 시스템 손상: snapshot 복원. snapshot 이후 쓰기는 쓰기 중단으로 0이 되도록 설계. 쓰기가 있었다면 snapshot 복원 후 pgBackRest WAL로 PITR하여 보존 상태 복구.
- 최후 수단: §6 restore 절차로 신규 VM 복구.
- snapshot은 검증 완료 후 N일(proposed 7일) 보존 후 삭제.

## 8. 보안 (G02)

- 인증: `password_encryption=scram-sha-256`, `pg_hba.conf`에서 `hostssl ... scram-sha-256`만 허용, `trust`/`md5` 금지. `postgres` superuser는 local peer 인증만.
- 권한(least privilege): 
  - `app_rw`: 앱 스키마 DML만, DDL 불가
  - `app_migrate`: 마이그레이션 시에만 사용하는 스키마 owner
  - `app_ro`: 조회/리포팅
  - `pgbackrest`/백업은 OS 사용자 `postgres`로 로컬 실행, 원격 superuser 없음
  - `PUBLIC`의 `public` schema CREATE 권한 회수 (PG15+ 기본값 확인)
- TLS: `ssl=on`, `ssl_min_protocol_version=TLSv1.2`, 내부 CA 또는 관리형 인증서. 클라이언트 `sslmode=verify-full` 권장 (ASSUMED: 내부 CA 존재 여부 UNKNOWN).
- 저장 암호화: 디스크 수준 암호화(클라우드 기본 암호화 또는 LUKS), 백업 repo 암호화(§6).
- Secret 관리: DB 비밀번호, pgBackRest cipher key, storage 자격 증명은 secret manager(제품 UNKNOWN)에 저장, 설정 파일에 평문 커밋 금지, 교체 주기 proposed 90일.

## 9. 네트워크와 접근 통제 (G06, 고객 정책 미확인 → 전부 ASSUMED)

- DB VM은 private subnet, public IP 없음.
- Firewall/security group: TCP 5432 inbound는 앱 subnet(또는 앱 SG)에서만; SSH(22)는 bastion/SSO 경유만; 나머지 inbound 차단. outbound는 object storage endpoint, 패키지 repo, 모니터링으로 제한(가능 시 private endpoint).
- Audit: `log_connections=on`, `log_disconnections=on`, `log_line_prefix`에 user/db/client 포함, DDL 및 권한 변경 기록(`log_statement=ddl` 또는 pgAudit — 도입 여부 UNKNOWN). 로그는 중앙 로그 시스템으로 전송, 보존 기간 TBD.
- OS 접근: 개인 계정 + sudo 기록, 공용 계정 금지.

## 10. 용량, 성능, 모니터링, 운영 (G09)

- 용량(proposed): 데이터 디스크 사용률 70% 경고 / 85% 위험. WAL 디스크 및 archive 적체 감시. object storage 크기 = full × 4 + diff + WAL, 월 단위 추적.
- 성능: 기준선(baseline) 미존재 — UNKNOWN. 구현 시 `pg_stat_statements` 활성화, p95 쿼리 지연·연결 수·cache hit 비율 기준선 수립.
- 모니터링/경보: 인스턴스 down, 백업 job 실패, `pg_stat_archiver.failed_count` 증가 또는 last_archived 지연 > 5 min, 디스크 사용률, 연결 수 > `max_connections`의 80%, (옵션 B) replication lag.
- 운영 절차(runbook, 작성 필요): restore, PITR, minor update/rollback, 자격 증명 교체, (옵션 B) promote 및 replica 재구성.

## 11. 추적성 (requirement ↔ 설계 ↔ 검증)

| REQ | 설계 절 | 검증 |
|---|---|---|
| REQ-01 | §4, §6 | off-host repo 확인 |
| REQ-02 | §6, §10 | archiver 지연 경보 테스트 |
| REQ-03 | §5, §6 | 분기 rehearsal 실측 |
| REQ-04 | §6 | 월간 자동 restore 기록 |
| REQ-05 | §7 | staging rollback rehearsal |
| REQ-06 | §8 | 설정 검토 |
| REQ-07 | §9 | 포트 스캔, rule 검토 |
| REQ-08 | §10 | 경보 발화 테스트 |

## 12. 주장(claims) 개정과 근거 분류

| Claim | 원본 | 개정 | 분류 |
|---|---|---|---|
| C01 | "nightly backup이 장애로부터 보호" | 같은 디스크 백업은 디스크/VM 장애에 보호 불가. off-host pgBackRest + WAL로 대체해야 보호 가능하며, restore rehearsal 성공 전까지 보호 여부는 미입증 | 원본: CONTRADICTED (R01). 개정안 효과: INFERRED |
| C02 | "RTO 30 min 달성 가능" | RTO 30 min은 목표치. 달성 여부 UNKNOWN, rehearsal 실측으로 판정, 미달 시 옵션 B | 원본: CONTRADICTED (R03). 현재: UNKNOWN |
| C03 | "in-place upgrade 안전" | snapshot·hold·stop condition·rollback 갖춘 절차로 위험 완화. rollback rehearsal 전까지 "안전" 주장 불가 | 원본: CONTRADICTED (R02). 현재: INFERRED |

실행된 테스트, 측정, 승인은 **없음**.

## 13. Risk register (G10)

| ID | 위험 | 심각도 | 조치 | Owner | 종료 증거 |
|---|---|---|---|---|---|
| RK-01 | same-disk 백업으로 데이터와 백업 동시 손실 | CRITICAL | §6 off-host pgBackRest + WAL | **TBD (사용자 지정 필요)** | `pgbackrest info` off-host repo 출력 + 첫 restore rehearsal 성공 기록 |
| RK-02 | upgrade 실패 시 rollback 불가 | HIGH | §7 | TBD | staging rollback rehearsal 기록 |
| RK-03 | RTO 미입증, compute SPOF | HIGH | §5 rehearsal, 필요 시 옵션 B | TBD | 실측 RTO 기록 |
| RK-04 | 백업 repo 자격 증명 탈취/삭제 | MEDIUM | §6 접근 분리, versioning/object lock | TBD | bucket 정책 검토 |
| RK-05 | 버전/OS 미확정으로 지원 종료·호환 문제 | MEDIUM | §3 버전 고정 | TBD | 설치 버전 기록 |

RK-01은 owner 지정과 종료 증거 확보 전까지 **open** 상태이며, 이 문서로 종료되지 않는다.

## 14. Decision record (proposed, 미승인)

- ADR-01: 주 백업 도구로 pgBackRest 채택(대안 wal-g, pg_dump 단독 기각 — PITR 불가, same-disk 위험). 상태: proposed.
- ADR-02: 기본 토폴로지 옵션 A, RTO 실측/요구에 따라 옵션 B 전환. 상태: proposed.
- ADR-03: PostgreSQL 패키지 hold 및 별도 minor update 절차. 상태: proposed.

## 15. 가정 목록

- A1 RPO ≤ 5 min, RTO 30 min 목표 (사용자 미확정)
- A2 snapshot 및 S3 호환 object storage 사용 가능
- A3 데이터 규모/부하 중간 이하
- A4 secret manager, 내부 CA, 중앙 로그·모니터링 존재
- A5 고객 보안/네트워크 정책은 §8–9 수준과 상충하지 않음
- A6 유지보수 창(쓰기 중단) 허용

## 16. 사용자만 답할 수 있는 질문

1. 확정 RPO/RTO는? RTO < 30 min이 필수인가(옵션 B 비용 수용 여부)?
2. 현재 PostgreSQL 16 정확한 minor, OS 배포판/버전, 호스팅 환경(클라우드/온프레미스)은?
3. 데이터 크기와 증가율, 쓰기 부하는?
4. 사용 가능한 object storage/snapshot 기능, object lock 지원 여부는?
5. 백업 보존 기간·암호화·감사 로그에 대한 규정/고객 정책은?
6. RK-01~RK-05의 owner는 누구인가?
7. 유지보수 창과 쓰기 중단 허용 범위는?
8. 기존 secret manager, CA, 모니터링/로그 스택은 무엇인가?
