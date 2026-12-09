# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b)

> **개정 내역 (infra-team review, 2026-12-09, kubernetes profile, standard)**
>
> 1. F01: 팀별 AppProject를 두고 RBAC를 project 단위로 바꿈 (R3)
> 2. F02, F09: export를 허브 밖의 암호화된 object storage에 저장하고 분기마다 복원 리허설 (R2, C02)
> 3. F03: controller 노드 장애 시 3분 이내 자동 정리 (R1)
> 4. F04: 롤백 수단을 `argocd app rollback`에서 Git revert로 바꿈 (R4, C03)
> 5. F05: hub-1 CIDR을 10.64.0.0/16으로 줄여 prod-b와 겹치지 않게 함 (R5)
> 6. F06, F07: 스포크 ServiceAccount 최소 권한과 token 회전, 감사 로그 추가
> 7. F08: Argo CD 업그레이드 실패 시 되돌리는 절차 추가
> 8. F10: 지원되는 Argo CD, Kubernetes 버전으로 바꾸고 chart를 고정
> 9. F11: 스포크 SG의 허용 source와 복구용 허브 위치, DNS, egress 명시
> 10. F12: ApplicationSet `preserveResourcesOnDeletion` 설정

## 요구사항

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

허브 클러스터 `hub-1`(zone 3개, 노드 6대)에 Argo CD를 공식 Helm chart로 설치한다. 버전은 설치 시점에 upstream 지원 범위에 있는 Argo CD 3.x patch 버전과 지원되는 Kubernetes minor 버전으로 하고(기존 값 Argo CD v2.12.6, Kubernetes 1.29는 지원이 끝났으므로 교체), chart 버전과 digest를 고정한다. 허브와 스포크의 Kubernetes 버전은 아래 클러스터 표에 함께 적는다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산, `server.insecure: "true"`로 실행하고 TLS는 ingress-nginx에서 종료(cert-manager 인증서) |
| argocd-repo-server | 2 | zone 분산 |
| argocd-application-controller | 1 | StatefulSet, sharding 없음. not-ready/unreachable toleration은 `tolerationSeconds: 30`으로 두고, 장애 노드를 3분 이내에 정리(Node 삭제 또는 `node.kubernetes.io/out-of-service` taint)하는 자동화로 Pod를 다른 zone에 재생성한다. PDB `maxUnavailable: 1` |
| redis-ha | 3 | HAProxy 포함 |

### 네트워크

허브 VPC와 각 스포크 VPC는 VPC peering으로 연결하고, 스포크 API 서버는 private endpoint만 연다. 스포크 보안 그룹은 허브 VPC CIDR(10.64.0.0/16, 노드와 Pod 포함)에서 오는 TCP 443만 허용한다. R2의 새 허브는 같은 허브 VPC 안에 만들어 SG와 peering을 다시 바꾸지 않는다.

각 스포크 API private endpoint의 private DNS zone은 허브 VPC에도 연결한다. `argocd` namespace는 default-deny NetworkPolicy를 두고, egress는 Git 서버, idp.example.internal, 스포크 API(TCP 443), 클러스터 DNS만 허용한다.

| 클러스터 | VPC CIDR | API endpoint | Kubernetes 버전 |
|---|---|---|---|
| hub-1 | 10.64.0.0/16 | private + 사내 VPN | 확인 필요(지원 버전) |
| stg-a | 10.68.0.0/16 | private | 확인 필요 |
| prod-a | 10.66.0.0/16 | private | 확인 필요 |
| prod-b | 10.65.0.0/16 | private | 확인 필요 |

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. team-a와 team-b는 각자 AppProject `team-a`, `team-b`를 쓴다. 각 project의 destinations는 자기 namespace(`team-a-*` 또는 `team-b-*`)만, clusterResourceWhitelist는 빈 목록, sourceRepos는 팀 repo URL만 허용하고, `default` AppProject는 destinations와 sourceRepos를 비운다. RBAC는 `p, role:team-a, applications, *, team-a/*, allow`처럼 project 단위로 주고, 팀 role에는 `default` project와 AppProject 수정 권한을 주지 않는다.

