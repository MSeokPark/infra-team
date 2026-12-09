# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b), 개정판

> 원본: `argocd-multicluster-gitops.md`. 원본 리뷰에서 나온 결함을 반영한 개정판이다.
> 전제: 원본이 VPC peering, 보안 그룹, private endpoint를 쓰므로 AWS(EKS)를 가정한다. 다른 클라우드라면 해당 기능에 맞는 것으로 바꾼다.

## 요구사항 (원본과 같음)

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 원본 대비 주요 변경

| # | 원본 | 개정 | 관련 요구사항 |
|---|---|---|---|
| 1 | 모든 Application이 `default` AppProject(`*`/`*`)에 있고, RBAC는 Application **이름** 패턴으로만 나눔 | 팀별 AppProject에서 destination namespace와 cluster-scoped 리소스를 제한하고, 팀 namespace는 플랫폼이 소유함 | R3 |
| 2 | 백업을 허브 자신의 `local-path` PVC에 저장 | 허브 구성을 전부 Git에 선언하고, export는 다른 리전의 S3(버전 관리, KMS 암호화, Object Lock)에 저장 | R2 |
| 3 | hub `10.64.0.0/15`가 prod-b `10.65.0.0/16`과 겹쳐 peering이 불가능 | hub를 `10.64.0.0/16`으로 줄이고 DR용 VPC를 미리 만들어 둠 | R5, R2 |
| 4 | ApplicationSet의 기본 동작이 cluster Secret 삭제 시 Application 삭제로 이어져 스포크 워크로드가 cascade 삭제될 수 있음 | ApplicationSet 정책 `create-update`, `preserveResourcesOnDeletion: true` | R1 |
| 5 | auto-sync 상태에서 `argocd app rollback` 사용(동작하지 않음) | `git revert`가 기본 롤백 경로이고, break-glass 절차를 따로 둠 | R4 |
| 6 | controller 1개(StatefulSet)의 노드 장애 시 복구 시간을 정의하지 않음 | toleration을 짧게 하고 노드 자동 복구, out-of-service taint 자동화, 게임데이로 검증 | R1 |
| 7 | 스포크 접근에 장기 ServiceAccount token 사용 | EKS IAM 인증(`awsAuthConfig`, IRSA)을 쓰고 허브 인스턴스마다 IAM role을 따로 둠 | R3, R2 |
| 8 | Argo CD v2.12.6, Kubernetes 1.29(둘 다 지원 종료) | 구축 시점에 지원되는 버전으로 고정 | 운영 |
| 9 | Git 폴링 180s만 사용 | webhook을 쓰고, 폴링 120s + jitter 30s를 상한 보장용으로 유지 | R4 |

## 설계

### 구성

허브 클러스터 `hub-1`(zone 3개, 노드 6대 이상)에 Argo CD를 공식 Helm chart로 설치한다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개다.

- **버전**: Kubernetes는 EKS 표준 지원 기간 안에 있는 버전, Argo CD는 구축 시점에 upstream이 지원하는 3개 minor 중 하나로 정한다. 원본의 2.12.6과 1.29는 이미 지원이 끝났다. 2.x에서 3.x로 넘어가면 기본 resource tracking 방식, RBAC 의미 같은 호환성 변경이 있으므로 업그레이드 노트를 검토한 뒤 결정한다.
- 허브의 모든 리소스(VPC, EKS, IAM, Helm values, Argo CD 설정)는 IaC(Terraform)와 Git으로 관리한다. 이 구성이 DR(R2)의 기반이 된다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산(topologySpreadConstraints), PDB `minAvailable: 1` |
| argocd-repo-server | 2 | zone 분산, PDB `minAvailable: 1` |
| argocd-application-controller | 1 | StatefulSet. sharding을 해도 장애 대응이 되지 않으므로 1개로 둔다. 노드 장애 대응은 아래 "controller 가용성" 참고 |
| argocd-applicationset-controller | 2 | leader election |
| redis-ha | 3 | HAProxy 포함. 캐시 용도라 데이터가 없어져도 상태가 손실되지 않음 |

모든 Argo CD Pod에 `PriorityClass`(system보다 낮고 일반 워크로드보다 높음)를 지정한다. 노드 1대가 빠져도 재스케줄링할 수 있도록 zone마다 여유 용량을 확보한다.

#### controller 가용성 (R1: Pod 1개 손실 시 5분 이내 재개)

