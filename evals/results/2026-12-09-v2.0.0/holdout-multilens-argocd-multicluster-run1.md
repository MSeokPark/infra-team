## 결정: **REJECT**: 이 설계는 이대로 구축하면 안 됩니다

이 결과는 자체 검토입니다. 독립 감사를 거치지 않았고, 승인을 뜻하지도 않습니다.

팀: 아키텍트 4명이 모두 답했습니다(platform, network, security, reliability). 이들이 추적한 경로 중 8개를 finding으로 남기고 5개는 뺐습니다. 범위는 `kubernetes` 프로필과 `standard` 깊이입니다.

## Findings (8건, 가장 심각한 것부터)
8건 모두 수정 설계 문서에 반영했습니다.

| ID | 등급·결말 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL BREACH [G02, G06, P-K8S-02] | 37행 `default` AppProject(sourceRepos와 destinations가 `*`) | team-a 사용자가 `team-a-x`라는 Application을 만들고 destination을 `team-b-*`나 `kube-system`으로 지정할 수 있습니다. RBAC는 앱 이름만 보고, default 프로젝트는 모든 destination을 허용합니다. 따라서 R3(팀 namespace 밖 배포 금지)를 지키지 못합니다. | 팀별 AppProject `team-a`/`team-b`를 만들고 destinations를 각 팀 namespace로 제한합니다. `clusterResourceWhitelist: []`, sourceRepos는 팀 저장소만 허용, RBAC는 `team-a/*`로 바꿉니다. `default` 프로젝트는 비웁니다. (수정본 53행) |
| F02 | CRITICAL LOSS [G03, G07] | 45행 `local-path` PVC `argocd-backup` | 허브 클러스터나 PVC가 있던 노드를 잃으면 export 파일도 함께 사라집니다. import할 원본이 없으므로 R2의 RTO 60분과 RPO 1시간을 지킬 수 없습니다. | export를 허브 밖 object storage에 매시 업로드합니다(별도 계정·리전, versioning, 7일 lifecycle). 복원 리허설은 분기마다 합니다. (63행) |
| F03 | CRITICAL OUTAGE [G05] | 21행 controller 1개, StatefulSet, sharding 없음 | controller가 있던 노드가 죽으면 Pod는 300초 뒤 evict되지만 Terminating 상태에 멈춥니다. StatefulSet은 이 Pod를 다른 노드에 다시 만들지 않으므로 R1(5분 이내 재개)을 놓칩니다. | not-ready/unreachable toleration을 `tolerationSeconds: 30`으로 줄입니다. 노드가 60초 이상 NotReady이면 `out-of-service` taint를 자동으로 걸어 Pod를 재생성합니다. (33행) |
| F04 | HIGH STUCK [G04, G07] | 51행 `argocd app rollback` | 모든 앱이 automated sync라서 Argo CD가 rollback을 거부합니다. 수동으로 되돌려도 selfHeal이 Git 상태로 되돌리므로 R4의 10분 롤백이 불가능합니다. | 롤백을 `main`에 대한 `git revert` PR로 정의합니다. (69행) |
| F05 | HIGH MISS [G09] | 30행 `hub-1 \| 10.64.0.0/15` | hub의 `/15` 대역이 prod-b의 `10.65.0.0/16`을 포함합니다. VPC peering은 겹치는 CIDR을 거부하므로 허브가 prod-b API에 닿지 못하고 R5와 R4를 지키지 못합니다. | hub를 `10.64.0.0/16`으로 줄입니다. hub VPC가 이미 구축됐다면 prod-b를 `10.67.0.0/16`으로 옮깁니다. (46행) |
| F06 | HIGH GAP [G02] | 45행 `argocd admin export` | export에는 cluster Secret 토큰과 저장소 자격증명이 들어 있는데, 설계에 백업의 암호화와 접근 통제가 없습니다. | 백업을 KMS로 암호화합니다. 버킷 쓰기는 백업 SA 하나, 읽기는 복구 역할 하나로 제한합니다. (63행) |
| F07 | HIGH GAP [G04, P-K8S-03] | 52행 업그레이드 절차 | 허브가 하나라 Argo CD 업그레이드가 실패하면 모든 스포크의 배포가 멈추는데, 되돌리는 절차가 없습니다. | 업그레이드 직전에 export하고, 실패하면 `helm rollback`과 이전 CRD 재적용으로 되돌립니다. 스테이징 허브에서 먼저 리허설합니다. (71행) |
| F08 | HIGH GAP [G06] | 설계에 없음 | 누가 sync나 rollback을 실행했는지 남는 감사 기록이 없습니다. | 허브와 스포크의 API audit log, Argo CD 서버 로그를 SIEM으로 보내 90일 보관합니다. (55행) |

