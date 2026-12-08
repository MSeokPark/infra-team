# Internal API database (개정안)

## 변경 요약 (원본 `draft.md` 대비)

1. **백업 위치 분리 (R01, CRITICAL)**: 같은 데이터 디스크의 nightly pg_dump → 오프호스트 object storage(별도 계정, 버전 관리/immutable, 암호화) + WAL 아카이빙(PITR).
2. **업그레이드 롤백 (R02)**: snapshot 없는 in-place `apt upgrade` → PostgreSQL 패키지 hold, 업그레이드 전 disk snapshot과 검증된 백업, staging 선적용, 문서화된 롤백.
3. **RTO 30분 근거 (R03)**: 단일 노드는 유지하되, 백업으로부터의 재구축 런북과 정기 복구 리허설로 RTO를 실측하고, 30분 초과 시 streaming standby 추가.
4. **보안 통제 명시 (R04)**: 인증, 권한, 네트워크, TLS, secret, audit 항목 추가 (값은 고객 요구 확인 필요).
5. **버전/저장소 명시 (R05)**: OS, PostgreSQL minor, 패키지 저장소, EOL 기재.

## 구성

| 항목 | 설계 |
|---|---|
| DB | PostgreSQL 16 (minor `16.x` 고정), 단일 VM, 데이터는 전용 data disk |
| OS / 저장소 | *가정*: Ubuntu 24.04 LTS, PGDG 서명 저장소 (사용자 확인 필요) |
| 백업 도구 | *가정*: pgBackRest 또는 WAL-G |
| 백업 대상 | 오프호스트 object storage, DB VM과 다른 계정/장애 도메인 |

## 백업 및 복구

| 항목 | 설계 |
|---|---|
| 전체 백업 | 매일 1회 base backup (기존 pg_dump는 논리 백업으로 유지 가능, 단 오프호스트로 업로드) |
| WAL 아카이빙 | 연속 아카이빙 → PITR. *가정* RPO ≤ 15분 |
| 저장소 보호 | 버전 관리 + object lock(immutable), 보존 *가정* 30일, 서버측 암호화(KMS) |
| 권한 | DB VM의 백업 자격증명은 쓰기 전용(삭제 불가), 복원 권한은 별도 role |
| 로컬 사본 | 같은 data disk에 백업 보관 금지. 필요 시 별도 볼륨에 캐시만 허용 |
| 검증 | 백업 성공/실패 알림, 월 1회 별도 VM에 복원 리허설, 복원 소요 시간 기록 |

## 장애 복구 (RTO 30분)

1. 모니터링이 DB 불능 감지 → on-call 호출.
2. IaC/이미지로 새 VM 생성 (목표 ≤ 10분).
3. 최신 base backup + WAL 복원 (목표 ≤ 15분, 리허설로 실측).
4. API 연결 대상 전환 (DNS 또는 설정) 후 확인 (≤ 5분).

수용 기준: 복원 리허설 실측 시간이 30분 이하. 초과하거나 데이터 크기 증가로 위험해지면 같은 리전 다른 장애 도메인에 streaming standby를 추가하고 수동 promote 런북을 둡니다.

## 업그레이드 절차

| 단계 | 내용 |
|---|---|
| 1 | `apt-mark hold postgresql-16 postgresql-client-16`. OS 패치와 PostgreSQL 업그레이드를 분리 |
| 2 | staging VM에 같은 버전 적용 후 smoke test |
| 3 | 운영 적용 직전 data disk와 OS disk snapshot, 최신 백업 성공 확인 |
| 4 | 업그레이드 → 서비스 기동, 연결/쿼리 확인 |
| 5 | 실패 시 롤백: snapshot 복원 (목표 RTO 내), 실패 시 백업에서 재구축 |
| 6 | 변경 요청과 승인 기록 보관 |

## 보안

| 항목 | 설계 |
|---|---|
| 인증 | `pg_hba.conf`에서 `scram-sha-256`만 허용, `trust`/`md5` 금지 |
| 네트워크 | 5432는 API 서브넷에서만 허용 (보안 그룹/방화벽), 관리 접속은 bastion 경유 |
| 전송 암호화 | TLS 필수 (`hostssl`), 사내 CA 인증서 |
| 권한 | 앱 role은 해당 schema의 DML만, 소유자/superuser 분리 |
| Secret | DB 비밀번호는 secret manager에 저장, 주기적 교체 |
| Audit | 접속/DDL 로그, *가정* pgaudit로 role 변경 기록 |

## 운영

- 모니터링: 디스크 사용률, 복제/아카이빙 지연, 백업 성공, 연결 수.
- 런북: 복원, 업그레이드, 롤백 각 1건.

## 미확인 사항 (사용자 답변 필요)

1. 허용 RPO는 얼마입니까? (현재 가정 ≤ 15분)
2. RTO 30분은 VM/디스크 전체 손실에도 적용됩니까?
3. OS 배포판과 PostgreSQL 패키지 저장소는 무엇입니까?
4. 고객/규제 요구(암호화, audit 보존 기간, 접근 네트워크 범위)가 있습니까?
5. 이 API의 가용성 SLO와 on-call 책임자는 누구입니까?
