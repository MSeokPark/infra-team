# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b)

> **변경 목록 (infra-team review, 2026-12-09)**
> 1. 접근 제어: `default` AppProject 사용을 없애고 팀별 AppProject(`team-a`, `team-b`)로 namespace, cluster-scoped 리소스, sourceRepos를 제한 (F01)
> 2. 백업: 허브 노드의 `local-path` PVC 대신 허브 밖 object storage에 KMS 암호화로 저장 (F02, F09)
> 3. application-controller: 노드 장애 시 Pod 강제 정리(out-of-service taint 자동화)와 PDB 추가 (F03)
> 4. 롤백 절차: `argocd app rollback` 대신 Git revert PR (F04)
> 5. 허브 VPC CIDR을 prod-b와 겹치지 않게 변경 (F05)
> 6. Argo CD 업그레이드 되돌리기 절차 추가 (F06)
> 7. 스포크 ServiceAccount 권한, token rotation, audit log 명시 (F07)
> 8. ApplicationSet의 Application 삭제가 스포크 워크로드 삭제로 번지지 않도록 설정 (F08)
> 9. 허브 egress/DNS/DR 서브넷 명시 (F10), 복원 리허설 추가 (F11)

## 요구사항

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

허브 클러스터 `hub-1`(Kubernetes 1.29, zone 3개, 노드 6대)에 Argo CD v2.12.6을 공식 Helm chart로 설치한다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산, `server.insecure: "true"`로 실행하고 TLS는 ingress-nginx에서 종료(cert-manager 인증서) |
| argocd-repo-server | 2 | zone 분산 |
| argocd-application-controller | 1 | StatefulSet, sharding 없음. `node.kubernetes.io/not-ready`·`unreachable` toleration `tolerationSeconds: 30`, 노드 NotReady 60초 지속 시 자동화가 `node.kubernetes.io/out-of-service:NoExecute` taint를 붙여 Pod를 강제 정리하고 다른 노드에서 재생성 |
| redis-ha | 3 | HAProxy 포함 |

모든 허브 컴포넌트에 PodDisruptionBudget(`maxUnavailable: 1`)을 두고, 노드 drain은 한 번에 1대씩 한다.

### 네트워크

허브 VPC와 각 스포크 VPC는 VPC peering으로 연결하고, 스포크 API 서버는 private endpoint만 연다. 스포크 보안 그룹은 허브 노드 서브넷에서 오는 TCP 443만 허용한다.

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | 10.64.0.0/16 (prod-b와 겹치지 않도록 /15에서 축소) | private + 사내 VPN |
| stg-a | 10.68.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| prod-b | 10.65.0.0/16 | private |

허브의 egress는 Git 서버와 `idp.example.internal`(TCP 443), 스포크 API private endpoint(TCP 443)로 한정한다. 스포크 private endpoint의 DNS private zone을 허브 VPC에 연결한다. DR 허브는 `hub-1`과 같은 허브 노드 서브넷 대역에 만들며, 다른 대역을 쓰면 복구 절차 첫 단계에서 스포크 보안 그룹에 그 대역을 추가한다.

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. team-a와 team-b의 Application은 팀별 AppProject `team-a`, `team-b`에 둔다. 각 AppProject는 `sourceRepos`를 그 팀 repo로, `destinations`를 그 팀 namespace(`team-a-*` 또는 `team-b-*`)로 한정하고 `clusterResourceWhitelist: []`로 cluster-scoped 리소스를 막는다. `default` AppProject는 `sourceRepos: []`, `destinations: []`로 비운다. 팀 구분은 RBAC `p, role:team-a, applications, *, team-a/*, allow`로 한다. 스포크 등록용 ServiceAccount token은 허브의 cluster Secret에만 저장하며 Git에는 두지 않는다.
스포크 등록용 ServiceAccount는 cluster-admin이 아니라 팀 namespace의 Role과 namespace 조회 권한만 가지며, token은 90일마다 rotation한다. 허브 Argo CD audit log와 스포크 API audit log는 클러스터 밖에 90일 보관한다.

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 모든 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다. Git 폴링은 `timeout.reconciliation: 180s`를 사용한다.
ApplicationSet에는 `syncPolicy.preserveResourcesOnDeletion: true`를 두어, cluster Secret이나 generator 변경으로 Application이 지워져도 스포크 워크로드는 삭제되지 않게 한다.

### 백업

CronJob이 매시 정각 `argocd admin export`를 실행해 결과를 허브 밖 object storage 버킷(별도 계정, versioning, KMS 암호화, CronJob에는 쓰기 전용 권한)에 저장하고 7일 보관한다. 업로드가 2회 연속 실패하면 on-call에 알린다. 새 허브에서는 `argocd admin import`로 복원한다.
분기마다 새 허브에 import하는 복원 리허설을 하고 소요 시간을 기록해 R2의 60분 목표를 확인한다.

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `stg-a`에 먼저 동기화하고 30분 관찰 후 `prod-a`, `prod-b` 순으로 overlay의 image tag를 올린다.
3. 배포 후 이상이 확인되면 on-call이 문제 commit을 `git revert`하는 PR을 올려 merge하고 `argocd app sync <app>`으로 즉시 동기화한다(automated sync가 켜진 app에는 `argocd app rollback`이 거부된다). revert PR의 긴급 승인 규칙은 질문 Q2로 정한다.
4. Argo CD 자체는 minor 버전을 하나씩 올리며, 매번 CRD를 먼저 적용하고 `stg-a` 동기화를 확인한다.
5. 업그레이드 전에 `argocd admin export`를 1회 실행해 두고, 실패 시 이전 chart 버전과 이전 CRD를 다시 적용한 뒤 필요하면 그 export를 import한다.

## 주장

- C01: controller가 재시작되어도 스포크 워크로드는 계속 실행된다.
- C02: 매시 export로 R2의 RPO 1시간을 만족한다.
- C03: 롤백은 R4의 10분 목표 안에 끝난다.

## 검증표

| 검사 | 확인할 것 | 통과 기준 |
|---|---|---|
| G01 | Argo CD v2.12.6 / Kubernetes 1.29 및 스포크 버전의 지원 범위 문서 | 허브·스포크 버전이 Argo CD 지원 매트릭스 안이고 둘 다 지원 기간 내 (2.12와 1.29는 upstream 지원 종료로 보임: 업그레이드 계획 필요) |
| G03 | 허브 삭제 후 object storage의 최신 export로 새 허브 import 리허설 | 60분 이내 배포 재개, 유실 상태 1시간 이내 |
| G07 | C01~C03 근거: controller 강제 종료 시험, 노드 장애 시험, revert 롤백 시간 측정 | 스포크 워크로드 영향 없음, 5분 내 sync 재개, 10분 내 롤백 |
| G08 | VPC peering·보안 그룹·IAM·버킷 변경의 승인 기록 | 변경마다 승인자와 티켓 존재 |

## 가정

- 허브 노드 서브넷이 10.64.0.0/16 안에 있다(아니면 prod-b 재할당이 필요).
- ingress-nginx 기본 `ssl-protocols`(TLSv1.2, TLSv1.3)를 바꾸지 않는다.

## 질문

- Q1: hub-1 VPC는 이미 만들어졌는가? 만들어졌다면 허브 VPC 재생성과 prod-b 재할당 중 무엇을 택하는가?
- Q2: 10분 롤백을 위해 revert PR에 on-call 1인 승인의 긴급 경로를 허용하는가?
- Q3: 스포크의 Kubernetes, CNI, CSI 버전은 무엇인가?
- Q4: ingress-nginx LB는 internal인가, public인가?
