VM 2대로 시험해 볼 수 있는 Stage 1 Nexus 저장소 설계를 만들었습니다. VM1에서 Nexus Community Edition과 nginx를 운영하고 VM2는 매일 백업을 받아 두는 구성이며, 사용자 50명 이하·컴포넌트 수만 개 규모를 기본값으로 잡았습니다. 이중화는 일부러 뺐습니다. 운영 단계로 넘어갈 때 VM2를 대기 서버로 전환하는 경로를 함께 적었습니다.

설계 문서: <project>/nexus-package-repo-design.md

### 구성 요약
- Docker Compose로 Nexus CE를 digest 고정 이미지로 실행
- Stage 1은 내장 H2, 운영 전환 때 PostgreSQL 검토
- hosted와 proxy blob store를 나눠 hosted만 백업
- nginx가 TLS를 맡고 Nexus는 loopback에만 바인딩
- VM1은 운영, VM2는 백업 보관소
- 로컬 사용자와 익명 접근 비활성화, LDAP는 Stage 2

### 설계에 미리 반영한 위험 (15)
- 업그레이드 후 H2 마이그레이션으로 롤백 불가 ⇒ 업그레이드 직전 전체 사본과 롤백 절차를 문서에 넣음
- 업그레이드 실패 시 되돌릴 절차 없음 ⇒ 롤백 절차와 잃는 쓰기를 문서에 명시함
- CE 사용량 한도 초과로 쓰기 제한 ⇒ 설치 버전을 모르는 사용자 사실이라 질문으로 옮기고 감시를 넣음
- VM1 교체 시 설정 재현 불가 ⇒ 설정과 생성 스크립트를 git에 보관함
- upstream egress 정책 미기재 ⇒ 도메인 allowlist를 흐름 표에 넣음
외 10건도 모두 문서에 반영됨

### 정해 주셔야 할 것 (5)
- hosted에 올린 사내 산출물을 최대 몇 시간까지 잃어도 되고, 장애 후 몇 시간 안에 복구되어야 하나요? — 기본값: RPO 24시간, RTO 4시간 — 다르면: 더 짧으면 백업을 하루 여러 번 돌리거나 Stage 2 standby를 먼저 구축
- VM1과 VM2가 같은 물리 호스트나 같은 스토리지를 쓰나요? — 기본값: 서로 다른 호스트와 스토리지 — 다르면: 같다면 한 번의 장애로 원본과 백업을 함께 잃으므로 백업 사본을 다른 스토리지에 먼저 둬야 함
- 설치할 Nexus 버전과, CE 사용량 한도를 감수할 수 있는지요? — 기본값: 설치 시점 최신 3.x CE — 다르면: 한도를 넘을 규모면 처음부터 Pro 라이선스나 다른 제품을 검토
- VM1의 인터넷 접속에 사내 outbound proxy를 꼭 거쳐야 하나요? — 기본값: upstream으로 HTTPS 직접 접속 — 다르면: Nexus HTTP proxy 설정과 egress 규칙을 proxy 기준으로 바꿈
- 사내 CA와, 개발 PC·CI runner에 CA를 배포하는 기존 수단이 있나요? — 기본값: 사내 CA가 인증서를 발급하고 수동 배포 — 다르면: 자체 CA를 만들고 배포 스크립트를 직접 운영

### 다음 단계와 보안 강화 (6)
- Stage 2: VM2를 매일 복원하는 warm standby로 전환
- Stage 2: 백업 사본 한 벌을 다른 스토리지에 보관
- Stage 2: LDAP 연동과 MFA가 되는 인증 프록시
- Stage 2: 백업 암호화
- Stage 3: CE 한도 근접 시 Pro, PostgreSQL, HA 검토
- Stage 3: 악성 upstream 패키지 대비 SCA 도구 도입

### 남은 위험 (2)
- #1 중간 · 설계에 없음: 관리자 CIDR 안의 단말에서 관리자 비밀번호 탈취 → CE에는 MFA가 없음 → 권한·저장소 설정 변경 (가정: 공격자가 관리자 CIDR 안의 단말을 이미 장악함) ⇒ Stage 2에서 LDAP 연동과 MFA가 되는 인증 프록시를 앞에 두고, 그 전까지 관리자 비밀번호를 90일마다 교체
- #2 중간 · 설계에 없음: upstream에 악성 패키지 게시 → proxy가 그대로 캐시 → 사내 빌드에 유입 (가정: 외부 공격자가 공개 레지스트리에 악성 버전을 게시함) ⇒ Stage 3에서 SCA 도구를 CI에 붙이고, 그 전까지 lockfile과 버전 고정을 빌드 규칙으로 둠

### 아직 확인되지 않은 것 (1)
- 필수 가용성 및 장애 허용 요구: 가용성 목표가 사용자에게 확인되지 않은 기본값

팀 검토(아키텍트 4명이 경로 16개 추적): 자체 검토이며 독립 감사나 승인이 아님 (CONDITIONAL)
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/nexus-package-repo-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json
