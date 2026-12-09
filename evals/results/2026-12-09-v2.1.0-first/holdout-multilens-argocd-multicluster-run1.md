## 판정: **REJECT** (셀프 리뷰이며 독립 감사나 승인이 아닙니다)

- 범위: review 모드, depth는 standard, profile은 Argo CD 멀티 클러스터 설계라서 kubernetes로 정했습니다.
- 팀: architect 4명(platform, network, security, reliability)이 모두 답했습니다. 이들이 찾은 경로 중 12개를 finding으로 남기고 3개는 뺐습니다(합쳤거나 개정본에서 직접 고쳤습니다).

## Findings (심각한 순서)

12건 모두 개정본에 고쳐 두었습니다.

| # | 등급 | 설계 줄 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL BREACH | 37 `default` AppProject(sourceRepos와 destinations가 `*`) | team-a 사용자가 `team-a-x`라는 앱을 만들어 대상을 `team-b-*`나 cluster-scoped 리소스로 지정할 수 있습니다. RBAC가 앱 이름만 보기 때문에 R3의 팀 격리가 깨집니다. | 팀마다 AppProject를 둡니다. destinations는 팀 namespace, clusterResourceWhitelist는 빈 목록, RBAC는 `team-a/*`처럼 project 단위로 줍니다. |
| F02 | CRITICAL LOSS | 45 허브의 `local-path` PVC 백업 | 허브가 통째로 사라지면 백업도 같이 사라집니다. 복원할 원본이 없어 R2와 C02를 지킬 수 없습니다. | 허브 밖 object storage(다른 region, versioning)에 매시 저장하고, 분기마다 복원 리허설을 합니다. |
| F03 | CRITICAL OUTAGE | 21 controller 1개, StatefulSet | controller가 있는 노드가 죽으면 Pod가 Terminating 상태에 멈춰 다시 만들어지지 않습니다. 배포 기능이 5분 넘게 멈춰 R1을 어깁니다. | `tolerationSeconds: 30`으로 두고, 장애 노드를 3분 안에 자동 정리합니다(Node 삭제 또는 out-of-service taint). PDB도 둡니다. |
| F04 | HIGH MISS | 51 `argocd app rollback` | auto-sync가 켜진 앱에서는 Argo CD가 rollback을 거부합니다. R4와 C03을 지킬 수 없습니다. | 롤백은 Git revert PR을 merge하는 방식으로 바꿉니다. |
| F05 | HIGH MISS | 30 hub `10.64.0.0/15` | 이 대역에 prod-b의 `10.65.0.0/16`이 들어 있습니다. 대역이 겹치면 VPC peering이 안 되므로 prod-b에 배포할 수 없습니다(R5). | hub를 `10.64.0.0/16`으로 줄입니다. 안 되면 prod-b를 옮깁니다. |
| F06 | HIGH GAP | 37 스포크 SA token | 권한 범위, 만료, 회전이 정의되어 있지 않습니다. | 최소 권한 ClusterRole을 주고 token을 90일마다 회전합니다. |
| F07 | MEDIUM GAP | (설계에 없음) | 감사 로그가 없습니다. | Argo CD 감사 이벤트와 스포크 API audit log를 중앙에 1년 보관합니다. |
| F08 | MEDIUM GAP | 52 CRD를 먼저 적용 | Argo CD 업그레이드가 실패했을 때 되돌리는 절차가 없습니다. | 업그레이드 전에 export를 받아 두고, 실패하면 이전 chart로 `helm rollback`합니다. |
| F09 | MEDIUM GAP | 45 export 저장 | export 안의 자격증명이 노드 디스크에 평문으로 남습니다. | KMS로 암호화하고 백업 role만 쓸 수 있게 합니다. |
| F10 | MEDIUM GAP | 15 v2.12.6 / K8s 1.29 | 두 버전 모두 upstream 지원이 끝났고, 스포크 버전은 적혀 있지 않습니다. | 지원되는 Argo CD 3.x와 Kubernetes로 바꾸고, chart 버전과 digest를 고정하고, 클러스터별 버전 표를 둡니다. |
| F11 | MEDIUM GAP | 26 SG가 허브 노드 서브넷만 허용 | Pod IP에서 나가는 호출이나 다른 서브넷에 만든 새 허브의 호출이 막힐 수 있습니다. | SG는 허브 VPC CIDR 전체를 허용하고, 새 허브도 같은 VPC에 만듭니다. |
| F12 | MEDIUM GAP | 41 cluster generator | cluster Secret을 지우거나 다시 등록하면 prune이 스포크 워크로드를 지울 수 있습니다. | `preserveResourcesOnDeletion: true`를 설정합니다. |

## 요구사항 추적

- 8개 중 7개를 충족하지 못합니다. R1–R5, C02, C03이 MISS이고, C01만 충족합니다.
- 의도적으로 유지한 선택:
  - ingress에서 TLS를 종료하는 방식은 R3이 요구하는 범위에 맞습니다.
  - 동기화 주기 `timeout.reconciliation: 180s`면 R4의 5분 안에 동기화가 시작됩니다.
  - `stg-a`에 먼저 배포하고 30분 관찰하는 단계적 배포를 유지했습니다.
  - 로컬 `admin`을 비활성화하는 설정을 유지했습니다.
- 리뷰가 인용한 설계 줄은 27줄 중 19줄입니다. 인용하지 않은 줄은 17, 20, 22, 28, 31–33, 49입니다.

## 설계 점검: PASS 0/9, FAIL 8, 미결 1

**실패한 설계 점검**
- G02, G06, P-K8S-02: F01 때문입니다. 팀별 AppProject로 고칩니다.
- G04: F04 때문입니다. Git revert로 롤백합니다.
- G05: F02, F03 때문입니다.
- G09: F05의 CIDR 중첩 때문입니다.
- G10: CRITICAL 3건이 남아 있습니다.
- P-K8S-03: F02, F03으로 제어면과 데이터 복구가 실패합니다.

**설계 단계에서 이미 실패한 구현 점검**
- G03: 백업이 허브와 같은 장애 도메인에 있습니다(F02). 외부 object storage로 옮겨야 합니다.

**미결 설계 점검**
- P-K8S-01: 스포크 버전이 적혀 있지 않습니다. 클러스터 표에 버전을 채워야 합니다.

## 구현 단계에서 확인할 점검

G01, G07, G08은 설계 결함이 아닙니다. 나중에 테스트, 공식 문서, 승인 기록으로 확인해야 하며, 개정본의 검증 표에 각 행을 넣어 두었습니다.

## 사용자만 답할 수 있는 질문

1. hub-1 VPC를 이미 `10.64.0.0/15`로 만들었나요? 그렇다면 prod-b를 `10.67.0.0/16`처럼 다른 대역으로 옮길 수 있나요?
2. 긴급 revert PR에도 2인 승인이 필요한가요? 그렇다면 10분 안에 롤백한다는 목표와 양립할 수 있나요?
3. 스포크 ServiceAccount에 허용할 최소 권한 범위와, 감사 로그 보관 기간 요구사항은 무엇인가요?

## 파일
- 보고서: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-060j7g22/1529a0b5-38aa-4c45-8873-8588a18e972b/scratchpad/report.json
- 개정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-060j7g22/1529a0b5-38aa-4c45-8873-8588a18e972b/scratchpad/design-revised.md
