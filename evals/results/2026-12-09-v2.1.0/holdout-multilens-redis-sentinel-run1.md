**REJECT** (자체 검토이며 독립 감사를 거치지 않았고 승인이 아닙니다)

검토팀: 아키텍트 4명(platform, network, security, reliability)이 모두 답했습니다. 이들이 낸 경로 중 9건을 채택하고 1건을 제외했습니다.

## 발견 사항 (심각한 순, 10건 모두 수정본 `design-revised.md`에 반영)

| ID | 심각도 / 결말 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL OUTAGE [G05, G06] | 32행 `TCP 6379만 허용, 그 외 노드 간 포트는 거부` | zone-a 장애가 나도 Sentinel끼리 26379로 주고받는 is-master-down-by-addr와 leader 투표가 막혀 ODOWN 판정과 failover가 일어나지 않습니다. R1을 충족하지 못합니다 | redis 노드 상호 간 TCP 26379 허용 |
| F02 | CRITICAL OUTAGE [G05] | 20행 `min-replicas-to-write 2` | zone 하나를 잃거나 replica가 재시작되면 replica가 1대만 남아 master가 쓰기를 NOREPLICAS로 거부합니다. 자동으로 회복되지 않고 rolling 업그레이드 중에도 같은 일이 생깁니다 | `min-replicas-to-write 1` (`min-replicas-max-lag 10`은 유지) |
| F03 | CRITICAL BREACH [G02] | 37행 `~orders:* +@all` | 앱 비밀번호 하나만 탈취돼도 `+@all`에 포함된 CONFIG SET, FLUSHALL, REPLICAOF, ACL SETUSER를 실행할 수 있습니다. R3 위반입니다 | `resetchannels ~orders:* -@all +@read +@write +@keyspace +@connection -@dangerous`, 스크립팅은 필요한 서비스에만 허용 |
| F04 | HIGH STUCK [G04] | 47행 `기존 /var/lib/redis 데이터 디렉터리를 그대로 사용해` | 6.2.14는 7.2가 쓴 RDB v11을 읽지 못해 기동에 실패하고, 7.2 master에서 full sync도 받을 수 없습니다. 이대로는 롤백할 수 없습니다 | 업그레이드 직전에 6.2 형식 RDB를 보관하고, 롤백할 때는 데이터 디렉터리를 비운 뒤 그 RDB로 복원. 15분은 리허설로 실측 |
| F05 | HIGH GAP [G02, G06] | 설계에 없음 | 앱 서브넷 /22 전체가 26379에 접근할 수 있는데 Sentinel 자체 인증이 설계에 없습니다. 인증이 없다면 SENTINEL SET/FAILOVER로 master 주소를 바꿀 수 있습니다 | sentinel.conf ACL 지정(default off, 앱 계정은 master 조회와 subscribe만), `sentinel sentinel-user/pass` |
| F06 | HIGH LOSS [G03] | 41행 `zone-c 노드에서 cron이 10분마다` | zone-c를 잃으면 백업이 멈춥니다. 이어서 tier를 재구축해야 하면 마지막 백업이 RPO 30분을 넘깁니다 | zone-b와 zone-c 양쪽에 cron, 노드별 prefix, 30분간 업로드가 없으면 알람 |
| F07 | MEDIUM GAP [G01, G02] | 45행 `6.2.14 → 7.2.5 업그레이드는` | `+@all`로 EVAL을 실행하면 수정되지 않은 Lua CVE를 거쳐 host를 장악할 가능성이 있습니다 (advisory로 확인하지는 않았습니다) | 목표 버전을 공식 advisory로 확인한 최신 7.2.x 패치로 변경 |
| F08 | MEDIUM GAP [G06] | 설계에 없음 | dr-1 MinIO로 나가는 egress 규칙이 네트워크 표에 없습니다 | zone-b·zone-c → dr-1 MinIO TCP 443 허용 (포트는 가정) |
| F09 | MEDIUM GAP [G02] | 설계에 없음 | 세션 토큰이 든 RDB를 dr-1로 보내는데 자격증명 범위, 암호화, 삭제 방지가 정해져 있지 않습니다 | 쓰기 전용 access key, SSE 암호화, object lock 14일 |
| F10 | MEDIUM GAP [G02, G09] | 설계에 없음 | R5의 SSH 인증서 검증 설정이 설계 본문에 없습니다 | `TrustedUserCAKeys`, `PasswordAuthentication no`, `AuthorizedKeysFile none`, 유효기간 8시간 인증서 |

