# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b) — 개정안

> 원안 `argocd-multicluster-gitops.md` 검토 결과를 반영한 개정 설계. 원안 대비 변경점은 각 절의 **[변경]** 표시와 마지막 "원안 대비 변경 요약"에 정리했다.

## 요구사항 (원안 유지)

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

**[변경] 버전.** 허브 Kubernetes와 Argo CD는 모두 **현재 지원 기간 안에 있는 버전**으로 설치한다. 원안의 Kubernetes 1.29와 Argo CD v2.12.6은 2026-12 기준 지원이 끝나 보안 패치를 받지 못한다. 착수 시점에 다음을 확인하고 버전을 확정한다.

- Kubernetes: 사용하는 관리형 서비스의 표준 지원 기간 안에 있는 minor
- Argo CD: 업스트림이 지원하는 최신 3개 minor 중 하나(공식 Helm chart)

허브 클러스터는 `hub-1`(zone 3개, 노드 6대)이고, DR용 웜 스탠바이 `hub-dr`을 다른 리전 또는 다른 zone 세트에 둔다(백업 절 참조). 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 간 topologySpreadConstraints, PDB `minAvailable: 1`. `server.insecure: "true"`, TLS는 Gateway에서 종료 |
| argocd-repo-server | 2 | zone 분산, PDB `minAvailable: 1` |
| argocd-application-controller | 1 | StatefulSet, sharding 없음(클러스터 3개라 이득 없음). 노드 장애 대응은 아래 참조 |
| argocd-applicationset-controller | 2 | leader election 사용 |
| redis-ha | 3 | HAProxy 포함, zone 간 hard anti-affinity |

모든 Argo CD Pod에 `priorityClassName`을 지정해 노드 압박 상황에서 먼저 축출되지 않도록 한다.

**[변경] application-controller 노드 장애 대응 (R1).** 컨테이너 crash나 Pod 삭제는 StatefulSet이 바로 다시 만들므로 5분 안에 복구된다. 문제는 **노드 장애**다. StatefulSet은 같은 이름의 Pod를 동시에 두 개 띄우지 않으므로, 응답 없는 노드에 남은 Pod가 `Terminating`에서 벗어나지 않으면 대체 Pod가 생성되지 않는다. 기본 축출 대기 시간(300초)만으로도 5분 목표를 넘긴다. 다음을 적용한다.

1. controller Pod의 `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable` toleration에 `tolerationSeconds: 30`을 지정한다.
2. 노드 auto-repair(관리형 노드 그룹의 자동 복구 등)를 켜서, 장애 노드의 VM을 교체하고 Node 객체를 삭제하게 한다. Node 객체가 삭제되면 Pod GC가 해당 Pod를 정리하고 StatefulSet이 새 Pod를 만든다.
3. `argocd_app_reconcile`이 2분 동안 증가하지 않으면 controller 정체 알람을 on-call에게 보낸다.
4. **검증 항목:** 분기마다 controller가 떠 있는 노드를 강제 중지하는 drill을 하고 재개까지의 시간을 잰다. 5분을 넘기면 dynamic cluster distribution(Deployment 기반 controller)을 도입할지 검토한다. 도입 전에 해당 버전에서 이 기능이 아직 alpha인지 확인한다.

### 네트워크

**[변경] CIDR 재할당.** 원안의 `hub-1` 10.64.0.0/15는 10.64.0.0–10.65.255.255를 포함하므로 `prod-b` 10.65.0.0/16과 겹친다. 겹치는 VPC끼리는 peering을 만들 수 없어 `prod-b`를 관리할 수 없다. 허브를 /16으로 줄이고 DR 허브 대역을 미리 예약한다.

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | **10.64.0.0/16** | private + 사내 VPN |
| hub-dr | **10.67.0.0/16** (신규) | private + 사내 VPN |
| prod-b | 10.65.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| stg-a | 10.68.0.0/16 | private |

- 각 스포크 VPC는 `hub-1`, `hub-dr` 양쪽과 VPC peering을 **미리** 맺어 둔다. peering은 transitive하지 않으므로 허브-스포크 쌍마다 하나씩 필요하다. DR 때 peering, 라우팅, 보안 그룹을 새로 만들면 60분 RTO를 넘길 수 있다.
- 스포크 API 서버 보안 그룹은 **허브에서 실제로 나가는 source IP 대역**에서 오는 TCP 443만 허용한다. 노드 서브넷인지 Pod 서브넷인지는 CNI가 SNAT을 하는지에 따라 달라지므로 구축 시 확인한다. `hub-1`과 `hub-dr` 대역을 모두 허용한다.
- **[추가]** 허브에서 스포크 API로 나가는 egress는 NetworkPolicy로 `argocd` namespace의 application-controller와 argocd-server로 제한한다. 허브의 다른 워크로드가 스포크 API에 닿지 못하게 하기 위해서다.
- **[변경] Ingress.** ingress-nginx 프로젝트는 2026-03에 유지보수를 끝냈다. Gateway API 구현체(또는 클라우드 LB 컨트롤러)로 TLS를 종료하며, 최소 TLS 1.2를 명시하고 cert-manager 인증서를 사용한다. `server.insecure` 구성에서 CLI는 `--grpc-web`로 접속하도록 표준화하고, on-call 런북과 CI 설정에 반영한다.

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. `policy.default: ""`로 두어 역할이 없는 사용자는 아무것도 보지 못하게 한다.

