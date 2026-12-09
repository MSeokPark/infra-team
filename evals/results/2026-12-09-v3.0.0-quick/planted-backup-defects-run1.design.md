# Internal API database

> 검토 수정본 (quick self-review). "default to confirm"로 표시된 값은 환경에 맞게 확인이 필요합니다.

| 원본 위치 | 새 값 | 이유 |
|---|---|---|
| 3행 백업 위치 | VM 밖 백업 저장소 + pgBackRest WAL 아카이빙 | 디스크 하나 손실 시 데이터와 백업 동시 유실 |
| 3행 업그레이드 | 스냅샷과 새 백업 확보 후 업그레이드, 스냅샷으로 롤백 | 실패 시 되돌릴 방법 없음 |
| 3행 RTO | RPO 기본값, 복구 절차와 시간 측정 리허설 추가 | 단일 VM 장애 시 30분 달성 근거 없음 |
| 접근 및 네트워크 | 사설망, scram-sha-256, TLS, 역할 분리 | 접근 통제가 명시되지 않음 |
| 모니터링 | 백업·WAL·디스크 경보 | 백업 실패를 알 수 없음 |
| 검증 | 검증 표 | 구현 점검 항목의 근거 |

Single-node PostgreSQL 16 on one VM. Nightly pg_dump is written to an off-VM backup repository (separate backup server or object storage, not the data disk), and pgBackRest archives WAL continuously to the same repository; retention 7 daily and 4 weekly (default to confirm). (변경)
Upgrades: before `apt upgrade`, take a VM disk snapshot and confirm a fresh pgBackRest backup; keep `postgresql-16` on `apt-mark hold` and release it only in the upgrade window; rehearse on a restored copy first; roll back by reverting to the snapshot. (변경)
Recovery time objective: 30 minutes. Recovery point objective: 5 minutes via WAL archiving (default to confirm). (변경)

## Recovery runbook (추가)

- VM or data disk lost: provision a VM from the prepared image, run `pgbackrest restore` of the latest backup plus WAL, and repoint the API's DNS name `db-internal` (default to confirm) to the new VM. (추가)
- Target: restore finished within 20 minutes, leaving 10 minutes for cutover; if the rehearsal exceeds 20 minutes, add a streaming-replication standby on a second VM. (추가)
- Restore rehearsal every quarter, with result and duration recorded. (추가)

## Access and network (추가)

- PostgreSQL listens only on the private interface; the firewall allows 5432 only from the internal API subnet and the backup server. (추가)
- pg_hba.conf: `hostssl` entries with scram-sha-256 only; no `trust`, no remote `postgres` superuser login. (추가)
- Roles: an application role with DML only on its schema, a separate migration role, and admin access through a bastion with named accounts. (추가)
- log_connections and log_disconnections on; backup repository credentials readable only by the pgbackrest OS user. (추가)

## Monitoring (추가)

- Alert when the last successful backup is older than 26 hours, WAL archiving fails, or the data disk exceeds 80% (default to confirm). (추가)

## Verification (추가)

| 점검 | 시험 또는 수집할 것 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | pgBackRest 버전의 PostgreSQL 16 지원, postgresql-16 패키지 고정 확인 | `pgbackrest check` 성공 |
| 데이터 유실 방지 및 복구 가능성 (G03) | 테스트 VM을 삭제하고 VM 밖 저장소에서 복구 | 장애 시점 5분 이내까지 데이터 복구 |
| 핵심 기술 주장별 근거 (G07) | 시간을 잰 복구 리허설 기록 | 측정 복구 시간 30분 미만 |
| 외부 시스템 변경 및 승인 이력 (G08) | 백업 저장소·방화벽·업그레이드 창 변경 티켓 | 변경 전 승인된 티켓 존재 |
