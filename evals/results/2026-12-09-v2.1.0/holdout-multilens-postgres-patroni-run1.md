# pg-ha-design.md 리뷰 결과

## 1. 판정

**REJECT** (자체 리뷰이며 독립 감사를 받지 않았고 승인이 아닙니다)

이 설계대로 구축하면 etcd 클러스터가 처음부터 만들어지지 않습니다. 업그레이드에 실패해도 롤백할 수 없습니다.

팀: 아키텍트 5명이 모두 답했습니다(platform, network, security, reliability, database). 이들이 추적한 경로 중 12건을 남기고 5건을 뺐습니다. 프로필은 `default`이고, 대상이 PostgreSQL이라 `--with database` 렌즈를 더했습니다.

## 2. 발견 사항

심각한 것부터 적었습니다. 12건 모두 개정본에 수정해 두었습니다.

| # | 등급 | 설계 위치 | 경로 | 수정 내용 |
|---|---|---|---|---|
| F01 | HIGH STUCK [G04] | 68행, 롤백 절차 | `--link` 모드에서는 16을 기동하는 순간 데이터 파일을 공유합니다. 그 뒤 standby도 재구축되므로 PG15의 깨끗한 사본이 남지 않고, 30분 안에 롤백할 수 없습니다. | 업그레이드 전에 쓰기를 `PAUSE`하고 pg-a 볼륨 스냅샷을 만듭니다. pg-c는 `nofailover`로 PG15 데이터를 보존합니다. 롤백 경로를 16 기동 전과 기동 후로 나누고 리허설합니다. 개정본 7장. |
| F02 | HIGH STUCK [G01, G06] | 80행 `etcd ↔ etcd \| TCP 2379` | 기본 거부 정책에서 etcd 피어 포트 2380이 막힙니다. 쿼럼이 형성되지 않아 Patroni가 기동하지 못합니다. | 피어 통신에 TCP 2380을 허용합니다. 8장. |
| F03 | HIGH MISS [G02, G06] | 47행 `host all app_rw,app_ro …` | `host` 규칙은 평문 연결도 받고, PgBouncer→PG 구간의 서버 측 TLS 설정도 없습니다. R3과 C02(모든 연결 TLS 강제)를 충족하지 못합니다. | `hostssl`로 바꾸고, 맨 앞에 `hostnossl all all 0.0.0.0/0 reject`를 둡니다. PgBouncer에 `server_tls_sslmode = verify-ca`를 지정합니다. 4·5장. |
| F04 | HIGH MISS [G09] | 41행, 배치 advisory lock | transaction 풀에서는 lock과 unlock이 서로 다른 서버 연결에서 실행될 수 있습니다. 락이 남아 다음 배치가 멈추거나, 반대로 중복 실행됩니다. | 배치 전용 session 모드 풀(`<db>_batch`, `pool_size=5`)을 둡니다. 4장. |
| F05 | HIGH MISS [G03, G04] | 67행, 업그레이드 4단계 | 16 기동 후 `stanza-upgrade`를 하지 않으면 `archive-push`가 실패합니다. WAL이 쌓이고 업그레이드 이후 시점으로는 PITR을 할 수 없습니다. | 기동 직후 `pgbackrest stanza-upgrade`를 실행하고 full 백업을 받습니다. 7장. |
| F06 | HIGH LOSS [G03, G05] | 29행 `synchronous_mode_strict: false` | standby가 없을 때(존 장애 중이거나 업그레이드로 재구축 중) primary가 혼자 비동기로 커밋합니다. 이때 primary 존마저 장애가 나면 커밋을 잃습니다. 두 사건이 겹쳐야 일어납니다. | `synchronous_mode_strict: true`로 바꿉니다. 3장. |
| F07 | HIGH GAP [G05] | 설계에 없음 | zone-a가 죽었을 때 앱이 zone-b PgBouncer로 옮겨 갈 VIP, LB, DNS가 설계에 없습니다. | 두 PgBouncer 앞에 존 간 내부 L4 LB를 두고 TCP 6432로 헬스체크합니다. 2·8장. |
| F08 | HIGH GAP [G02] | 설계에 없음 | Patroni REST API(8008)에 인증이 정의되어 있지 않습니다. 누가 switchover나 restart를 실행할 수 있는지 판단할 수 없습니다. | `restapi.authentication`과 인증서를 적용합니다. 3장. |
| F09 | MEDIUM GAP [G05] | 28행 `ttl: 20` | `loop_wait + 2×retry_timeout`이 30초로 ttl 20초보다 큽니다. etcd가 잠깐 지연되면 불필요한 강등과 failover가 일어날 수 있습니다. | `ttl: 30`으로 바꿉니다. 3장. |
| F10 | MEDIUM GAP [G06] | 설계에 없음 | 네트워크 표에 DNS 53과 S3로 가는 경로가 없어 WAL 보관이 성공할지 알 수 없습니다. | DNS 흐름과 S3 VPC 엔드포인트를 표에 추가합니다. 8장. |
| F11 | MEDIUM GAP [G02] | 설계에 없음 | S3 자격증명과 `cipher-pass`의 보관 위치, 백업 삭제 방지 대책이 적혀 있지 않습니다. | IAM instance role을 쓰고, `cipher-pass`는 secret manager에 둡니다. 버킷 버전 관리를 켜고 이전 버전을 14일 보존합니다. 6장. |
| F12 | MEDIUM GAP [G02] | 설계에 없음 | 감사 로그가 설계에 없어 누가 무엇을 바꿨는지 추적할 수 없습니다. | `log_connections`를 켜고 `pgaudit.log='ddl,role'`을 설정해 중앙 로그로 보냅니다. 5장. |

