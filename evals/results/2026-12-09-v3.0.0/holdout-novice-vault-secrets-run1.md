사내 서비스 30~50개, 환경 3개(dev/stg/prod), 200 req/s 미만을 가정하고, 기존 Kubernetes 위에 Vault Community Edition 3노드 클러스터(Raft 저장소, zone마다 1노드)를 두는 설계를 만들었습니다. 봉인 해제(unseal)는 클라우드 KMS로 자동화하고, 앱에는 Vault Secrets Operator로 시크릿을 전달합니다. 규모·SLO·KMS 사용 여부는 모두 기본값이라 아래 질문에 답해 주셔야 확정됩니다.

설계 문서: <project>/vault-secrets-design.md

### 구성 요약
- Vault CE를 K8s 위 3 voter Raft로 zone마다 1개 배치 (32행)
- 클라우드 KMS auto-unseal, 키 삭제 보호 (34행)
- 앱 전달은 VSO, prod 고민감 시크릿은 Agent Injector (35행)
- 워크로드 인증은 Kubernetes auth, 와일드카드 금지 (65행)
- 백업은 1시간 snapshot, 다른 리전, object lock 30일 (86행)
- 설정과 정책은 Terraform과 GitOps (37행)

### 검토 팀이 미리 잡아 문서에 반영한 것 (14)
- 업그레이드 후 Raft 다운그레이드 불가로 롤백 불가 ⇒ 직전 snapshot과 쓰기 동결로 복원 경로가 있음 (78행)
- 노드 교체 시 사라진 Raft peer 처리 미정 ⇒ autopilot으로 정리 (45행)
- VSO 업그레이드 시 CRD skew ⇒ CRD 선적용 (82행)
- Terraform bootstrap의 root token 잔존 ⇒ bootstrap 직후 폐기 (62행)
- vault 네임스페이스 NetworkPolicy 부재 ⇒ default-deny와 허용 목록 명시 (48행)
외 9건은 검사 기록에 있음

### 정해 주셔야 할 것 (5)
- 퍼블릭 클라우드 KMS를 쓸 수 있습니까, 아니면 온프레미스입니까? — 기본값: 클라우드 KMS auto-unseal — 다르면: 온프레미스면 별도 Transit Vault로 unseal하고, HSM이 필수면 Enterprise가 필요합니다.
- 가용성 SLO와 RPO·RTO 목표는 얼마입니까? — 기본값: 가용성 99.9%, RPO 1시간, RTO 1시간 — 다르면: 더 엄격하면 snapshot 주기를 줄이고 Vault 전용 클러스터나 5 voter로 올립니다.
- Enterprise 라이선스(BSL 상용 조건 포함)를 검토할 수 있습니까? — 기본값: Community Edition — 다르면: Enterprise면 네임스페이스로 팀을 격리하고 DR 복제를 씁니다.
- 대상 K8s 버전, zone별 노드 수, CNI의 egress NetworkPolicy 지원 여부는? — 기본값: 지원 버전, zone당 노드 2개 이상, egress 지원 — 다르면: zone당 노드가 하나면 5 voter, egress 미지원이면 보안그룹으로 제어합니다.
- Vault on-call을 어느 팀이 맡습니까? — 기본값: 플랫폼팀 — 다르면: 알림 경로와 runbook 소유자를 바꿉니다.

### 남은 위험 (3)
- #1 중간 · 설계에 없음: Vault 전체 중단이 4시간을 넘음 → 동적 DB 자격증명 갱신 실패 → 만료 후 앱의 DB 접속 중단 (가정: Vault 전체 중단이 목표 RTO 1시간을 넘어 4시간 이상 지속됨) ⇒ TTL 4시간 유지, 중단 2시간 시점 경보, 장기 중단 시 KV 비상 정적 계정으로 전환하는 runbook 단계 추가 (71행)
- #2 중간 · 설계에 없음: KMS 장애 중 Pod 2개가 재시작됨 → 두 Pod 모두 unseal 실패 → quorum 상실로 Vault 중단 (가정: KMS 장애와 동시에 두 번째 Pod 재시작이 일어남) ⇒ KMS 오류율 경보, KMS 장애 중 노드 drain·업그레이드 금지를 runbook에 명시 (96행)
- #3 중간 · 설계에 없음: 앱 네임스페이스 secrets get 권한 보유자 → 동기화된 K8s Secret 조회 → Vault 정책을 우회해 시크릿 열람 (가정: 앱 네임스페이스에 secrets get 권한을 가진 사람이나 서비스 계정이 존재함) ⇒ prod 고민감 시크릿은 Agent Injector로 파일 주입, secrets get 권한 분기별 점검 (35행)

### 아직 확인되지 않은 것 (1)
- 필수 기능 및 운영 요구 추적: 사용자의 필수 기능·운영 요구가 아직 확정되지 않음

자체 검토 결과: CONDITIONAL (자체 검토, 독립 감사 아님, 승인 아님) · 아키텍트 4명이 경로 17개 추적: 14개는 문서에 대책 문구 확인, 0개는 채택 안 함 · 조정된 판정 3건, 검사 기록에 있음
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/vault-secrets-design.md`로 다시 검토한다.