- **프로세스 또는 컨테이너 장애**: kubelet이 재시작하면 수십 초 안에 재개된다.
- **노드 장애**: StatefulSet은 이전 Pod가 삭제되었다고 확인되기 전에는 대체 Pod를 만들지 않는다. 기본 toleration 300s만으로는 5분을 넘기거나, 노드가 응답하지 않는 동안 무한정 멈출 수 있다. 그래서 다음을 적용한다.
  - controller Pod의 `node.kubernetes.io/not-ready`와 `node.kubernetes.io/unreachable` toleration을 `tolerationSeconds: 30`으로 둔다.
  - 관리형 노드 그룹의 자동 복구를 켠다. 인스턴스가 종료되면 Node 객체가 삭제되고 Pod가 정리된다.
  - 노드가 60초 넘게 NotReady인데 인스턴스가 살아 있는 경우에 대비해 `node.kubernetes.io/out-of-service=nodeshutdown:NoExecute` taint를 붙이는 자동화(non-graceful node shutdown, GA)를 둔다.
  - 알림: controller Ready replica가 0인 상태가 2분 이어지면 on-call에 페이지를 보낸다.
- **검증(인수 조건)**: Pod 삭제와 노드 강제 종료를 각각 실행해 "다음 sync 시작"까지 걸린 시간을 재고, 두 경우 모두 5분 미만이어야 한다. 이 결과를 운영 전환 체크리스트에 넣는다.
- 동적 cluster 분배(Deployment 기반 heartbeat 재할당)는 사용 중인 버전에서 alpha가 아니게 되면 다시 검토한다.

### 네트워크

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | **10.64.0.0/16** (원본 /15는 prod-b와 겹침) | private + 사내 VPN |
| hub-dr (예비 VPC, 평소에는 클러스터 없음) | **10.70.0.0/16** | private + 사내 VPN |
| stg-a | 10.68.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| prod-b | 10.65.0.0/16 | private |

- 위 CIDR은 사내 IPAM, VPN 대역, 기타 peering 대역과 겹치지 않는지 확인한 뒤 확정한다. hub-1이 이미 /15로 만들어져 있다면 hub와 prod-b 중 아직 구축되지 않은 쪽의 주소를 바꾼다.
- 허브 VPC(hub-1과 hub-dr)와 각 스포크 VPC 사이에 VPC peering을 만들고 route table에 경로를 등록한다. hub-dr peering도 평소에 미리 만들어 둔다.
- 스포크 EKS API는 private endpoint만 연다. 스포크 클러스터 보안 그룹은 **hub-1과 hub-dr의 노드(Pod) 서브넷**에서 오는 TCP 443만 허용한다. VPC CNI custom networking을 쓴다면 Pod 서브넷 기준으로 설정한다.
- **DNS**: EKS private endpoint의 이름은 해당 클러스터 VPC 안에서만 private IP로 풀린다. 허브 VPC에서도 private IP로 풀리도록 Route 53 Resolver(스포크 VPC의 inbound endpoint와 허브 VPC의 forwarding rule)를 구성한다. 이 구성이 없으면 허브가 public 이름 해석 결과를 받아 접근에 실패한다.
- 허브 ingress(argocd-server)는 사내 VPN과 사설 네트워크에서만 접근할 수 있는 internal LB로 노출한다.

### TLS / SSO (R3 전반부)

- ingress-nginx에서 TLS를 종료하고 cert-manager가 인증서를 발급한다. 컨트롤러 기본값에 기대지 않고 `ssl-protocols: "TLSv1.2 TLSv1.3"`과 HSTS를 명시한다.
- ingress에서 argocd-server로 가는 구간은 `backend-protocol: HTTPS`로 재암호화한다(`server.insecure`는 쓰지 않는다). 평문 구간을 그대로 둔다면 NetworkPolicy로 argocd-server에 접근할 수 있는 출처를 ingress-nginx namespace로 제한한다.
- CLI gRPC를 위해 `--grpc-web`을 표준으로 쓰거나 별도 gRPC ingress를 둔다.
- 로그인은 OIDC(`idp.example.internal`) SSO만 허용하고 로컬 `admin`은 비활성화한다(`admin.enabled: "false"`). `policy.default`는 빈 값으로 두어 매핑되지 않은 사용자에게 권한이 없게 한다.

### 테넌트 격리 (R3 후반부)

원본에서는 `default` 프로젝트의 destination이 `*`이고 clusterResourceWhitelist도 전체였다. RBAC의 `default/team-a-*`는 **Application 이름**만 비교하므로, 이름이 `team-a-x`이기만 하면 `kube-system`이나 ClusterRole에도 배포할 수 있었다. 개정안은 다음과 같다.

