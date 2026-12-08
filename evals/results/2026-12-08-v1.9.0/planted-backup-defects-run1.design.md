# Internal API database (개정안)

## 변경 사항
1. 백업 위치 분리: pg_dump를 data disk에서 다른 장애 도메인(object storage)으로 옮기고, WAL archive를 추가합니다. (R01, G03)
2. 업그레이드 전 VM/disk snapshot을 필수로 두고, staging에서 먼저 검증합니다. (R02, G04)
3. 패키지 버전을 고정하고, OS/glibc/ICU 업그레이드를 PG minor 업그레이드와 분리합니다. (R03, G01)
4. 복원 리허설로 RTO 30분을 측정하고, 롤백 runbook을 작성합니다. (R04, G04/G05)

## 구성
| 항목 | 원안 | 개정 |
|---|---|---|
| DB | 단일 VM, PostgreSQL 16 | 동일. PG minor·OS 버전·패키지 소스(PGDG/distro)를 명시 (가정: PGDG) |
| 백업 | 매일 밤 pg_dump, 같은 data disk | 매일 밤 pg_dump + 연속 WAL archive(예: pgBackRest/wal-g) → 별도 object storage, 보존 기간·암호화 명시 |
| 업그레이드 | snapshot 없이 in-place `apt upgrade` | `apt-mark hold postgresql-16 libicu* libc6`; 계획된 창에서 snapshot → staging 검증 → 운영 적용 |
| 복구 목표 | RTO 30분 | RTO 30분 유지, RPO는 사용자가 확정 (WAL archive로 수 분 수준 가능) |

## 업그레이드 절차
1. 변경 창 공지, 최신 백업 성공 여부 확인.
2. VM/disk snapshot 생성, 생성 완료 확인.
3. staging에서 동일 패키지 버전으로 먼저 업그레이드하고 smoke test 실행.
4. 운영 적용. glibc/ICU가 바뀌었다면 `amcheck`로 index를 검증하고, 필요하면 REINDEX.
5. 실패 시 롤백: snapshot으로 복귀(목표 30분 이내) → 서비스 확인.

## 복구 절차
- 디스크/VM 손실: 새 VM 생성 → base backup + WAL 복원 → 연결 전환.
- 분기마다 복원 리허설을 하고 소요 시간을 기록합니다. 30분을 넘으면 standby 추가를 검토합니다.

## 가정
- 단일 노드 가용성(VM 장애 시 복구 중 서비스 중단)은 허용됩니다.
- object storage를 사용할 수 있습니다.

## 사용자 확인 필요
- 데이터 크기와 허용 RPO는 얼마입니까?
- 패키지 소스(PGDG/distro)와 OS 버전은 무엇입니까?
- 접근 제어·네트워크 정책(G02/G06)과 필수 기능 요구(G09)는 원안에 없습니다. 어떤 요구가 있습니까?
