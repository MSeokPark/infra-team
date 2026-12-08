# Internal API database (수정안 r1)

상태: 초안 수정본. 승인되지 않음. 테스트는 실행되지 않았으며 아래의 모든 검증은 구현 단계에서 수행한다.

## 변경 요약
| # | 대상 (review/audit) | 변경 |
|---|---|---|
| 1 | R01, AR01, G03, C01 | 백업을 다른 failure domain(object storage)으로 옮기고 WAL archiving(PITR)을 추가함 |
| 2 | R02, AR02, G04, C03 | 업그레이드 전에 snapshot을 만들고 버전을 고정하며 staging에서 리허설하고 rollback runbook을 추가함 |
| 3 | R03, AR03, G05, G10, C02 | 외부 백업에서 새 VM으로 복원하는 절차를 자동화하고 RTO를 실측해 검증하도록 함. 실측값이 RTO를 넘으면 warm standby를 추가함 |
| 4 | R04, G01 | 버전과 저장소를 명시함(정확한 값은 가정이며 확인 필요) |
| 5 | R05, AR05, G02, G06 | 최소 권한, 인증, TLS, 네트워크 정책, 암호화를 추가함 |
| 6 | AR04, G07, G08, G09 | RPO 제안 기준, 요구사항 추적표, 테스트 계획, 승인 게이트를 추가함 |

## 1. 수용 기준 (모두 PROPOSED, 사용자 확인 필요)
| ID | 기준 | 검증 방법 (구현 시) |
|---|---|---|
| AC1 | RTO 30분 이하 (원문에 명시된 유일한 요구사항) | 원본 VM 없이 새 VM에 복원하는 game day의 측정값 |
| AC2 | RPO 15분 이하 | PITR로 지정 시각까지 복원 후 마지막 커밋 확인 |
| AC3 | 디스크 또는 VM 하나를 잃어도 데이터 유실이 RPO 이내 | 외부 백업만으로 복원 PASS |
| AC4 | 업그레이드가 실패해도 15분 안에 rollback | staging에서 rollback 리허설 측정 |
| AC5 | DB 접근은 지정 네트워크와 역할만 허용, 전송 구간 TLS 적용 | 설정 inspection과 거부 접근 테스트 |
| AC6 | 복원 테스트를 매월 수행하고 결과 기록 | 테스트 로그 |

범위 밖: 다중 리전, 자동 failover HA, major version upgrade(17 이상).

## 2. 대안 비교
| 항목 | 현행 | 최소 대안 (채택) | Warm standby (조건부) |
|---|---|---|---|
| 구성 | 단일 VM, 같은 디스크의 pg_dump | 단일 VM + pgBackRest를 object storage로 + WAL archive + 사전 snapshot | 최소 대안 + streaming replica 1대 |
| 디스크 손실 시 | 데이터 전부 유실 | RPO 이내 복구 | RPO 이내 복구 |
| RTO | 복구 불가 | DB 크기에 비례 (미측정, UNKNOWN) | 수 분 (수동 promote, INFERRED) |
| RPO | 약 24h, 백업도 함께 유실 | archive_timeout 이하(5분 설정) | 거의 0 |
| 추가 비용 | 0 | object storage 용량과 요청 비용 | VM과 디스크 1세트 추가 (약 2배, INFERRED) |
| 운영 부담 | 낮음, 안전하지 않음 | 낮음~중간 | 중간 (replica 모니터링, promote runbook) |

결정: 최소 대안을 채택한다. AC1 game day에서 복원 시간이 25분을 넘으면 warm standby를 추가한다.

## 3. 구성 요소와 버전
| 구성 요소 | 버전/설정 | 근거 등급 |
|---|---|---|
| OS | Ubuntu 24.04 LTS (가정 A1) | UNKNOWN |
| PostgreSQL | 16.x, PGDG apt 저장소, 구현 시점의 최신 minor를 apt pin으로 고정 | INFERRED. upstream 지원은 2028-11까지로 알려져 있으나 이번 세션에서 조회하지 않음 |
| pgBackRest | PGDG 패키지, 구현 시점 버전으로 고정 | UNKNOWN (버전 미확인) |
| 백업 저장소 | S3 호환 object storage, 별도 계정/버킷, versioning과 object lock 사용 | 가정 A2 |
| Snapshot | 클라우드 디스크 snapshot (provider 기능) | 가정 A3 |