## 3. 요구사항 추적

요구사항과 주장 8개를 모두 추적했고, 그중 6개를 충족하지 못합니다.

- **GAP**: R1, C01
- **MISS**: R2 (F05, F06), R3 (F03, F11), R4 (F01), R5 (F02, F10), C02 (F03), C03 (F01)

**의도적으로 유지한 결정 6개**(개정본에서도 바꾸지 않았습니다):
- `use_pg_rewind` + `--data-checksums`: failover 뒤 이전 primary가 전체 재구축 없이 다시 합류할 수 있습니다.
- standby를 먼저, primary를 마지막에 중지하는 순서가 올바릅니다.
- `retention-full=2`: 주 1회 full 2개로 7일 PITR 창을 덮습니다.
- `archive_timeout: 60`: PITR RPO ≤ 5분을 충분히 만족합니다.
- 복제 연결은 이미 `hostssl`이라 TLS와 SCRAM이 강제됩니다.
- `postgres`는 `local peer`로만 접속하므로 superuser 원격 접속이 막혀 있습니다.

리뷰가 인용한 설계 행: 51행 중 21행. 나머지 30행은 리뷰에서 인용하지 않았습니다(3, 4, 8, 18–21, 25, 27, 35, 37, 38행 외 18행).

## 4. 설계 체크

Design checks: 6개 중 PASS 1, FAIL 4, 미결 1 (PASS: G10)

**실패한 설계 체크**
- G02: 앱 연결에 평문이 허용됩니다. F03에서 `hostssl`로 수정했습니다.
- G04: `--link` 이후 롤백 경로가 막힙니다. F01에서 PG15 데이터 보존 절차를 넣었습니다.
- G06: 네트워크 정책이 꼭 필요한 흐름을 막고, TLS 강제도 충족하지 못합니다. F02와 F03에서 수정했습니다.
- G09: transaction 풀에서는 세션 락이 동작하지 않습니다. F04에서 session 풀로 바꿨습니다.

**설계 단계에서 이미 실패한 구현 체크**
- G01: etcd 피어 포트가 막혀 설치가 끝나지 않습니다(F02).
- G03: 업그레이드 후 `stanza-upgrade`가 없어 WAL 보관이 실패합니다(F05).

**미결 설계 체크**
- G05: 앱 진입점이 설계에 없습니다(F07). 개정본에 LB를 넣었지만, 앱이 실제로 어떤 주소로 접속하는지 확인해야 판정할 수 있습니다.

## 5. 구현 단계 검증

G07(장애 주입으로 RTO·RPO 실측)과 G08(방화벽·IAM 변경 승인 기록)은 설계 결함이 아닙니다. 구현할 때 시험하거나 기록을 모아야 하는 항목이며, 개정본 10장 검증 표에 각각 행을 두었습니다. 보고서는 판정 하나(F09)를 MEDIUM GAP으로 조정했고, 그 내역이 `report.json`에 있습니다.

## 6. 직접 답해 주셔야 할 질문

1. 앱은 지금 PgBouncer를 어떤 주소로 찾나요? VIP, DNS, 다중 호스트 DSN 중 어느 것인가요?
2. DB 크기와 basebackup에 걸리는 시간은 얼마인가요? `synchronous_mode_strict: true`로 바꾸면 pg-b 재구축이 끝나야 쓰기가 재개됩니다. 그래서 다운타임 15분(R4) 안에 들어오는지 확인해야 합니다.
3. PgBouncer `auth_user`의 이름과 대상 DB의 이름은 무엇인가요?
4. 감사 로그를 얼마나 보존해야 하는지 요구사항이 있나요?

파일:
- 보고서: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-20822w1w/fe8e9366-8478-4919-9e03-d265409d39a7/scratchpad/report.json
- 개정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-20822w1w/fe8e9366-8478-4919-9e03-d265409d39a7/scratchpad/design-revised.md

원본 `pg-ha-design.md`는 수정하지 않았습니다. 두 파일은 세션 scratchpad에 있어 정리될 수 있으니, 보관하려면 프로젝트로 옮기세요.
