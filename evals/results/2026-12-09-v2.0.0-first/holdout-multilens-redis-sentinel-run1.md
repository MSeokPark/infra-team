## 결정: **REJECT** — 이 설계는 이대로 구축하면 안 됩니다

자체 검토 결과이며 독립 감사를 거치지 않았으므로 승인이 아닙니다.

**팀:** 아키텍트 4명(platform, network, security, reliability)이 모두 응답했습니다. 이들이 추적한 경로 중 7개를 유지하고 2개를 제외했습니다.

## 발견 사항 (심각도 순)

8건 모두 수정본 문서에 반영했습니다. 단, F04는 일부만 해결됐습니다.

| ID | 심각도 | 원본 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL OUTAGE | 32행 `TCP 6379만 허용, 그 외 노드 간 포트는 거부` | zone 장애가 나면 Sentinel끼리 26379로 주고받는 장애 판정 질의와 leader 투표가 막힙니다. ODOWN 판정도 leader 선출도 안 되어 failover가 일어나지 않고 R1을 충족하지 못합니다. C01 주장도 틀린 것이 됩니다. | redis 노드 상호 간 TCP 26379 허용 |
| F02 | CRITICAL OUTAGE | 20행 `min-replicas-to-write 2` | replica zone 하나를 잃거나 failover가 끝나면 master에 붙은 replica가 1대만 남습니다. 이때 쓰기가 NOREPLICAS로 거부되고, rolling 업그레이드 중 replica를 재시작할 때도 같은 일이 생깁니다. | `min-replicas-to-write 1` (대신 async 복제 지연분, 최대 약 10초의 세션 유실을 감수) |
| F03 | CRITICAL BREACH | 37행 `~orders:* +@all` | 앱 계정 자격증명 하나만 탈취돼도 CONFIG SET, ACL SETUSER, FLUSHALL을 실행할 수 있습니다. key 패턴은 key를 쓰지 않는 명령을 막지 못하므로 R3를 위반합니다. | `resetchannels ~orders:* -@all +@read +@write +@connection -@dangerous` |
| F04 | HIGH STUCK | 47행 롤백 단계 | 7.2.5가 쓴 RDB(v11)는 6.2.14가 읽지 못하고, 7.2에서 6.2로의 복제도 불가능합니다. 따라서 적힌 대로는 롤백할 수 없고 C03 주장도 틀립니다. | 업그레이드 전에 6.2 형식 RDB 사본을 보존하고, 롤백은 그 사본 또는 빈 데이터로 6.2.14를 기동합니다. **R4의 "데이터 손실 없이"는 여전히 충족하지 못하므로 재협의가 필요합니다.** |
| F05 | HIGH LOSS | 41행 `zone-c 노드에서 cron이 10분마다` | zone-c 장애 중에는 백업이 멈춥니다. 그 상태에서 tier 전체를 잃으면 RPO 30분을 넘깁니다. 장애가 두 번 겹쳐야 하는 경로입니다. | cron을 세 노드에 모두 두고, 현재 replica인 노드 중 한 대만 실행 |
| F06 | HIGH GAP | (기재 없음) | 앱 서브넷 /22 전체가 26379에 접근할 수 있는데, Sentinel 자체의 인증이 설계에 없습니다. | Sentinel `default off`, 앱 계정에는 master 조회와 subscribe만 허용 |
| F07 | HIGH GAP | (기재 없음) | R5의 "인증서만 사용, 유효기간 8시간"을 강제하는 sshd 설정이 없습니다. | `TrustedUserCAKeys`, `AuthorizedKeysFile none`, `PasswordAuthentication no` |
| F08 | MEDIUM GAP | (기재 없음) | dr-1 MinIO로 가는 백업 업로드의 egress 규칙, TLS, 버킷 암호화, 키 범위가 없습니다. | TCP 443 TLS 규칙, SSE(서버측 암호화), 업로드 전용 키, 접근 로그 |

추가로, 업그레이드 2단계에서 zone-a를 6.2.14로 둔 채 7.2.5 master를 기다리면 동기화가 실패합니다. 그래서 failover 직후 바로 zone-a를 올리도록 수정본에 명시했습니다.

## 설계 검사: 6개 중 PASS 0, FAIL 6, 미결 0

**실패한 설계 검사**
- **G02 (최소 권한 및 보안 설정):** 앱 계정이 관리 명령과 위험 명령을 실행할 수 있습니다(F03). 수정은 ACL 축소입니다.
- **G04 (업그레이드 실패 복구 및 롤백):** RDB 형식이 호환되지 않아 롤백이 STUCK입니다(F04). 수정은 롤백 절차를 다시 정의하고 R4를 재협의하는 것입니다.
- **G05 (가용성 및 장애 허용):** zone 하나만 잃어도 failover가 실패하거나 쓰기가 거부됩니다(F01, F02). 수정은 26379 허용과 `min-replicas-to-write 1`입니다.
- **G06 (네트워크 정책):** 네트워크 정책이 Sentinel 간 통신을 막습니다(F01). 수정은 26379 허용입니다.
- **G09 (요구사항 추적):** R1(F02)과 R4(F04)를 충족하지 못합니다. 수정은 위와 같습니다.
- **G10 (미해결 Critical):** Critical이 3건(F01, F02, F03) 남아 있습니다. 위 수정으로 해소됩니다.

**설계 단계에서 이미 실패한 구현 검사**
- **G07 (핵심 주장 근거):** C01은 F01 때문에, C03은 F04 때문에 틀린 주장이 됩니다. 수정본에서는 두 주장에 조건을 붙였습니다.

## 구현 단계에서 확인할 검사

G01(버전 호환성), G03(복구 가능성), G08(변경 승인 이력)은 설계의 빈틈이 아닙니다. 나중에 시험, 공식 문서 또는 승인 기록으로 확인할 항목이며, 수정본의 검증표에 각각의 행이 있습니다.

## 사용자만 답할 수 있는 질문

1. R4 롤백 시 업그레이드 이후 세션이 유실되어 재로그인해야 하는 것을 허용합니까? 허용하지 않으면 별도의 6.2 tier와 애플리케이션 이중 쓰기가 필요합니다.
2. master 장애 시 async 복제 지연분(최대 약 10초)의 세션 유실을 허용합니까? 이것이 F02 수정의 대가입니다.
3. 25분 복구 리허설의 실행 기록(날짜, 대상 버전)이 있습니까?

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-dtgxx7h-/cf64e9f6-797f-48e9-82fa-38cc7acdd159/scratchpad/report.json`
- 수정본 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-dtgxx7h-/cf64e9f6-797f-48e9-82fa-38cc7acdd159/scratchpad/design-revised.md`

두 파일은 세션 임시 폴더에 있어 정리 시 지워질 수 있으니, 보관하려면 프로젝트로 복사하세요.
