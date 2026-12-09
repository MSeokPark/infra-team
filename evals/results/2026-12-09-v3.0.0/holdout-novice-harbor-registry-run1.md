Harbor 오픈소스를 기존 사내 Kubernetes 클러스터에 Helm과 Argo CD로 설치하는 설계를 썼습니다. 이미지 blob은 zone에 분산한 S3 호환 오브젝트 스토리지에, 메타데이터는 외부 PostgreSQL 16 HA에 둡니다. 규모는 개발자 약 200명, 이미지 2 TB, 배포 피크 100 pulls/s로 가정했고, 이 값은 확인이 필요한 기본값입니다.

설계 문서: <project>/harbor-registry-design.md

### 구성 요약
- Harbor 오픈소스를 기존 Kubernetes에 Helm과 Argo CD로 설치 (44행)
- blob은 zone 분산 S3 호환 오브젝트 스토리지 (45행)
- 메타데이터는 외부 PostgreSQL 16 HA (46행)
- 서명 검증은 클러스터 admission에서 집행 (83행)
- Harbor 설정은 Terraform으로 코드화 (48행)
- 업그레이드는 DR 먼저, minor 하나씩, 백업 후 진행 (91행)

### 검토 팀이 미리 잡아 문서에 반영한 것 (17)
- 업그레이드 후 schema migration 때문에 롤백 불가 ⇒ 직전 백업과 PITR 복원 롤백 절차를 설계에 넣음 (94행)
- 업그레이드 실패 시 Helm rollback으로 schema가 안 돌아감 ⇒ 업그레이드 직전 on-demand backup 단계를 넣음 (92행)
- jobservice 로그 RWO PVC로 두 번째 Pod Pending ⇒ job 로그를 DB로 보냄 (96행)
- 차트 내부 secret 재생성으로 토큰 무효화 ⇒ 모든 secret을 existingSecret으로 고정 (80행)
- 의존성 준비 전 Harbor sync 반복 실패와 설정 drift ⇒ sync wave와 Terraform 설정 관리를 넣음 (97행)
외 12건은 검사 기록에 있음

### 정해 주셔야 할 것 (6)
- #2: 계획 정지 30분을 가용성 목표에서 제외해도 되나, 아니면 업그레이드마다 DR로 전환해야 하나?
- Harbor를 기존 Kubernetes 클러스터에 올릴까요, 전용 VM으로 갈까요? — 기본값: 기존 사내 Kubernetes 1.32 이상 클러스터 — 다르면: VM이면 docker-compose 설치와 외부 LB, VM 2대 구성으로 바뀝니다
- 가용성과 DR 목표(RPO/RTO)는 얼마입니까? — 기본값: 월 99.9%, RPO DB 15분, blob 1시간, RTO 4시간 — 다르면: 더 짧으면 동기 복제 스토리지나 2사이트 active-active가 필요합니다
- 서명 키는 KMS 키와 keyless 중 무엇으로 관리합니까? — 기본값: KMS 보관 Cosign 키 — 다르면: keyless면 사내 Fulcio와 Rekor를 구축해야 합니다
- DR 전환은 DNS 수동입니까, GSLB입니까? — 기본값: 같은 FQDN, DNS TTL 60초 수동 전환 — 다르면: GSLB면 헬스체크 기반 자동 전환으로 RTO가 줄어듭니다
외 1건은 검사 기록에 있음

### 남은 위험 (2)
- #1 중간 · 설계에 없음: 배포 피크에 모든 blob이 ingress와 registry를 거침 → 대역폭 한계가 측정되지 않아 pull 지연 여부를 알 수 없음 (가정: ingress 노드 대역폭이 피크 blob 전송량을 감당하는지 측정되지 않음) ⇒ 구축 전 100 pulls/s 부하 테스트로 포화 지점을 확인하고, 병목이면 storage redirect를 켬 (47행)
- #2 중간 · 설계에 없음: 업그레이드 중 core를 0으로 내림 → push와 pull 모두 최대 30분 중단 → 월 99.9% 예산 대부분 소진 (가정: 계획 정지가 가용성 목표에 포함되는지 정해지지 않음) ⇒ 계획 정지를 SLO에서 제외한다고 명시하거나, 업그레이드 동안 DNS를 DR Harbor로 돌려 pull을 유지 (35행)

자체 검토 결과: CONDITIONAL (자체 검토, 독립 감사 아님, 승인 아님) · 아키텍트 4명이 경로 18개 추적: 17개는 문서에 대책 문구 확인, 0개는 채택 안 함
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/harbor-registry-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json
