# Redis Sentinel 세션 tier 설계 리뷰

## 판정: **REJECT**
이 판정은 자체 리뷰 결과입니다. 독립 감사를 거치지 않았으므로 승인으로 볼 수 없습니다.

장애 하나만 나도 R1, R3가 깨지는 Critical 결함이 3건 있습니다. 세 건 모두 수정본에 고쳐 두었습니다.

팀 구성: 아키텍트 4명(platform, network, security, reliability)이 모두 응답했습니다. 이들이 추적한 경로 가운데 12개를 채택하고 5개는 다른 항목에 병합하거나 조정했습니다.

## 발견 사항 (심각한 순, 12건 모두 수정본에 반영)

| ID | 등급 | 원본 줄 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL OUTAGE | 32 `TCP 6379만 허용, 그 외 노드 간 포트는 거부` | zone-a master 장애 → Sentinel끼리 26379로 주고받는 장애 판정 투표(is-master-down-by-addr)가 막힘 → 장애 확정(ODOWN)과 leader 선출이 안 됨 → **failover가 일어나지 않음** | 노드 사이 TCP 26379 허용 |
| F02 | CRITICAL OUTAGE | 20 `min-replicas-to-write 2` | zone 하나 장애 또는 replica 재시작 → 붙어 있는 replica가 1대만 남음 → 기존 master와 승격된 master 모두 **쓰기 거부** (R1, R4 위반) | `min-replicas-to-write 1` |
| F03 | CRITICAL BREACH | 37 `~orders:* +@all` | 앱 계정 하나가 탈취되면 `CONFIG SET`, `ACL SETUSER`, `FLUSHALL`, `SHUTDOWN`을 실행할 수 있음 (R3 위반) | `-@all +@read +@write +@connection -@dangerous -@admin -@scripting` |
| F04 | HIGH STUCK | 47 `/var/lib/redis` 그대로 롤백 | 6.2.14는 7.2가 쓴 RDB v11을 읽지 못함. 7.2 master에서 6.2 replica로 full sync도 안 됨 → **롤백 불가** (R4, C03 미충족) | 업그레이드 전에 6.2 형식 RDB를 보관해 두고, 롤백은 그 RDB를 복원하는 절차로 바꿈. R4 재합의 필요 |
| F05 | HIGH GAP | 기술 없음 | 앱 서브넷에서 26379로 접속 가능 → Sentinel 자체 인증이 설계에 없음 → `SENTINEL SET`이나 `FAILOVER`로 master 주소를 조작할 수 있음 | Sentinel끼리 상호 인증, 앱에는 조회 전용 Sentinel 계정 |
| F06 | HIGH LOSS | 41 `zone-c 노드에서 cron이` | zone-c가 사라지면 백업이 멈추고, 이어서 tier 전체를 잃으면 RPO 30분을 넘김 | 세 노드 모두에 cron을 두고 살아 있는 replica 한 대가 올림. 백업이 20분보다 오래되면 알림 |
| F07 | MEDIUM GAP | 45 `7.2.5` | 7.2.5 이후 패치된 Lua 취약점이 있을 수 있음 (공식 advisory로 확인하지 않음) | 공식 advisory 기준 최신 7.2.x로 고정 |
| F08 | MEDIUM GAP | 41 MinIO | 백업 egress 경로와 MinIO 자격증명 범위, 암호화, 삭제 방지가 설계에 없음 | TCP 443 행 추가, PutObject 전용 키, 서버 측 암호화(SSE), object lock 14일 |
| F09 | MEDIUM GAP | 기술 없음 | Sentinel을 언제 업그레이드하는지 정해져 있지 않음 | redis와 같은 단계에서 올리고 `SENTINEL CKQUORUM`으로 확인 |
| F10 | MEDIUM GAP | 48 `CONFIG SET` | Ansible 템플릿과 Sentinel이 다시 쓰는 `replicaof` 설정이 어긋날 수 있음(drift). 노드 교체 절차가 없음 | 템플릿에서 해당 설정 제외, `SENTINEL RESET` 교체 runbook 작성 |
| F11 | MEDIUM GAP | 기술 없음 | 인증서 SAN이 정해져 있지 않음 → failover 후 TLS 재연결이 실패할 수 있음 | SAN에 노드 IP 3개 명시 |
| F12 | MEDIUM GAP | 기술 없음 | R5의 SSH CA 설정과 감사 로그(ACL LOG, bastion 세션 기록)가 설계에 없음 | sshd는 `TrustedUserCAKeys`만 신뢰하고, 로그는 중앙으로 전송 |

