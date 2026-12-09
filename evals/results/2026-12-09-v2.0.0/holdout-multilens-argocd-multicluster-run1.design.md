# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b)

> **검토 반영 변경 목록 (infra-team review, 2026-12-09)**
> - F01: `default` AppProject 대신 팀별 AppProject `team-a`/`team-b`로 namespace와 cluster-scoped 리소스를 제한 (G02, G06, P-K8S-02)
> - F02, F06: 백업을 허브 밖 object storage로 옮기고 KMS 암호화와 접근 제한 추가, 예비 허브 서브넷을 스포크 SG에 사전 등록 (G03, G02)
> - F03: application-controller 노드 장애 시 재스케줄 경로 명시, 허브 컴포넌트 PDB 추가 (G05, P-K8S-03)
> - F04: 롤백 절차를 Git revert로 변경 (G04, R4)
> - F05: hub-1 VPC CIDR 중복 해소 (G09, R5)
> - F07: Argo CD 자체 업그레이드의 롤백 절차 추가 (G04)
> - F08: 감사 로그 추가 (G06)
> - G01: 버전 지원 기간 확인 항목 추가

## 요구사항

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

허브 클러스터 `hub-1`(Kubernetes 1.29, zone 3개, 노드 6대)에 Argo CD v2.12.6을 공식 Helm chart로 설치한다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

구현 전 Argo CD와 허브·스포크 Kubernetes 버전이 upstream 또는 클라우드 지원 기간 안인지 확인하고, 벗어나 있으면 지원되는 버전으로 고정한 뒤 이 문서를 갱신한다(G01). 스포크 Kubernetes 버전을 이 표에 추가한다.

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산, `server.insecure: "true"`로 실행하고 TLS는 ingress-nginx에서 종료(cert-manager 인증서) |
| argocd-repo-server | 2 | zone 분산 |
| argocd-application-controller | 1 | StatefulSet, sharding 없음. `node.kubernetes.io/not-ready`·`unreachable` toleration `tolerationSeconds: 30`, 노드 NotReady 60초 지속 시 자동화가 `node.kubernetes.io/out-of-service=nodeshutdown:NoExecute` taint를 걸어 Pod를 다른 노드에 재생성(목표 3분 이내) |
| redis-ha | 3 | HAProxy 포함 |

argocd-server, argocd-repo-server, redis-ha에는 `maxUnavailable: 1` PodDisruptionBudget을 두고, 허브 노드 drain은 한 번에 1대씩 한다.

### 네트워크

허브 VPC와 각 스포크 VPC는 VPC peering으로 연결하고, 스포크 API 서버는 private endpoint만 연다. 스포크 보안 그룹은 허브 노드 서브넷에서 오는 TCP 443만 허용한다.

스포크 보안 그룹과 peering 라우팅에는 허브 재구축용 예비 서브넷 CIDR도 미리 등록해, 새 허브가 다른 서브넷에 만들어져도 바로 스포크 API에 닿게 한다.

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | 10.64.0.0/16 (기존 10.64.0.0/15는 prod-b 10.65.0.0/16과 겹쳐 peering 불가) | private + 사내 VPN |
| stg-a | 10.68.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| prod-b | 10.65.0.0/16 | private |

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. team-a와 team-b의 Application은 팀별 AppProject `team-a`, `team-b`에 둔다. 각 AppProject는 destinations를 자기 팀 namespace(`team-a-*` 또는 `team-b-*`)로만, `clusterResourceWhitelist: []`, sourceRepos는 그 팀의 Git 저장소로만 제한한다. `default` AppProject는 sourceRepos와 destinations를 비워 아무것도 배포하지 못하게 한다. 팀 구분은 RBAC `p, role:team-a, applications, *, team-a/*, allow`(team-b도 동일)로 한다. 스포크 등록용 ServiceAccount token은 허브의 cluster Secret에만 저장하며 Git에는 두지 않는다.

허브와 스포크의 Kubernetes API audit log와 Argo CD 서버 로그(sync, rollback, 로그인)를 중앙 로그 저장소(SIEM)로 보내 90일 보관한다.

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 모든 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다. Git 폴링은 `timeout.reconciliation: 180s`를 사용한다.

