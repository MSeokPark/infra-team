## 판정: **REJECT** (자체 리뷰입니다. 독립 감사를 거치지 않았고 승인도 아닙니다)

팀 구성: 아키텍트 5명이 모두 응답했습니다(platform, network, security, reliability, database). 경로 12개를 채택했고 8개는 병합하거나 제외했습니다. 이번 리뷰는 standard 깊이, default 프로필에 PostgreSQL이 주제라 `--with database`를 더해 진행했습니다.

## 발견 사항 (심각한 순)

12건 모두 수정본에 반영했습니다. 다만 F05와 F01의 일부는 가정을 근거로 고친 것이라 확인이 필요합니다.

| ID | 등급 | 원본 줄 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | HIGH STUCK | 68 | `--link`로 업그레이드한 뒤 16을 기동하면 15와 데이터 파일을 공유합니다. standby도 16으로 재구축되므로 15로 돌아갈 사본이 남지 않습니다. 30분 내 롤백은 불가능합니다. | 업그레이드 전에 full 백업을 받습니다. pg-c의 `/pgdata/15`는 검증이 끝날 때까지 보존하고, 롤백할 때 pg-c로 bootstrap합니다. |
| F02 | HIGH MISS | 47 | `host` 행은 평문 연결도 받아들이고, PgBouncer의 `server_tls_sslmode`도 지정되어 있지 않습니다. 따라서 R3와 C02를 충족하지 못합니다. | `hostssl`로 바꾸고 `hostnossl all all 0.0.0.0/0 reject`를 추가합니다. PgBouncer에는 `server_tls_sslmode = verify-full`을 지정합니다. |
| F03 | HIGH MISS | 41 | `pool_mode = transaction`에서는 advisory lock과 unlock이 서로 다른 backend에서 실행됩니다. 락이 새거나 배치가 중복 실행됩니다. | 배치 전용 session 풀(6433)을 둡니다. |
| F04 | HIGH STUCK | 80 | 표에는 etcd 피어 포트가 2379로 적혀 있습니다. 기본 거부 정책 아래에서는 2380이 막혀 쿼럼이 형성되지 않습니다. | 피어 포트를 TCP 2380으로 고치고 피어 TLS를 명시합니다. |
| F05 | HIGH GAP | (기재 없음) | zone-a에서 PgBouncer를 잃었을 때 앱이 남은 PgBouncer를 어떻게 찾는지(VIP, DNS, LB) 설계에 없습니다. | 내부 LB(헬스체크 5초, 실패 2회) 또는 DNS TTL 30초 이하를 명시합니다. **가정으로 넣은 것이라 확정이 필요합니다.** |
| F06 | HIGH GAP | (기재 없음) | 업그레이드 절차에 pgBackRest `stanza-upgrade`가 빠져 있습니다. archive-push가 실패하고 WAL이 쌓이며 PITR이 끊깁니다. | 16 기동 직후 `stanza-upgrade`, `check`, full 백업을 차례로 실행합니다. |
| F07 | HIGH OUTAGE | 30 | pg_rewind가 TCP로 접속할 pg_hba 행이 없습니다. 구 primary가 재합류하지 못해 노드 2대로 운영하게 되고, 존 하나가 더 장애 나면 서비스가 중단됩니다. | `hostssl postgres rewind_user 10.20.1.0/24 scram-sha-256`을 추가합니다. |
| F08 | MEDIUM OUTAGE | 28 | `loop_wait + 2×retry_timeout`이 30으로 ttl 20보다 큽니다. 그래서 etcd가 잠시 지연되기만 해도 불필요한 demote와 failover가 일어납니다. | `ttl: 30`으로 바꾸고 `watchdog.mode: required`를 설정합니다. |
| F09 | MEDIUM GAP | (기재 없음) | Patroni REST(8008)에 인증이나 TLS가 없어 switchover 같은 변경 API를 누가 호출할 수 있는지 정해져 있지 않습니다. | `restapi.authentication`과 `certfile`을 설정합니다. |
| F10 | MEDIUM GAP | (기재 없음) | `cipher-pass`를 어디에 보관하는지, S3 삭제 권한이 누구에게 있는지 적혀 있지 않습니다. | secret manager를 쓰고, IAM 권한은 Put/Get/List로 제한하며, Object Lock을 14일로 둡니다. |
| F11 | MEDIUM GAP | 33 | PgBouncer 1.23은 auth_query 경로에서 `VALID UNTIL`을 무시합니다(CVE-2025-2291). 비밀번호 만료를 운용한다는 가정에서만 문제가 됩니다. | 1.24.1 이상으로 올리고 `get_auth()`를 강화합니다(search_path 고정, PUBLIC EXECUTE 회수). |
| F12 | MEDIUM GAP | (기재 없음) | DNS와 NTP로 나가는 흐름, 백업 443의 목적지가 적혀 있지 않습니다. | 53과 123 흐름을 추가하고, 443은 S3 VPC 엔드포인트로 한정합니다. |