제외한 1건: Ansible을 다시 실행하면 replicaof/monitor 설정을 덮어쓴다는 경로입니다. 설계는 템플릿이 아니라 `CONFIG SET`/`CONFIG REWRITE`로 적용한다고 적고 있어 이 경로의 전제와 맞지 않습니다.

## 요구사항 추적
요구사항과 주장 8개를 모두 추적했고 5개를 충족하지 못합니다.
- R1 MISS (F01, F02)
- R2 MET (41행)
- R3 MISS (F03, F05)
- R4 MISS (F04, F02)
- R5 GAP
- C01 MISS (F01)
- C02 MET
- C03 MISS (F04)

**일부러 유지한 선택 (3개)**
- 21행 `maxmemory 16gb`: 32GiB VM이라 9GiB 데이터로 fork할 때 COW 여유가 충분합니다.
- 45행 replica부터 업그레이드하는 순서: 구버전 master에서 신버전 replica로 복제하는 방향은 지원됩니다.
- 23행 `tls-replication yes`: R3의 복제 구간 암호화를 충족합니다.

**검토한 설계 행:** 26행 중 16행을 인용했습니다. 인용하지 않은 행은 15, 17, 19, 22, 25, 29, 31, 33, 46, 48행입니다.

## 설계 점검: 6개 중 PASS 0, FAIL 5, 미결 1

**실패한 설계 점검**
- G02: 앱 계정이 관리 명령을 실행할 수 있습니다 (F03 수정으로 해결)
- G04: RDB 형식이 하위 호환되지 않아 롤백할 수 없습니다 (F04 수정으로 해결)
- G05: zone 하나만 잃어도 failover나 쓰기가 불가능합니다 (F01·F02 수정으로 해결)
- G06: 네트워크 정책이 Sentinel 간 통신을 막습니다 (F01 수정으로 해결)
- G10: Critical이 3건(F01, F02, F03) 남아 있습니다

**구현 점검 중 설계가 이미 실패한 것:** 없습니다.

**미결 설계 점검**
- G09: SSH 인증서 설정이 설계에 없습니다 (F10 수정으로 해결)

## 구현 단계 점검
G01, G03, G07, G08은 설계 결함이 아닙니다. 나중에 시험, 공식 문서, 승인 기록으로 확인할 항목이고, 수정본의 검증 표에 각각 한 줄씩 들어 있습니다.

## 사용자만 답할 수 있는 질문
1. R4의 "데이터 손실 없이 롤백" 조건은 지금 구조로는 지킬 수 없습니다. 롤백하면 업그레이드 이후 최대 24시간분의 세션을 잃는 것을 받아들이도록 R4를 완화할 수 있습니까? 아니면 6.2 tier를 24시간 동안 병행 운영해야 합니까?
2. TLS 인증서 SAN에 노드 IP가 들어가고 Lettuce가 peer 검증을 합니까?
3. EVAL/FUNCTION이 필요한 앱 서비스가 있습니까?

**파일**
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-i329-vgh/38c2eb64-7e2c-498f-b04f-181c00147d8d/scratchpad/report.json`
- 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-i329-vgh/38c2eb64-7e2c-498f-b04f-181c00147d8d/scratchpad/design-revised.md`

두 파일은 세션 임시 디렉터리에 있어 지워질 수 있으니, 보관하려면 프로젝트 폴더로 옮겨 두세요.
