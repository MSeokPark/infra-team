## 결정: **REJECT**

자체 리뷰이므로 독립 감사도 승인도 아닙니다. 아키텍트 4명(platform, network, security, reliability)이 모두 답했습니다. 그들이 추적한 경로 8개를 모두 채택했고 버린 것은 없습니다.

## 발견 사항 (심각한 순, 원본 설계 줄 기준)

8건 모두 수정 설계 문서에 반영했습니다. 다만 F04는 R4 요구 자체와 충돌하는 부분이 남아 있습니다.

- **F01 CRITICAL OUTAGE [G05, G06], 32행**: 노드 간 정책이 `TCP 6379만 허용, 그 외 노드 간 포트는 거부`입니다. zone-a가 장애 나면 남은 두 Sentinel이 서로의 26379에 연결하지 못합니다. 그래서 ODOWN 합의와 leader 선출이 안 되고 failover가 일어나지 않습니다. 4명 모두 짚은 문제입니다. R1을 어기고, C01(zone 하나를 잃어도 자동 failover 가능)과도 모순됩니다.
  - 수정: redis 노드 상호 간 TCP 26379(TLS)를 허용합니다. 수정본 43행에 반영했습니다.
- **F02 CRITICAL OUTAGE [G05], 20행**: replica가 2대뿐인데 `min-replicas-to-write 2`입니다. zone 하나가 장애 나거나 replica를 재시작하면 master가 NOREPLICAS로 쓰기를 거부합니다. failover 뒤에도 남는 replica가 1대라 쓰기가 다시 멈추고, rolling 업그레이드 중에도 같은 일이 생겨 R4의 30초 조건도 지키지 못합니다.
  - 수정: `min-replicas-to-write 1`로 바꿉니다. 수정본 31행에 반영했습니다.
- **F03 CRITICAL BREACH [G02, G06], 37행**: 앱 ACL이 `~orders:* +@all`입니다. 앱 비밀번호 하나만 탈취되면 FLUSHALL, CONFIG SET, ACL SETUSER, SHUTDOWN을 실행할 수 있습니다. 이런 명령은 key 인자가 없어서 `~orders:*` 제한을 받지 않습니다. R3 위반입니다.
  - 수정: `resetchannels ~orders:* -@all +@read +@write +@connection -@admin -@dangerous`로 바꿉니다. 수정본 49행에 반영했습니다.
- **F04 HIGH STUCK [G04, G09], 47행**: 롤백 절차가 기존 `/var/lib/redis`를 그대로 쓰라고 합니다. 하지만 7.2.5가 쓴 RDB(v11)는 6.2.14가 읽지 못해 기동에 실패하고, 롤백이 끝나지 않습니다.
  - 수정: 업그레이드 전에 6.2 RDB를 보존해 두고, 롤백할 때 그 RDB로 기동합니다. 수정본 67행에 반영했습니다.
  - 남는 문제: 업그레이드 이후 쓰인 세션은 이 방법으로 잃습니다. 그래서 R4의 "데이터 손실 없이" 조건은 여전히 충족되지 않고, 사용자 결정이 필요합니다.
- **F05 HIGH GAP [G02], 설계에 언급 없음**: 앱 서브넷 /22 전체가 Sentinel 26379에 접근할 수 있는데, Sentinel 자체의 인증과 ACL이 정해져 있지 않습니다. 이 경로는 Sentinel이 무인증이라는 가정 위에 있습니다.
  - 수정: Sentinel의 `default` 계정을 off로 두고, 앱에는 조회와 구독 명령만 줍니다. Sentinel끼리는 `sentinel-user`와 `sentinel-pass`로 상호 인증합니다. 수정본 51행에 반영했습니다.
- **F06 MEDIUM GAP [G06]**: zone-c에서 dr-1 MinIO로 가는 백업 egress가 네트워크 표에 없습니다.
  - 수정: TCP 443 경로를 표에 추가했습니다(포트는 가정). 수정본 45행입니다.
- **F07 MEDIUM GAP [G03], 41행**: 백업 cron이 zone-c 한 곳에만 있습니다. zone-c가 장애 나면 백업이 멈추는데, 이를 감시하거나 대신 실행할 노드가 없습니다.
  - 수정: 업로드가 30분 지연되면 경보를 내고, zone-c 장애 시 zone-b replica에서 같은 cron을 실행합니다. 수정본 59행에 반영했습니다.
- **F08 MEDIUM GAP [G02]**: 감사 로그가 설계에 없습니다.
  - 수정: `ACL LOG`와 bastion SSH 인증서 사용 기록을 SIEM으로 모읍니다. 수정본 53행에 반영했습니다.

## 설계 검사: 6개 중 PASS 0, FAIL 6, 미결 0

**실패한 설계 검사**
- **G02**: 앱 계정이 서버 관리 명령을 실행할 수 있습니다(F03). 수정: 위 ACL로 바꿉니다.
- **G04**: RDB가 하위 호환되지 않아 롤백이 끝나지 않습니다(F04). 수정: 6.2 RDB를 보존하고 롤백 리허설을 합니다.
- **G05**: zone 하나만 잃어도 failover나 쓰기 재개가 안 됩니다(F01, F02). 수정: 26379를 허용하고 `min-replicas-to-write 1`로 바꿉니다.
- **G06**: 노드 간 정책이 Sentinel 통신을 막고, 앱 계정 권한이 과합니다(F01, F03). 수정: F01과 F03의 수정을 적용합니다.
- **G09**: R4의 무손실 롤백 요구를 충족하지 못합니다(F04). 수정: R4를 고칠지, 무손실 역이관을 설계할지 결정해야 합니다.
- **G10**: Critical이 3건(F01, F02, F03) 남아 있습니다. 수정: 위 세 가지를 반영합니다.

**설계가 이미 실패한 구현 검사**: 없습니다.

**미결 설계 검사**: 없습니다.

## 구현 단계 검사

G01, G03, G07, G08은 나중에 시험, 문서, 승인 기록으로 확인할 항목이며 설계 결함이 아닙니다. 각각 수정본의 검증 표에 행을 두었습니다.

## 사용자만 답할 수 있는 질문

1. 롤백 때 업그레이드 이후 세션을 잃어도 됩니까? 괜찮다면 R4를 고치면 되고, 아니면 key 단위 무손실 역이관 경로를 설계해야 합니다.
2. dr-1 MinIO로 가는 경로와 방화벽, 그리고 백업 업로드 자격증명의 권한 범위와 암호화는 어느 팀이 관리합니까?

**파일**
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-o62m8u3k/0825f1cb-b0c7-4634-a739-d74513fedba0/scratchpad/report.json
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-o62m8u3k/0825f1cb-b0c7-4634-a739-d74513fedba0/scratchpad/design-revised.md

둘 다 세션 scratch 폴더에 있어 정리될 수 있으니, 보관하려면 프로젝트로 옮겨 주세요.