**[변경] 팀별 AppProject (R3).** `default` AppProject는 sourceRepos와 destinations가 모두 `*`이고 cluster-scoped 리소스도 허용한다. 이름 패턴 RBAC(`default/team-a-*`)은 Application **이름**만 제한하므로, team-a가 `team-a-x`라는 이름으로 `kube-system`을 대상으로 하는 Application을 만들거나 ClusterRoleBinding을 배포할 수 있다. 다음처럼 바꾼다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.internal/team-a/*
  destinations:
    - server: https://<stg-a-endpoint>
      namespace: team-a-*
    - server: https://<prod-a-endpoint>
      namespace: team-a-*
    - server: https://<prod-b-endpoint>
      namespace: team-a-*
  clusterResourceWhitelist: []          # cluster-scoped 리소스 전부 금지
  namespaceResourceBlacklist:
    - group: ""
      kind: ResourceQuota
    - group: ""
      kind: LimitRange
    - group: networking.k8s.io
      kind: NetworkPolicy               # 팀 격리 정책은 플랫폼이 관리
  roles:
    - name: deployer
      groups: [team-a]                  # OIDC group claim
      policies:
        - p, proj:team-a:deployer, applications, get, team-a/*, allow
        - p, proj:team-a:deployer, applications, sync, team-a/*, allow
        - p, proj:team-a:deployer, applications, action/*, team-a/*, allow
        - p, proj:team-a:deployer, logs, get, team-a/*, allow
```

- team-b도 같은 형태로 만든다.
- `default` AppProject는 destinations와 sourceRepos를 비워 사용할 수 없게 만든다.
- Application 생성, 수정, 삭제는 팀에 주지 않는다. Application은 ApplicationSet(플랫폼 소유)만 만들며, ApplicationSet의 `project` 필드는 템플릿에 고정한다.
- namespace, CRD, ClusterRole 같은 cluster-scoped 리소스는 별도 `platform` AppProject로 관리하며, 이 프로젝트는 `platform-admin` 그룹만 쓸 수 있다.

**[변경] 스포크 자격 증명.**

- 가능하면 클라우드 IAM 기반 단기 자격 증명을 쓴다(Argo CD cluster secret의 `execProviderConfig` 또는 클라우드별 auth 설정 + 허브 controller의 workload identity). 장기 ServiceAccount token은 쓰지 않는다.
- 장기 token을 써야 하면 90일 주기로 교체하고 교체 절차를 런북에 넣는다.
- 스포크 쪽 권한에는 cluster-admin을 주지 않는다. 읽기는 클러스터 전체에 주고(캐시용), 쓰기는 `team-*` namespace와 플랫폼 관리 리소스에만 주는 ClusterRole/RoleBinding으로 제한한다. AppProject가 1차 통제이고 스포크 RBAC은 허브가 뚫렸을 때의 2차 방어선이다.
- 자격 증명의 원본은 시크릿 매니저에 두고, 허브의 cluster Secret은 External Secrets로 동기화한다. DR 허브도 같은 원본에서 받는다. Git에는 두지 않는다.

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 각 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다.

**[추가] cascade 삭제 방지 (R1).** cluster generator는 cluster Secret이 사라지거나 라벨이 바뀌면 해당 Application을 삭제한다. Application에 `resources-finalizer`가 있으면 이때 스포크의 워크로드까지 삭제된다. DR 복원 중 cluster Secret이 ApplicationSet보다 늦게 들어와도 같은 일이 생긴다. 이를 막기 위해 다음을 설정한다.

```yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true      # Application이 삭제돼도 스포크 리소스는 보존
    applicationsSync: create-update        # ApplicationSet이 Application을 삭제하지 않음
  ignoreApplicationDifferences:
    - jsonPointers:
        - /spec/syncPolicy                 # break-glass 시 on-call이 auto-sync를 끌 수 있게
```

- 템플릿의 Application에는 `resources-finalizer.argocd.argoproj.io`를 넣지 않는다.
- Application을 실제로 폐기하는 작업은 플랫폼 팀이 수동으로 한다.

**[변경] 감지 지연 (R4).** 원안의 `timeout.reconciliation: 180s`에 기본 jitter와 처리 지연을 더하면 최악의 경우 5분에 가깝다. Git 서버에서 허브로 **webhook**(`/api/webhook`, 공유 secret 검증)을 보내 merge 직후 refresh가 일어나게 한다. 폴링은 webhook 유실에 대비한 fallback으로만 두며 `timeout.reconciliation: 120s`로 한다. Git 서버가 허브의 사설 endpoint에 닿을 수 없다면 사내 relay를 둔다.

**[변경] 단계적 배포가 우회되는 경로 차단.** 원안에서는 overlay의 image tag만 단계적으로 올린다. 공통 `base`를 바꾸면 auto-sync가 모든 클러스터에 동시에 반영해 stg 우선 배포가 깨진다. 다음 중 하나를 적용한다.

- (권장) 환경별 Application이 서로 다른 `targetRevision`을 추적하게 한다. 예를 들어 stg는 `main`, prod는 `release/prod` 브랜치나 태그를 추적하고, prod 승격은 해당 ref를 올리는 PR로만 한다.
- 또는 `base` 변경 PR에 CI 검사를 걸어, 모든 prod overlay가 `base`를 버전 고정(remote base의 `?ref=`)으로 참조하는지 확인한다.

### 백업 및 DR

**[변경] 백업 저장 위치 (R2).** 원안은 백업을 허브 자신의 `local-path` PVC에 저장한다. local-path는 특정 노드의 디스크라서 노드 하나만 잃어도 백업이 사라지고, R2가 가정하는 허브 전체 손실 때는 백업도 함께 없어진다. 따라서 C02는 성립하지 않는다. 다음으로 바꾼다.

1. **Git이 1차 원본이다.** AppProject, ApplicationSet, RBAC ConfigMap, Argo CD Helm values는 모두 `platform/argocd-bootstrap` 저장소에 둔다. 허브는 이 저장소를 self-manage(app-of-apps)한다. 이 경로의 RPO는 마지막 merge 시점이다.
2. **export는 보조 수단이다.** CronJob이 **30분마다** `argocd admin export`를 실행하고, 결과를 KMS로 암호화해 **허브와 다른 리전의 object storage**(버전 관리 + object lock, 7일 보관)에 업로드한다. export에는 저장소와 클러스터 자격 증명이 들어 있으므로 버킷 접근은 허브 백업 SA와 DR 운영자만 할 수 있다. 실행 주기를 30분으로 둔 이유는 한 번 실패해도 RPO 1시간을 지키기 위해서다.
3. 마지막 업로드 성공 시각이 45분을 넘기면 알람을 보낸다.

**DR 구성.** `hub-dr`은 Argo CD를 미리 설치해 둔 웜 스탠바이다. 평상시에는 application-controller와 applicationset-controller를 `replicas: 0`으로 둔다. 두 허브가 같은 스포크를 동시에 조정하면 서로 충돌하기 때문이다.

**DR 절차 (목표 60분, 분기 drill로 실측).**

| 단계 | 작업 | 목표 시간 |
|---|---|---|
| 1 | `hub-1` 손실 선언. `hub-1`이 일부 살아 있다면 controller를 0으로 내리거나 네트워크를 차단(split-brain 방지) | 10분 |
| 2 | `hub-dr`에서 External Secrets 동기화 확인(cluster Secret과 repo 자격 증명) | 5분 |
| 3 | bootstrap 저장소를 sync해 AppProject와 ApplicationSet 복원(필요하면 최신 export를 `argocd admin import`). **cluster Secret이 먼저 들어온 것을 확인한 뒤** applicationset-controller를 켠다 | 15분 |
| 4 | application-controller를 켜고 모든 Application이 Synced/Healthy인지 확인. 처음 한 번은 auto-sync를 끄고 diff를 검토 | 15분 |
| 5 | DNS와 SSO redirect URI를 `hub-dr`로 전환하고, Git webhook 대상 변경 | 10분 |

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. stg-a에 먼저 반영하고 30분 관찰한다. 그다음 prod 승격 PR로 `prod-a`, `prod-b` 순서로 올린다.
3. **[변경] 롤백 (R4).** 원안의 `argocd app rollback`은 이 설계에서 동작하지 않는다. auto-sync가 켜진 Application에는 rollback이 거부되고, auto-sync를 끄더라도 ApplicationSet이 syncPolicy를 되돌리며, selfHeal이 Git 상태로 다시 맞춘다. 따라서 C03은 성립하지 않는다. 롤백 경로를 둘로 나눈다.
   - **기본 경로: Git revert.** on-call이 해당 merge commit을 `git revert`한 PR을 올린다. revert PR은 branch protection 예외로 **on-call 1인 승인**으로 merge할 수 있다(revert commit인지 CI가 확인). webhook으로 바로 sync된다. 예상 소요는 PR 2분 + 승인 3분 + sync/rollout 3분으로 약 8분이다.
   - **break-glass 경로.** Git이나 CI가 장애일 때 쓴다. `argocd app set <app> --sync-policy none`으로 auto-sync를 끈 뒤(`ignoreApplicationDifferences` 덕분에 ApplicationSet이 되돌리지 않는다) `argocd app rollback <app> <history-id>`를 실행한다. 이후 Git을 같은 상태로 revert하고 auto-sync를 다시 켠다. 이 작업은 `platform-oncall` 역할만 할 수 있다.
   - 두 경로 모두 분기 drill로 소요 시간을 잰다.
4. **[변경] Argo CD 업그레이드.**
   - 허브 업그레이드는 모든 스포크에 동시에 영향을 준다. "stg-a 동기화 확인"은 단계적 검증이 되지 않는다.
   - 매 업그레이드 전에 export를 수동으로 실행하고, 먼저 `hub-dr`(controller 0 상태)에서 설치와 import를 리허설한다.
   - 한 minor씩 올리고 CRD를 먼저 적용한다. 각 minor의 upgrade notes를 검토한다. 특히 2.x에서 3.0으로 갈 때는 RBAC 의미 변경, 리소스 tracking 기본값 변경 같은 breaking change가 있으므로 업그레이드 직후 첫 sync는 auto-sync를 끈 상태로 diff를 검토한다.
   - 실패하면 직전 chart 버전과 export로 되돌린다.

## 주장 (개정)

- C01: controller가 재시작되거나 허브 전체가 손실되어도 스포크 워크로드는 계속 실행된다. 근거는 다음 두 가지다.
  - 스포크 워크로드는 허브에 런타임 의존이 없다.
  - `preserveResourcesOnDeletion`, `create-update` 정책, finalizer 미사용으로 cascade 삭제 경로를 막았다.
- C02: Git이 1차 원본이고, 30분 주기의 암호화 export를 별도 리전에 보관한다. 이로써 RPO 1시간을 만족한다. 웜 스탠바이 `hub-dr`로 RTO 60분을 목표로 하며, drill로 검증한다.
- C03: Git revert 경로(1인 승인 + webhook)로 롤백을 10분 안에 끝낸다. Git이 장애일 때는 break-glass 경로를 쓴다. drill로 검증한다.
- C04 (신규): 팀은 자기 AppProject의 `team-x-*` namespace에만 namespace-scoped 리소스를 배포할 수 있고, cluster-scoped 리소스는 배포할 수 없다.

## 미결 / 검증 항목

- [ ] Kubernetes와 Argo CD 대상 버전 확정(지원 기간 확인)
- [ ] 허브에서 나가는 트래픽의 source IP(노드 서브넷인지 Pod 서브넷인지) 확인 후 스포크 보안 그룹 확정
- [ ] 클라우드 IAM 기반 스포크 인증 적용 가능 여부
- [ ] 노드 장애 drill로 controller 재개 시간이 5분 이하인지 확인
- [ ] DR drill로 RTO 60분 이하 확인, 롤백 drill로 10분 이하 확인
- [ ] Git 서버에서 허브로 가는 webhook 경로(relay 필요 여부)

## 원안 대비 변경 요약

| # | 원안 | 개정 | 관련 요구사항 |
|---|---|---|---|
| 1 | hub 10.64.0.0/15 (prod-b와 겹침) | hub 10.64.0.0/16, hub-dr 10.67.0.0/16 | R5 |
| 2 | `default` AppProject(`*`), 이름 패턴 RBAC | 팀별 AppProject, cluster-scoped 금지, Application은 ApplicationSet만 생성 | R3 |
| 3 | 허브 local-path PVC 백업 | Git이 원본, 다른 리전의 암호화 object storage, 30분 주기, 웜 스탠바이 | R2 |
| 4 | auto-sync 상태에서 `argocd app rollback` | Git revert(1인 승인) + break-glass | R4 |
| 5 | ApplicationSet 기본 삭제 정책 | `preserveResourcesOnDeletion`, `create-update`, finalizer 없음 | R1 |
| 6 | controller 1개, 노드 장애 대비 없음 | tolerationSeconds 30, auto-repair, 알람, drill | R1 |
| 7 | K8s 1.29 / Argo CD 2.12 / ingress-nginx | 지원 버전, Gateway API, 업그레이드 리허설 | R3, 운영 |
| 8 | 장기 SA token, 권한 미정의 | IAM 단기 자격 증명, 최소 권한, 시크릿 매니저 | R3 |
| 9 | 폴링 180s | webhook + 폴링 120s fallback | R4 |
| 10 | `base` 변경이 모든 환경에 동시 반영 | 환경별 targetRevision | R4, 운영 |
