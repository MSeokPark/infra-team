## 판정: **REJECT**
자체 검토 결과이며, 독립 감사를 거치지 않았으므로 승인이 아닙니다.

검토팀: 아키텍트 5명(platform, network, security, reliability, database)이 모두 응답했습니다. 이들이 찾은 경로 중 9건을 채택했고 1건은 다른 경로에 병합하며 뺐습니다. 프로필은 `default`이고, Redis 데이터 계층이라 `--with database`를 추가했습니다.

## 발견 사항 (심각한 순서, 10건 모두 수정본에 반영)

| ID | 등급 / 결말 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL / OUTAGE | 32행 "TCP 6379만 허용, 그 외 노드 간 포트는 거부" | zone-a 장애가 나도 Sentinel끼리 26379로 주고받는 `is-master-down-by-addr`와 leader 투표가 막힙니다 → ODOWN 판정이 나지 않아 failover가 일어나지 않음 → 쓰기 중단. R1과 C01이 성립하지 않습니다 | 노드 간 TCP 26379 허용 |
| F02 | CRITICAL / OUTAGE | 20행 `min-replicas-to-write 2` | zone 하나를 잃거나 업그레이드 중 replica를 재시작하면 연결된 replica가 1대만 남음 → master가 쓰기를 거부 → R1과 R4 미충족 | `min-replicas-to-write 1`, `min-replicas-max-lag 10` |
| F03 | CRITICAL / BREACH | 37행 `~orders:* +@all` | app-orders 비밀번호를 탈취하면 `CONFIG SET`, `ACL SETUSER`, `REPLICAOF`, `FLUSHALL`, `SHUTDOWN`을 실행할 수 있음 → tier 전체를 바꾸거나 지울 수 있어 R3 위반 | `resetchannels ~orders:* -@all +@read +@write -@dangerous -@admin` |
| F04 | HIGH / STUCK | 47행 "기존 `/var/lib/redis` 데이터 디렉터리를 그대로 사용해…" | 7.2.5가 쓴 RDB(v11)는 6.2.14가 읽지 못하고, 7.2 master에서 6.2 replica로 복제도 안 됨 → 롤백을 끝낼 수 없음 → C03 미충족 | 업그레이드 직전 6.2 형식 RDB를 dr-1에 보관하고, 롤백은 그 RDB로 6.2.14를 재구축 (R4와 충돌하므로 승인 필요) |
| F05 | HIGH / LOSS | 41행 "zone-c 노드에서 cron이 10분마다" | zone-c를 잃으면 백업이 멈춤 → 그 뒤 tier 전체까지 잃으면 RPO 30분 초과 | cron을 세 노드에 두고, Sentinel이 replica로 보고하는 노드 한 대만 실행 |
| F06 | HIGH / GAP | 기재 없음 | 앱 서브넷 전체가 26379에 접근 가능한데 Sentinel 인증이 기재되지 않음 → `SENTINEL SET/FAILOVER`로 master를 바꿀 수 있음 (가정: Sentinel에 인증 없음) | Sentinel ACL 적용. 앱 계정에는 `get-master-addr-by-name`, `subscribe` 등만 허용 |
| F08 | HIGH / GAP | 기재 없음 | Ansible 관리 계정, MinIO 자격 증명, 감사 로그가 없음 → 누가 변경했는지 추적 불가 | `ops-admin` 계정 분리, MinIO 쓰기 전용 키와 SSE, `ACL LOG`와 SSH 로그 90일 보관 |
| F07 | MEDIUM / GAP | 기재 없음 | 백업을 올리는 dr-1 MinIO로의 egress 규칙이 없음 | 노드 3대 → dr-1 MinIO TCP 443(TLS) 규칙 추가 |
| F09 | MEDIUM / GAP | 기재 없음 | 경보, on-call, 복구 runbook이 없음 | 백업 지연, `NOREPLICAS`, `+switch-master` 경보와 runbook 명시 |
| F10 | MEDIUM / GAP | 기재 없음 | R5의 8시간 SSH 인증서 제어와 Ansible 접속 경로가 설계 본문에 없음 | bastion 경유, sshd `TrustedUserCAKeys`로 8시간 인증서만 허용 |

reliability가 F04를 LOSS·CRITICAL로 분류했지만 STUCK·HIGH로 병합했습니다. 롤백은 끝나지 못한 상태에서 멈추고, 데이터를 버리는 것은 운영자가 따로 해야 하는 행동이기 때문입니다.

## 요구사항 추적
- 추적한 요구사항과 주장 8개 중 5개가 충족되지 않았습니다.
  - R1 MISS (F01, F02)
  - R2 MET
  - R3 MISS (F03, F06)
  - R4 MISS (F04, F02)
  - R5 GAP
  - C01 MISS
  - C02 MET
  - C03 MISS
- **의도적으로 유지한 선택 (5개):**
  - quorum 2인 Sentinel 3대
  - `tls-auth-clients no` + ACL 인증
  - `maxmemory 16gb`에 VM 32GiB (fork 여유)
  - replica부터 올리는 업그레이드 순서
  - 앱 서브넷에서 세 노드 모두에 6379와 26379로 접근 가능
- **검토가 인용한 설계 행:** 26행 중 18행. 인용하지 않은 행은 15, 17, 22, 25, 29, 33, 46, 48행입니다.

## 설계 점검: 6개 중 PASS 0, FAIL 5, 미결 1

**실패한 설계 점검**
- G02: 앱 계정이 관리 명령과 파괴 명령을 실행할 수 있습니다 (F03).
- G04: 롤백이 STUCK으로 끝납니다 (F04).
- G05: 26379 차단과 `min-replicas-to-write 2` 때문에 zone 하나만 잃어도 쓰기가 멈춥니다 (F01, F02).
- G06: 노드 간 정책이 Sentinel 합의를 막습니다 (F01).
- G10: Critical이 3건 있습니다 (F01, F02, F03).

**설계가 이미 실패한 구현 점검**
- G01: 6.2가 7.2 RDB를 읽지 못해 롤백 시 버전 호환이 깨집니다 (F04).

**미결 설계 점검**
- G09: R5 제어와 on-call·runbook이 설계에 없습니다 (F09, F10). 수정본에 추가했지만 on-call 소유 팀은 아직 정해지지 않았습니다.

## 구현 단계 점검
G03, G07, G08은 설계 결함이 아닙니다. 나중에 시험, 문서, 승인 기록으로 확인할 항목이며, 수정본 끝의 검증 표에 각각 행을 만들었습니다.

## 사용자만 답할 수 있는 질문
1. R4의 "데이터 손실 없이"를 "롤백할 때 업그레이드 이후의 세션 유실 허용(RPO 30분 이내)"으로 완화해도 될까요? 완화할 수 없다면 7.2에서 6.2로 논리 복제하는 별도 롤백 설계가 필요합니다.
2. 이 tier의 on-call 소유 팀과 SSH CA 서명 주체는 누구인가요?

## 산출물
- 수정 설계: <scratch>/design-revised.md
- 리포트: <scratch>/report.json

두 파일 모두 임시 폴더에 있어 정리되면 사라질 수 있습니다. 보관하려면 프로젝트 폴더로 옮기세요.