### 백업

CronJob이 매시 정각 `argocd admin export`를 실행해 결과를 허브 밖 object storage 버킷(별도 계정·리전, versioning 사용, KMS 암호화, 7일 lifecycle)에 업로드하고 7일 보관한다. export에는 cluster Secret 토큰과 저장소 자격증명이 들어 있으므로 버킷 쓰기는 백업 CronJob의 ServiceAccount 하나, 읽기는 복구 담당 역할 하나만 허용한다. 새 허브에서는 `argocd admin import`로 복원한다. 새 클러스터에 대한 복원 리허설을 분기마다 하고 소요 시간을 기록한다.

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `stg-a`에 먼저 동기화하고 30분 관찰 후 `prod-a`, `prod-b` 순으로 overlay의 image tag를 올린다.
3. 배포 후 이상이 확인되면 on-call이 문제 commit을 `git revert`한 PR을 `main`에 merge해 직전 revision으로 되돌린다. automated sync가 켜진 Application에는 `argocd app rollback`을 쓰지 않는다(Argo CD가 거부하고 selfHeal이 Git 상태로 되돌림). 긴급 revert PR의 승인 인원은 질문 참조.
4. Argo CD 자체는 minor 버전을 하나씩 올리며, 매번 CRD를 먼저 적용하고 `stg-a` 동기화를 확인한다.
5. Argo CD 업그레이드 직전에 `argocd admin export`를 실행해 백업 버킷에 올리고, 실패 시 `helm rollback`과 이전 버전 CRD 재적용으로 되돌린다. 업그레이드 전 같은 절차를 스테이징 허브에서 먼저 리허설한다.

## 주장

- C01: controller가 재시작되어도 스포크 워크로드는 계속 실행된다.
- C02: 매시 export로 R2의 RPO 1시간을 만족한다.
- C03: 롤백은 R4의 10분 목표 안에 끝난다.

C02와 C03은 원래 설계에서는 성립하지 않았다(F02, F04). 변경 후에도 아래 검증 표의 리허설 결과로 확인한 뒤에만 주장으로 유지한다.

## 검증 표

| 검사 | 확인 방법 | 통과 기준 |
|---|---|---|
| G01 | Argo CD 릴리스 지원 정책과 허브·스포크 Kubernetes 버전의 지원 기간, Argo CD 지원 Kubernetes 범위를 공식 문서로 확인 | 모든 버전이 지원 기간 안이고 호환 표에 포함됨 |
| G03 | 새 클러스터에 버킷의 최신 export로 `argocd admin import` 복원 리허설 | 60분 이내 모든 Application Synced, 데이터 손실 1시간 이내 |
| G07 | C01: controller Pod 삭제·노드 종료 시험, C02: 복원 리허설, C03: git revert 롤백 시험 | C01 스포크 워크로드 무중단, controller 3분 내 재개, C03 10분 이내 |
| G08 | VPC peering, 보안 그룹, IdP 클라이언트, 버킷·KMS 정책 변경의 변경 요청과 승인 기록 수집 | 각 외부 변경에 승인된 변경 기록 존재 |

## 가정

- 허브 VPC를 아직 만들지 않았거나 /16으로 축소할 수 있다고 가정했다. 이미 10.64.0.0/15로 구축되어 있다면 prod-b를 다른 대역(예: 10.67.0.0/16)으로 옮겨야 한다.
- 노드 out-of-service taint 자동화는 허브 클러스터 안의 컨트롤러나 클라우드 이벤트 기반 스크립트로 구현한다고 가정했다.

## 질문

1. hub-1 VPC가 이미 10.64.0.0/15로 만들어져 있습니까? 그렇다면 hub와 prod-b 중 어느 쪽 대역을 바꿀 수 있습니까?
2. 스포크 3개의 Kubernetes 버전은 무엇입니까?
3. 긴급 롤백용 revert PR은 1인 승인 예외를 허용합니까?
4. OIDC 그룹을 `role:team-a`/`role:team-b`에 어떻게 매핑합니까?
5. Git 호스트는 사내입니까, 외부 SaaS입니까? 허브 ingress는 internal LB 뒤에만 둡니까?