## 4. 데이터 보호, 백업, 복원
- `archive_mode=on`, pgBackRest `archive-push`로 WAL을 연속 전송하고 `archive_timeout=300s`로 설정한다.
- 백업 주기: full은 주 1회, differential은 매일. 보존 기간은 full 4주(가정 A4).
- 저장소 암호화는 pgBackRest `repo1-cipher-type=aes-256-cbc`로 하고 키는 secret manager에 둔다. 버킷 SSE도 함께 사용한다.
- 같은 디스크에 저장하던 기존 pg_dump는 외부 백업이 검증될 때까지 유지하고, 그 뒤 object storage로 옮긴다(논리 백업 보조 용도).
- 복원 runbook: (1) IaC/이미지로 새 VM 생성 (2) `pgbackrest restore --type=time` 실행 (3) 검증 쿼리 (4) DNS 또는 연결 문자열 전환. 소요 시간은 AC1에서 측정한다.
- 모니터링: archive 실패, 마지막 백업 경과 시간 26h 초과, 디스크 80% 초과 시 경보를 보낸다.

## 5. 업그레이드와 rollback (minor만)
1. staging(운영 백업에서 복원한 환경)에서 대상 minor로 리허설하고 extension 호환성을 확인한다.
2. 운영 작업 직전에 pgBackRest 백업을 완료하고 디스크 snapshot을 만든다.
3. pin을 대상 버전으로 바꾸고 `apt install postgresql-16=<버전>` 실행 후 재시작한다. 다른 패키지에 대한 `apt upgrade`는 별도 창에서 수행한다.
4. 상태 검증: 연결, 핵심 쿼리, 로그.
5. Rollback: 실패하면 snapshot에서 디스크를 되돌리거나 이전 버전으로 pin을 되돌린다. 목표는 AC4.

## 6. 보안과 네트워크 정책
| 영역 | 설계 |
|---|---|
| 네트워크 | 5432 포트는 내부 API 서브넷에서만 허용(security group/방화벽). 공인 IP를 두지 않음. 관리는 bastion 또는 SSM으로만 함 |
| 인증 | `pg_hba.conf`는 `hostssl` + `scram-sha-256`, 허용 CIDR 명시. `trust` 금지 |
| TLS | 서버 인증서 적용, 클라이언트는 `sslmode=verify-full` |
| 역할 | `app_rw`(DML만), `app_ro`, `migrator`(DDL), `backup`(pgBackRest 전용). superuser는 원격 접근 금지 |
| 백업 IAM | VM 역할은 해당 버킷 prefix에 대한 put/get/list만 허용, delete 금지(보존은 lifecycle로 관리) |
| 비밀 | 비밀번호와 cipher 키는 secret manager에 두고 rotation 주기는 질문 Q4 |
| 저장 데이터 | 디스크 암호화(provider 기본 또는 CMK, 가정 A5) |

## 7. 요구사항 추적
| 요구 | 설계 항목 | 검증 |
|---|---|---|
| RTO 30분 (원문) | 4절 복원 runbook, 2절 standby 조건 | AC1 |
| RPO (제안) | WAL archiving | AC2 |
| 데이터 내구성 | 외부 저장소, object lock | AC3, AC6 |
| 안전한 업그레이드 | 5절 | AC4 |
| 접근 통제 | 6절 | AC5 |

## 8. 외부 변경과 승인
신규 버킷, IAM 역할, 방화벽 규칙, secret 생성이 필요하다. 각 변경은 담당 팀의 변경 승인을 거친 뒤 적용한다. 현재 승인 기록은 없다.

## 9. 가정
- A1: OS는 Ubuntu 24.04 LTS이다.
- A2: 다른 failure domain에 있는 S3 호환 object storage를 사용할 수 있다.
- A3: VM 플랫폼에서 디스크 snapshot을 지원한다.
- A4: 보존 기간은 4주로 충분하다.
- A5: 디스크 암호화를 사용할 수 있다.
- A6: DB 크기는 수십 GB 이하로 가정한다. 이보다 크면 30분 복원이 어렵고 standby가 필요하다.

## 10. 사용자 확인 질문
- Q1: RPO 목표와 허용 가능한 데이터 유실 시간은 얼마인가?
- Q2: 현재 DB 크기와 증가율은 어느 정도인가?
- Q3: 클라우드 또는 플랫폼, OS, 현재 PostgreSQL 16 minor 버전과 apt 저장소는 무엇인가?
- Q4: 보안 정책(암호화 키 관리, 비밀 rotation, 감사 로그) 요구사항이 있는가?
- Q5: standby 추가 비용을 승인할 수 있는가?
- Q6: 백업 보존 기간과 규제 요구가 있는가?
- Q7: 변경 승인 절차와 승인 주체는 누구인가?