## 요구사항 추적
요구사항과 주장 8개를 모두 추적했고, 그중 5개가 충족되지 않습니다.

- **R1:** MISS (F01, F02)
- **R2:** MET (41행)
- **R3:** MISS (F03, F05)
- **R4:** MISS (F04, F02, F09)
- **R5:** GAP
- **C01:** MISS
- **C02:** MET
- **C03:** MISS

**위험해 보여도 의도적으로 유지한 선택 (5개):**
- quorum 2: zone 하나를 잃어도 과반이 유지됩니다(26379를 열었을 때).
- `default off`
- `tls-auth-clients no`: ACL 인증이 강제되므로 클라이언트 인증서가 없어도 됩니다.
- replica를 먼저 올리는 업그레이드 순서
- `maxmemory 16gb`: fork 여유가 충분합니다.

**리뷰가 인용한 원본 줄:** 26줄 중 18줄 (인용하지 않은 줄: 15, 17, 22, 25, 29, 31, 33, 46)

## 설계 체크: 6개 중 PASS 0, FAIL 5, 미결 1

**실패한 설계 체크**
- **G02:** F03. 앱 계정이 관리 명령을 실행할 수 있습니다.
- **G04:** F04. RDB v11은 다운그레이드할 수 없어 롤백이 안 됩니다.
- **G05:** F01, F02. zone 하나만 장애가 나도 failover나 쓰기가 불가능합니다.
- **G06:** F01, F03. 네트워크 정책이 Sentinel 통신을 막고, ACL이 R3를 위반합니다.
- **G10:** Critical이 3건 남아 있습니다.

**설계가 이미 실패한 구현 체크:** 없음

**미결 설계 체크**
- **G09:** R5의 SSH 인증서 통제가 설계에 없습니다. F12대로 고치면 판단할 수 있습니다.

## 구현 단계 검증
G01, G03, G07, G08은 나중에 시험, 공식 문서, 승인 기록으로 확인할 항목이고 설계 결함은 아닙니다. 각 항목의 시험 방법과 통과 기준은 수정본의 검증 표에 넣어 두었습니다.

수정본에서 고치지 못한 부분이 하나 있습니다. 46행(2단계)에 아직 `7.2.5`가 남아 있어 F07의 버전 고정과 맞지 않습니다. 반영할 때 같이 고쳐 주세요.

## 직접 답해 주셔야 할 질문
1. R4의 "데이터 손실 없이 롤백"을 "업그레이드 이후 쓰인 세션은 잃어도 됨"으로 완화할 수 있나요? 아니면 롤백 없이 7.2에서 고쳐 나가는 방식(roll-forward)만 허용할까요?
2. 앱이 `EVAL`/Lua나 Pub/Sub를 실제로 쓰나요? 쓴다면 F03의 `-@scripting`을 조정해야 합니다.
3. dr-1 MinIO의 주소는 무엇이고, redis 노드의 기본 egress 정책은 무엇인가요?
4. SSH CA 발급 주체, 감사 로그 보관 기간, 백업·failover 알림을 받을 on-call 담당자는 누구인가요?

## 파일
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-y1ycd0u9/bd19a2c1-2d24-485c-b47d-2fbdb43c2c1f/scratchpad/report.json
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-y1ycd0u9/bd19a2c1-2d24-485c-b47d-2fbdb43c2c1f/scratchpad/design-revised.md

두 파일 모두 세션 scratchpad에 있어 정리되면 사라질 수 있으니, 보관하려면 프로젝트로 옮겨 두세요.