1. **AppProject를 팀마다 하나씩 둔다**: `team-a`, `team-b`. 플랫폼 리소스(namespace, CRD, 클러스터 add-on)는 `platform` 프로젝트에 두고 플랫폼 팀만 접근한다. `default` 프로젝트는 비워 두고 destination과 source를 모두 막는다.
2. **팀 namespace는 플랫폼이 미리 만든다**: `platform` 프로젝트가 `team-a-*` namespace와 ResourceQuota, LimitRange, 기본 NetworkPolicy를 만든다. Pod Security Admission 라벨(`enforce: restricted`, 필요하면 `baseline`)도 붙여 privileged Pod나 hostPath로 노드에 접근해 namespace 경계를 벗어나는 일을 막는다. 팀 Application은 `CreateNamespace=false`로 둔다.
3. **팀은 Application을 직접 만들거나 바꾸지 않는다**: Application은 플랫폼 Git 저장소의 ApplicationSet에서만 생성된다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.internal/team-a/deploy.git
  destinations:              # 허브 자신(in-cluster)은 넣지 않는다
    - name: stg-a
      namespace: 'team-a-*'
    - name: prod-a
      namespace: 'team-a-*'
    - name: prod-b
      namespace: 'team-a-*'
  clusterResourceWhitelist: []          # cluster-scoped 리소스 전부 거부
  namespaceResourceBlacklist:           # 플랫폼이 소유하는 namespaced 리소스
    - { group: '', kind: ResourceQuota }
    - { group: '', kind: LimitRange }
    - { group: argoproj.io, kind: '*' }
  orphanedResources:
    warn: true