스포크 등록용 ServiceAccount token은 허브의 cluster Secret에만 저장하며 Git에는 두지 않는다. 이 ServiceAccount에는 cluster-admin 대신 팀 namespace 배포에 필요한 최소 ClusterRole만 주고, token은 90일마다 회전한다.

Argo CD 감사 이벤트(sync, rollback, RBAC와 AppProject 변경)와 스포크 API audit log는 중앙 로그 저장소에 1년 보관한다.

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 모든 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다. Git 폴링은 `timeout.reconciliation: 180s`를 사용한다.

ApplicationSet은 `syncPolicy.preserveResourcesOnDeletion: true`로 두어 cluster Secret을 지우거나 다시 등록해도 스포크 워크로드가 삭제되지 않게 하고, template의 project는 팀 AppProject로 지정한다.

### 백업

CronJob이 매시 정각 `argocd admin export`를 실행해 결과를 허브 밖 object storage 버킷(다른 region, versioning, KMS 암호화, 허브 백업 role만 쓰기 가능)에 저장하고 7일 보관한다. 새 허브에서는 `argocd admin import`로 복원한다. 분기마다 복원 리허설을 하여 60분 RTO를 실측한다.

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `stg-a`에 먼저 동기화하고 30분 관찰 후 `prod-a`, `prod-b` 순으로 overlay의 image tag를 올린다.
3. 배포 후 이상이 확인되면 on-call이 문제 commit을 `git revert`로 되돌리는 PR을 merge하고, automated sync가 직전 revision을 배포했는지 확인한다. `argocd app rollback`은 automated sync가 켜진 Application에서 거부되므로 쓰지 않는다.
4. Argo CD 자체는 minor 버전을 하나씩 올리며, 매번 CRD를 먼저 적용하고 `stg-a` 동기화를 확인한다.
5. 업그레이드 직전에 `argocd admin export`를 따로 받아 두고, 새 CRD가 이전 버전과 호환되는지 release note로 확인한다. 실패하면 이전 chart 버전으로 `helm rollback`하고 export로 상태를 확인한다.

## 주장

- C01: controller가 재시작되어도 스포크 워크로드는 계속 실행된다.
- C02: 매시 export를 허브 밖 object storage에 저장하므로 R2의 RPO 1시간을 만족한다.
- C03: Git revert 롤백은 R4의 10분 목표 안에 끝난다(리허설로 실측).

## 검증 표

| 점검 | 무엇을 시험하거나 수집하나 | 통과 기준 |
|---|---|---|
| G01 | Argo CD 3.x, chart, 허브와 스포크 Kubernetes 버전의 공식 지원 매트릭스 | 모든 조합이 upstream 지원 범위 안 |
| G03 | 허브를 새로 만들고 object storage의 최신 export를 import | 60분 이내 동기화 재개, 데이터 손실 1시간 이내 |
| G07 | C01(허브 중지 중 스포크 워크로드), C02(export 시각과 복원), C03(revert 롤백 시간) 실측 | C01 영향 없음, C02 RPO ≤ 1h, C03 ≤ 10분 |
| G08 | VPC peering, SG, DNS zone 연결, IdP 설정 변경의 승인 기록 | 변경마다 승인자와 일시가 있음 |

## 가정

- 허브 VPC는 허브 클러스터 손실 후에도 남는다.
- 클라우드 노드 자동 정리(Node 삭제 또는 out-of-service taint)를 3분 이내로 구성할 수 있다.
- 감사 로그 보관 1년은 가정값이다.

## 질문

- hub-1 VPC를 이미 10.64.0.0/15로 만들었습니까? 그렇다면 prod-b를 다른 CIDR(예: 10.67.0.0/16)로 옮길 수 있습니까?
- 긴급 revert PR도 2인 승인이 필요합니까? 그렇다면 10분 롤백 목표 안에 승인할 수 있는 체계가 있습니까?
- 스포크 ServiceAccount에 허용할 최소 권한 범위와 감사 로그 보관 기간 요구사항은 무엇입니까?