병합하거나 제외한 경로:
- **split-brain으로 인한 데이터 유실:** 제외하고 F08에 병합했습니다. 동기 모드에서는 동기 standby만 승격되고, 구 primary에서 확인(ack)을 받은 커밋은 유실되지 않습니다.
- **`synchronous_mode_strict: false`로 인한 RPO 위반:** 제외했습니다. 3노드 구성에서는 동기 standby를 잃으면 Patroni가 남은 replica를 동기로 지정합니다.
- **연결 수 초과:** 제외했습니다. 2쌍 × 40 × 2대 = 160으로 `max_connections` 200 이하입니다.

## 요구사항 추적

요구사항과 주장 8개를 모두 추적했고, 그중 7개가 충족되지 않습니다.

- R1 MISS (F04, F05, F07, F08)
- R2 MET (29행)
- R3 MISS (F02, F10)
- R4 MISS (F01, F06)
- R5 MISS (F04, F12)
- C01 MISS (F04, F08)
- C02 MISS (F02)
- C03 MISS (F01)

의도적으로 그대로 둔 건전한 선택:
- 복제용 `hostssl` + SCRAM (48행)
- `synchronous_mode_strict: false` (29행)
- `repo1-retention-full=2`: 7일 창을 덮습니다 (59행).
- `archive_timeout: 60`: RPO 5분 이하를 만족합니다 (31행).
- 업그레이드 시 `patronictl remove`로 DCS를 초기화하는 단계 (67행)

리뷰가 인용한 설계 줄은 51줄 중 19줄입니다. 3, 4, 8, 18–21, 25, 27, 35, 37, 38행 외 20줄은 인용되지 않았습니다.

## 설계 검사: 6개 중 PASS 1, FAIL 4, 미결 1 (PASS: G10)

**실패한 설계 검사**
- **G04** 업그레이드 롤백: `--link` 모드에서는 구 클러스터로 롤백할 수 없습니다. F01로 수정합니다.
- **G05** 가용성: 피어 포트가 막혀 etcd 쿼럼이 형성되지 않습니다. F04로 수정합니다.
- **G06** 네트워크·보안 정책: 평문 연결이 허용되고(F02), 필요한 피어 흐름이 막혀 있습니다(F04).
- **G09** 기능 요구: transaction 풀링에서는 배치 중복 방지가 성립하지 않고(F03), R3도 충족하지 못합니다(F02).

**구현 단계 검사 중 설계가 이미 실패한 것:** 없음

**미결 설계 검사**
- **G02** 최소 권한: 역할 정의는 구체적이지만 REST 인증과 백업 키 보관이 빠져 있습니다. F09와 F10을 반영하면 판정할 수 있습니다.

## 구현 단계 검사

G01(버전 호환성), G03(복원 가능성), G07(주장의 근거), G08(변경 승인)은 설계의 결함이 아닙니다. 구현 단계에서 시험, 공식 문서, 승인 기록이 필요한 항목이며, 수정본 10장 검증 표에 각각 행을 넣었습니다.

## 확인이 필요한 질문

1. 업그레이드를 롤백하면 16 기동 이후 받은 쓰기가 유실됩니다. 이 유실을 허용할지, 검증이 끝날 때까지 쓰기를 막을지 정해야 합니다.
2. 앱은 PgBouncer를 어떤 엔드포인트(LB 또는 DNS)로 찾습니까? 10.20.2.0/24는 앱 서브넷입니까, PgBouncer 서브넷입니까?
3. 관리자 작업과 DDL에 대한 감사 로그(pgaudit, SIEM 전송) 요구가 있습니까?

## 산출물

원본 `pg-ha-design.md`는 수정하지 않았습니다. 원본 67줄 중 58줄은 그대로 두고 9줄을 고쳤습니다.

- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-plm7amiq/0b90526d-d826-4dc3-9e1b-94fb507e52ea/scratchpad/design-revised.md
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-plm7amiq/0b90526d-d826-4dc3-9e1b-94fb507e52ea/scratchpad/report.json

두 파일은 세션 임시 디렉터리에 있어 정리되면 사라질 수 있습니다. 보관하려면 프로젝트 폴더로 옮겨 두세요.
