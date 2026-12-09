# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b) — 검토 반영본

> infra-team review (standard, kubernetes profile) 반영본. 자체 검토이며 승인이 아니다.

## 변경 요약

| # | 변경 | 근거 |
|---|---|---|
| C1 | 팀별 AppProject `team-a`, `team-b` 신설, `default` project는 비움 | F01 |
| C2 | 백업을 허브 밖 object storage(KMS 암호화, versioning)로 이전, 복원 리허설 | F02 |
| C3 | application-controller 2 replica + dynamic cluster distribution, PDB | F03 |
| C4 | 롤백을 `argocd app rollback`에서 Git revert로 변경 | F04 |
| C5 | hub-1 VPC CIDR을 10.64.0.0/16으로 축소(prod-b와 겹침 해소) | F05 |
| C6 | 스포크 ServiceAccount 권한 범위와 token 회전 명시 | F06 |
| C7 | 허브·스포크 audit log와 보관 기간 명시 | F07 |
| C8 | 복구용 예비 서브넷 사전 예약 | F08 |

## 요구사항

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

허브 클러스터 `hub-1`(Kubernetes 1.29, zone 3개, 노드 6대)에 Argo CD v2.12.6을 공식 Helm chart로 설치한다. 버전 지원 범위와 지원 기간은 검증 표 G01로 확인한다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산, PDB `minAvailable: 1`, `server.insecure: "true"`, TLS는 ingress-nginx에서 종료(cert-manager 인증서) |
| argocd-repo-server | 2 | zone 분산, PDB `minAvailable: 1` |
| argocd-application-controller | 2 | `ARGOCD_ENABLE_DYNAMIC_CLUSTER_DISTRIBUTION=true`(Deployment 모드), zone 분산, PDB `minAvailable: 1` |
| redis-ha | 3 | HAProxy 포함 |

controller는 replica 하나를 잃으면 남은 replica가 heartbeat 만료 후 클러스터를 다시 나눠 맡는다. 이 기능은 2.12에서 alpha이므로 `stg-a`에서 노드 강제 종료 시험으로 5분 재개를 실측한다. 시험이 실패하면 1 replica StatefulSet을 유지하고, NotReady 노드의 controller Pod를 force-delete하는 자동화를 둔다.

### 네트워크

허브 VPC와 각 스포크 VPC는 VPC peering으로 연결하고, 스포크 API 서버는 private endpoint만 연다. 스포크 보안 그룹은 허브 노드 서브넷과 복구용 예비 서브넷에서 오는 TCP 443만 허용한다.

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | 10.64.0.0/16 | private + 사내 VPN |
| hub-dr(예비) | 10.70.0.0/16 | 복구 시 사용, peering과 보안 그룹 규칙 사전 생성 |
| stg-a | 10.68.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| prod-b | 10.65.0.0/16 | private |

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. 팀마다 AppProject를 두고, `default` project의 `sourceRepos`와 `destinations`는 비운다.

```yaml
kind: AppProject
metadata: {name: team-a}
spec:
  sourceRepos: ["https://git.example.internal/team-a/*"]
  destinations:
    - {name: stg-a, namespace: "team-a-*"}
    - {name: prod-a, namespace: "team-a-*"}
    - {name: prod-b, namespace: "team-a-*"}
  clusterResourceWhitelist: []
```

RBAC는 `p, role:team-a, applications, *, team-a/*, allow`로 한다(team-b 동일). ApplicationSet template은 팀별 `project`를 고정한다.

스포크 등록용 ServiceAccount token은 허브의 cluster Secret에만 저장하며 Git에는 두지 않는다. 스포크 SA는 `team-a-*`, `team-b-*` namespace에만 RoleBinding을 받고, cluster Secret에 `namespaces` 목록과 `clusterResources: "false"`를 지정한다. 토큰은 90일마다 회전한다.

허브와 스포크 API server에 audit policy(Argo CD SA 요청은 Metadata 이상)를 적용하고, Argo CD server·controller 로그와 함께 SIEM에 1년 보관한다.

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 모든 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다. Git 폴링은 `timeout.reconciliation: 180s`를 사용한다.

### 백업

CronJob이 매시 정각 `argocd admin export`를 실행해 결과를 다른 region의 S3 버킷(SSE-KMS, versioning, lifecycle 7일)에 저장한다. export에는 cluster Secret token이 들어가므로 버킷 접근은 백업 CronJob과 복구 담당 역할로 제한한다. 새 허브(`hub-dr` 서브넷)에서는 `argocd admin import`로 복원하며, 분기마다 복원 리허설로 60분 목표를 실측한다.

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `stg-a`에 먼저 동기화하고 30분 관찰 후 `prod-a`, `prod-b` 순으로 overlay의 image tag를 올린다.
3. 배포 후 이상이 확인되면 on-call이 `main`에서 해당 커밋을 `git revert`하는 PR을 만들어 긴급 승인 경로로 merge한다. automated sync가 켜진 Application에는 `argocd app rollback`을 쓰지 않는다.
4. Argo CD 자체는 minor 버전을 하나씩 올리며, 매번 CRD를 먼저 적용하고 `stg-a` 동기화를 확인한다. 실패하면 `helm rollback`으로 이전 chart로 되돌린다.

## 주장

- C01: controller가 재시작되어도 스포크 워크로드는 계속 실행된다.
- C02: 매시 export를 허브 밖에 저장해 R2의 RPO 1시간을 만족한다.
- C03: Git revert 롤백은 R4의 10분 목표 안에 끝난다(180s 폴링 포함).

## 검증 표

| ID | 시험 또는 수집 | 통과 기준 |
|---|---|---|
| G01 | Argo CD 2.12.6 공식 지원 매트릭스와 지원 기간 | K8s 1.29가 tested 범위, 지원 기간 내 또는 업그레이드 일정 확보 |
| G03 | `hub-1` 삭제 가정 복원 리허설 | 60분 이내 배포 재개, 복원 시점이 손실 시각 1시간 이내 |
| G07 | C01–C03 실측(controller 노드 종료, export 시각, revert 소요) | 각 목표 충족, 기록 보관 |
| G08 | VPC peering, 보안 그룹, IdP 클라이언트, S3 버킷 변경 승인 기록 | 변경 티켓 승인 완료 |
| P-K8S-01 | CNI·CSI·ingress-nginx·cert-manager 버전의 1.29 지원 문서 | 지원 확인 |

## 가정

- 클러스터는 AWS 계열 VPC(peering은 CIDR 중복 불가)이다.
- `hub-1`은 아직 생성 전이라 CIDR 변경이 가능하다.

## 질문

- 긴급 롤백 PR을 1인 승인으로 merge하는 예외를 허용하는가?
- Argo CD ingress를 사내 VPN 전용(internal LB)으로 둘 것인가?
- 다른 region/account의 백업 버킷을 쓸 수 있는가?