finding으로 남기지 않은 경로 5개는 이렇게 처리했습니다.
- **예비 허브 서브넷:** 새 허브가 다른 서브넷에 생기면 스포크 SG에 막힙니다. F02에 합쳤고, 수정본에 예비 서브넷을 미리 등록하는 내용을 넣었습니다.
- **DNS·egress·ingress 노출 범위:** 질문 5로 남겼습니다.
- **스포크 SA 토큰의 권한 범위:** MEDIUM이라 finding 상한(8건)에 걸려 뺐습니다. 구현할 때 팀 namespace용 Role로 제한하는 것을 권합니다.

## 설계 검사: 0/9 PASS, 7 FAIL, 2 open

**실패한 설계 검사**
- G02, G06, P-K8S-02: F01, 팀별 AppProject로 격리합니다.
- G04: F04, git revert 롤백으로 바꿉니다.
- G05: F03, controller 재스케줄 자동화를 넣습니다.
- G09: F05, CIDR 중복을 없앱니다.
- G10: Critical 3건(F01, F02, F03)이 남아 있습니다.

**설계가 이미 실패하는 구현 검사**
- G03: 백업이 허브와 같은 장애 범위 안에 있습니다(F02).
- G07: 주장 C02는 F02로, C03은 F04로 반증됩니다. C01에는 근거가 없습니다. 수정 후 리허설로 다시 증명해야 합니다.

**아직 판단할 수 없는 설계 검사**
- P-K8S-01: 스포크의 Kubernetes 버전과 버전 차이가 적혀 있지 않습니다. 설계에 명시해야 합니다.
- P-K8S-03: PDB와 drain 정책이 없었습니다. 수정본에 `maxUnavailable: 1` PDB와 한 번에 노드 1대씩 drain하는 규칙을 넣었습니다.

## 구현 단계 검사
G01(버전 호환성)과 G08(외부 변경 승인)은 설계 결함이 아닙니다. 구현할 때 공식 문서나 승인 기록으로 확인할 항목이고, 수정 문서의 검증 표에 행이 있습니다. 다만 Argo CD v2.12와 Kubernetes 1.29는 2026-12 기준으로 지원이 끝났을 가능성이 커서 먼저 확인해야 합니다.

## 답이 필요한 질문
1. hub-1 VPC가 이미 `10.64.0.0/15`로 만들어져 있습니까? 그렇다면 hub와 prod-b 중 어느 쪽 대역을 바꿀 수 있습니까?
2. 스포크 3개의 Kubernetes 버전은 무엇입니까?
3. 긴급 롤백용 revert PR에 1인 승인 예외를 허용합니까?
4. OIDC 그룹을 `role:team-a`/`role:team-b`에 어떻게 매핑합니까?
5. Git 호스트는 사내에 있습니까, 외부 SaaS입니까? 허브 ingress는 internal LB 뒤에만 둡니까?

## 파일
- 리포트: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cr4eogq0/2bb0e796-2f12-4672-a1a2-a79820fa8e04/scratchpad/report.json
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-cr4eogq0/2bb0e796-2f12-4672-a1a2-a79820fa8e04/scratchpad/design-revised.md

두 파일 모두 세션 임시 폴더에 있어 정리되면 사라집니다. 보관하려면 프로젝트로 옮겨야 합니다.