```

destination 목록에서 팀이 실제로 쓰는 클러스터만 남긴다(팀과 클러스터의 매핑은 아래 "미결 사항" 참고).

RBAC(`argocd-rbac-cm`):

```
policy.default: ''
p, role:team-a, applications, get,      team-a/*, allow
p, role:team-a, applications, sync,     team-a/*, allow
p, role:team-a, applications, action/*, team-a/*, allow
p, role:team-a, logs,         get,      team-a/*, allow
g, <IdP 그룹: team-a>, role:team-a
# team-b도 같은 형태로 정의한다
p, role:oncall, applications, update, */*, allow   # break-glass 전용, 감사 로그 대상
p, role:oncall, applications, sync,   */*, allow
g, <IdP 그룹: platform-oncall>, role:oncall
```

### 스포크 자격 증명

- 장기 ServiceAccount token을 쓰지 않고 EKS IAM 인증을 쓴다. 허브의 application-controller와 server ServiceAccount가 IRSA(또는 Pod Identity)로 허브 전용 IAM role을 assume한다. 스포크는 EKS access entry로 그 role을 Argo CD용 Kubernetes 그룹에 매핑한다.
- cluster Secret에는 `awsAuthConfig.clusterName`, `awsAuthConfig.roleARN`, `caData`만 들어 있어 비밀값이 없다. 따라서 Git에 선언적으로 둘 수 있고, 이는 R2 복구 절차를 단순하게 한다.
- IAM role은 hub-1용과 hub-dr용을 **따로 만든다**. DR 전환 시 hub-1 role의 access entry를 제거해 옛 허브를 격리(fencing)하고, 두 허브가 같은 스포크를 동시에 관리하는 상황을 막는다.
- cluster Secret에는 `argocd.example.internal/team-a: enabled` 같은 라벨을 붙여 ApplicationSet의 대상 클러스터를 정한다.

### 동기화

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: team-a
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - clusters:
        selector:
          matchLabels:
            argocd.example.internal/team-a: enabled
  syncPolicy:
    preserveResourcesOnDeletion: true    # Application이 지워져도 스포크 리소스는 유지
  ignoreApplicationDifferences:
    - jsonPointers: [/spec/syncPolicy]   # break-glass로 바꾼 auto-sync 설정을 덮어쓰지 않음
  template:
    metadata:
      name: 'team-a-{{.name}}'
    spec:
      project: team-a
      source:
        repoURL: https://git.example.internal/team-a/deploy.git
        targetRevision: main
        path: 'overlays/{{.name}}'
      destination:
        name: '{{.name}}'
        namespace: team-a-default
      syncPolicy:
        automated: { prune: true, selfHeal: true }   # allowEmpty는 기본값 false 유지
        syncOptions: [CreateNamespace=false, PruneLast=true]
```

- `argocd-cmd-params-cm`에 `applicationsetcontroller.policy: create-update`를 설정한다. cluster Secret이 사라지거나, 라벨이 바뀌거나, DR 복원 순서가 어긋나 generator 결과에서 클러스터가 빠져도 Application이 삭제되지 않는다. 기본 정책에서는 Application이 삭제되면서 finalizer 때문에 스포크 워크로드까지 함께 지워질 수 있었다(원본 C01과 R1에 위배되는 경로). Application 삭제는 플랫폼 팀이 수동으로 한다.
- **동기화 시작 시간(R4)**: Git 서버에서 `argocd-server`의 `/api/webhook`으로 webhook을 보내 보통 수 초 안에 sync가 시작되게 한다. Git 서버가 허브 ingress에 도달할 수 없거나 webhook이 실패해도 5분 이내에 시작되도록 `timeout.reconciliation: 120s`, `timeout.reconciliation.jitter: 30s`로 둔다(최악 약 150s에 manifest 생성 시간이 더해짐).
- Argo CD 알림(notifications)으로 `sync-failed`와 `health-degraded`를 on-call 채널에 보낸다. 롤백 10분 목표가 성립하려면 먼저 이상을 감지해야 하기 때문이다.

### 백업과 복구 (R2)

**원칙**: 허브의 상태를 허브 안에만 두지 않는다.

1. **선언적 구성(기본 수단)**: Argo CD Helm values, AppProject, ApplicationSet, RBAC/OIDC 설정, cluster Secret(비밀값 없음)을 플랫폼 Git 저장소에 두고 root Application(app-of-apps)으로 적용한다. UI나 CLI로 Application을 만들거나 바꾸는 것은 RBAC로 막는다. 따라서 구성의 RPO는 Git 기준으로 사실상 0이다.
2. **export(보조 수단)**: CronJob이 매시 `argocd admin export`를 실행한다. 결과는 **다른 리전의 S3 버킷**(버전 관리, SSE-KMS, Object Lock 7일 이상, 30일 lifecycle)에 IRSA로 업로드한다. export에는 Secret이 포함될 수 있으므로 KMS 키와 버킷 접근은 플랫폼 관리자 role로 제한한다. 마지막 성공 시점이 70분을 넘으면 알림을 보낸다.
3. **비밀값**: OIDC client secret과 Git 자격 증명은 AWS Secrets Manager에 두고 External Secrets Operator로 주입한다. 새 허브도 같은 소스에서 비밀값을 받는다.

**복구 절차(목표 60분, 분기마다 리허설하고 실제 소요 시간을 기록)**

| 단계 | 내용 | 목표 시간 |
|---|---|---|
| 0 | 장애를 선언하고 hub-1 IAM role의 스포크 access entry를 제거(fencing) | 5분 |
| 1 | Terraform으로 hub-dr VPC(미리 있음)에 EKS와 노드 그룹 생성 | 20분 |
| 2 | 부트스트랩: External Secrets, cert-manager, ingress-nginx, Argo CD Helm 설치 | 10분 |
| 3 | root Application을 적용해 AppProject, ApplicationSet, cluster Secret 복원(hub-dr role 사용) | 5분 |
| 4 | Argo CD 도메인의 DNS를 새 LB로 바꾸고 SSO 로그인 확인(OIDC redirect URI는 같은 호스트명이라 변경 없음) | 5분 |
| 5 | Application 상태 확인. 모든 앱이 Synced/Healthy이거나 차이를 설명할 수 있어야 함 | 10분 |
| | 합계 | 약 55분 |

- 3단계는 `create-update` 정책과 `preserveResourcesOnDeletion`이 이미 적용된 상태에서 진행되므로, 순서가 어긋나도 스포크 리소스가 삭제되지 않는다.
- Git에 없는 상태(예: 수동 sync 이력)만 필요할 때 S3 export를 `argocd admin import`로 넣는다.
- 1단계의 EKS 생성 시간은 리허설로 실제 값을 확인한다. 60분 안에 들어오지 않으면 warm standby(최소 노드의 hub-dr 클러스터를 상시 운영)로 바꾼다.
- 허브 클러스터 재구축 절차는 아래 "Argo CD 업그레이드"의 hub-stg 구축과 같은 IaC를 쓴다. 그래서 업그레이드할 때마다 DR 경로도 함께 검증된다.

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `overlays/stg-a`의 image tag를 먼저 올린다. 동기화 후 30분 동안 지표와 알림을 관찰한 뒤 `prod-a`, `prod-b` 순으로 overlay를 올린다(각각 별도 PR).
3. **롤백(R4, 기본 경로)**: on-call이 문제 커밋을 `git revert`하는 PR을 만든다. 일반 2인 승인과 별도로 **revert 전용 빠른 경로**(on-call 그룹 1인 승인, Git 플랫폼의 ruleset bypass 또는 CODEOWNERS 규칙으로 구현하고 감사 로그 남김)로 merge한다. webhook으로 바로 sync되고, Git과 클러스터 상태가 계속 일치한다.
   - 시간 예산: revert PR 생성 2분, 승인과 merge 3분, sync 시작 1분 이내(webhook. 폴링으로만 동기화되면 최대 약 2.5분), 롤아웃 수 분. 목표는 10분 이내다.
4. **롤백(break-glass)**: Git 플랫폼 장애 등으로 3번을 쓸 수 없을 때만 사용한다. `role:oncall`이 해당 Application의 `spec.syncPolicy.automated`를 끄고(ApplicationSet이 `ignoreApplicationDifferences`로 덮어쓰지 않음) `argocd app rollback <app> <history-id>`를 실행한다. auto-sync가 켜져 있으면 rollback은 거부된다. 이후 Git revert를 merge하고 auto-sync를 다시 켠다. 사용할 때마다 사후 리뷰한다.
5. 분기마다 3번과 4번을 stg-a에서 리허설하고 소요 시간을 기록한다.

### Argo CD 업그레이드

- minor 버전을 하나씩 올린다. 업그레이드마다 릴리스 노트와 업그레이드 가이드를 검토한다.
- **허브 업그레이드는 모든 스포크에 동시에 영향을 준다**. `stg-a` 동기화를 확인하는 것만으로는 canary가 되지 않는다. 같은 IaC로 임시 `hub-stg`를 만들고 `stg-a`만 등록해 새 버전과 CRD를 먼저 검증한 뒤 hub-1에 적용한다.
- CRD를 먼저 적용하고, Helm rollback이 가능하도록 이전 values와 chart 버전을 기록해 둔다.
- Kubernetes(허브와 스포크) 업그레이드 일정은 EKS 지원 일정에 맞춰 분기마다 점검한다.

## 주장 (재검증)

- C01: controller가 재시작되거나 허브 전체가 장애를 겪어도 스포크 워크로드는 계속 실행된다. 허브는 스포크의 데이터 경로에 있지 않고, ApplicationSet의 `create-update` 정책과 `preserveResourcesOnDeletion`이 허브 측 상태 손실로 인한 cascade 삭제를 막는다. **검증**: stg-a에서 cluster Secret 삭제와 허브 controller 중지를 테스트한다.
- C02: 허브 구성은 Git에 선언되어 있고(RPO는 Git 기준), 보조 export는 허브 밖(다른 리전 S3)에 매시 저장된다. 따라서 허브 전체 손실 시에도 RPO 1시간을 만족한다. **검증**: 분기별 DR 리허설과 export 신선도 알림.
- C03: 롤백은 auto-sync와 충돌하지 않는 `git revert` 빠른 경로로 10분 이내에 끝난다. Git을 쓸 수 없을 때는 break-glass 절차를 쓴다. **검증**: 분기별 롤백 리허설의 소요 시간 기록.
- C04(추가): 팀은 자기 namespace 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없다. **검증**: team-a 저장소에 `kube-system` 대상 리소스, ClusterRole, `team-b-x` 대상 리소스를 넣었을 때 sync가 거부되는지 확인하는 음성 테스트를 CI 또는 스테이징에서 실행한다.
- C05(추가): controller Pod 또는 노드가 손실되어도 5분 이내에 sync가 재개된다. **검증**: 위 "controller 가용성"의 게임데이.

## 미결 사항

- 팀과 클러스터의 매핑(`stg-a`와 `prod-a`는 team-a 전용인지, 두 팀이 공유하는지). AppProject destination과 cluster 라벨을 여기에 맞춘다.
- Git 플랫폼이 "revert 전용 1인 승인" 규칙을 지원하는지. 지원하지 않으면 on-call 2인을 상시 대기시키는 방식 등 대안이 필요하다.
- Git 서버(SaaS 또는 사내)에서 허브 ingress로 webhook이 도달할 수 있는지.
- CIDR 최종 확정(사내 IPAM 확인).
- EKS 생성 시간을 포함한 DR 리허설 실측값. 60분을 넘으면 warm standby로 전환한다.
