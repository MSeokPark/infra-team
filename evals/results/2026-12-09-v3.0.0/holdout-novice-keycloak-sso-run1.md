사용자 약 1,000명, 사내 웹서비스 10~30개 규모로 Keycloak 26.x 3노드와 PostgreSQL 16 이중화(Patroni + etcd)로 SSO를 설계했습니다. 인증은 OIDC를 기본으로 하고 SAML은 레거시 앱에만 쓰며, 계정은 사내 AD에서 읽기 전용으로 연동합니다. 규모, VM 기반 배포, 복구 목표 같은 수치는 정해 주시지 않은 부분이라 기본값으로 두었고, 아래 질문으로 확정이 필요합니다.

설계 문서: <project>/keycloak-sso-design.md

### 구성 요약
- Keycloak 26.x 커뮤니티판 3노드 active-active, 임베디드 Infinispan (34행)
- OIDC 코드 플로우 + PKCE 기본, SAML은 레거시 앱만 (33행)
- PostgreSQL 16 이중화, Patroni와 etcd 3노드 (36행)
- 관리 호스트를 분리하고 관리자 서브넷에서만 접근 (49행)
- AD 읽기 전용 페더레이션 (21행)
- Git 기반 구성 관리 (38행)

### 검토 팀이 미리 잡아 문서에 반영한 것 (12)
- minor 업그레이드 후 이전 이미지로 롤백 불가 ⇒ 직전 백업 복원과 이전 digest 기동을 롤백 절차로 명시 (86행)
- 신·구 버전 캐시 혼재 rolling 업그레이드 ⇒ 호환성 확인 후에만 rolling (82행)
- config-cli 버전 불일치와 콘솔 drift ⇒ 버전 고정과 야간 diff로 차단 (75행)
- VIP 우회로 Keycloak 직접 접속해 관리 콘솔 노출 ⇒ 호스트 방화벽 기본 차단과 관리 호스트 분리 (56행)
- Patroni 장애조치 후 JDBC가 옛 primary를 가리킴 ⇒ 다중 호스트 primary 지정 URL (53행)
외 7건은 검사 기록에 있음

### 정해 주셔야 할 것 (5)
- 배포 기반이 VM입니까, Kubernetes입니까? — 기본값: VM과 Podman, systemd — 다르면: Kubernetes면 Keycloak Operator와 CloudNativePG로 바꾸고 방화벽 대신 NetworkPolicy를 씁니다
- 목표 가용성과 복구 목표(SLO, RPO, RTO)는 얼마입니까? — 기본값: SLO 99.9%, RPO 5분, RTO 1시간 — 다르면: 더 엄격하면 두 번째 데이터센터와 원격 standby가 필요합니다
- AD 도메인 컨트롤러는 몇 대이며, AD 장애 시 로그인 불가를 허용합니까? — 기본값: DC 2대 이상, 허용 — 다르면: DC가 1대면 AD 장애가 곧 전사 로그인 장애입니다
- 사내 secret 저장소(Vault 등)가 있습니까? — 기본값: 사내 Vault — 다르면: systemd credentials 암호화 파일로 주입합니다
- 감사 로그 보존 기간 규정과 업그레이드 시 허용 다운타임은? — 기본값: 보존 1년, minor 업그레이드 시 최대 15분 — 다르면: 무중단이 필수면 blue/green 업그레이드로 자원이 두 배 듭니다

### 남은 위험 (2)
- #1 중간 · 설계에 없음: 데이터센터 전체 장애 → Keycloak과 DB가 함께 중단 → 백업에서 재구축해야 하며 1시간 복구 목표를 넘길 수 있음 (가정: 가정한 가용성 요구는 노드 단위 장애만 다루고, 사이트 전체 장애는 범위 밖) ⇒ 사이트 장애도 막아야 하면 standby DB와 Keycloak 노드를 두 번째 데이터센터에 배치
- #2 중간 · 설계에 없음: AD DC 두 대가 모두 장애 → 페더레이션 사용자 로그인 불가 → 관리자 break-glass만 동작 (가정: DC 두 대가 동시에 장애나는 두 번째 이벤트) ⇒ AD 장애 시 로그인 불가를 허용 위험으로 기록하고 LDAP 연결 실패 알림과 런북 단계를 추가 (65행)

자체 검토 결과: CONDITIONAL (자체 검토, 독립 감사 아님, 승인 아님) · 아키텍트 4명이 경로 14개 추적: 12개는 문서에 대책 문구 확인, 0개는 채택 안 함 · 조정된 판정 1건, 검사 기록에 있음
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/keycloak-sso-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json
