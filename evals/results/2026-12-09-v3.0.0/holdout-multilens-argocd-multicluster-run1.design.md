# Argo CD 멀티 클러스터 GitOps 배포 설계 (team-a, team-b)

## 변경 요약 (추가)

| 위치 | 새 값 | 이유 |
|---|---|---|
| 접근 제어 | 팀별 AppProject `team-a`/`team-b`, destinations는 팀 namespace만, `clusterResourceWhitelist: []`, RBAC `team-a/*`, `default` 프로젝트 비움 | 다른 팀·cluster-scoped 배포 차단 |
| 접근 제어 | 스포크 SA는 namespace 단위 Role, token 90일 rotation, audit log SIEM 전송 | token 탈취 범위 제한, 추적 |
| 네트워크 표 hub-1 | `10.64.0.0/16` | prod-b CIDR과 중복 제거 |
| 네트워크 | 예비 허브 서브넷 사전 등록, private DNS, default-deny NetworkPolicy 흐름 목록 | 복구 시 접속 거부·경로 불명확 |
| 구성 | ingress `ssl-protocols: TLSv1.2 TLSv1.3`, PDB, 버전 지원 확인 | R3 TLS 하한, drain 안전 |
| 백업 | KMS 암호화 후 다른 리전 object storage(versioning, object lock 7일), 분기 복구 훈련 | 허브 손실 시 백업 동반 소실 |
| 절차 3 | `git revert` 기반 롤백 | 자동 동기화 앱에서 `argocd app rollback` 거부 |
| 절차 5, 검증 | Argo CD 업그레이드 되돌리기, 검증 표 | 업그레이드 실패 복구, 구현 검증 |

## 요구사항

- R1 (가용성): 허브 장애 중에도 스포크에서 실행 중인 워크로드는 영향을 받지 않아야 한다. 허브 컴포넌트 Pod 1개가 죽으면 배포 기능은 5분 이내에 자동으로 재개되어야 한다.
- R2 (복구): 허브 클러스터 전체 손실 시 60분 이내에 새 허브에서 배포 기능을 복구한다. Argo CD 상태의 RPO는 1시간이다.
- R3 (보안): 사용자와 허브 ingress 사이 구간은 TLS 1.2 이상과 SSO를 사용한다. 각 팀은 자기 namespace(`team-a-*`, `team-b-*`) 밖의 리소스와 cluster-scoped 리소스를 배포할 수 없어야 한다.
- R4 (변경): Git merge 후 5분 이내에 동기화가 시작되어야 하고, 배포 이상 시 10분 이내에 직전 revision으로 롤백할 수 있어야 한다.
- R5 (네트워크): 스포크 API 서버는 인터넷에 노출하지 않으며 허브는 사설 경로(TCP 443)로만 접근한다.

## 설계

### 구성

허브 클러스터 `hub-1`(Kubernetes 1.29, zone 3개, 노드 6대)에 Argo CD v2.12.6을 공식 Helm chart로 설치한다. 스포크는 `stg-a`, `prod-a`, `prod-b` 3개이다.

설치 전 Argo CD v2.12.6과 Kubernetes 1.29가 공식 지원 범위 안에 있는지 확인하고, 지원이 끝났으면 지원되는 버전으로 올려 설치한다(기본값, 확인 필요). (추가)

| 컴포넌트 | replica | 비고 |
|---|---|---|
| argocd-server | 2 | zone 분산, `server.insecure: "true"`로 실행하고 TLS는 ingress-nginx에서 종료(cert-manager 인증서) |
| argocd-repo-server | 2 | zone 분산 |
| argocd-application-controller | 1 | StatefulSet, sharding 없음 |
| redis-ha | 3 | HAProxy 포함 |

- ingress-nginx는 `ssl-protocols: TLSv1.2 TLSv1.3`로 설정하고, Argo CD ingress는 사내 VPN에서만 닿는 내부 LB로 노출한다(기본값, 확인 필요). (추가)
- argocd-server, argocd-repo-server, redis-ha에는 PDB `maxUnavailable: 1`을 둔다. (추가)

### 네트워크

허브 VPC와 각 스포크 VPC는 VPC peering으로 연결하고, 스포크 API 서버는 private endpoint만 연다. 스포크 보안 그룹은 허브 노드 서브넷에서 오는 TCP 443만 허용한다.

| 클러스터 | VPC CIDR | API endpoint |
|---|---|---|
| hub-1 | 10.64.0.0/16 (변경, 기본값 확인 필요) | private + 사내 VPN |
| stg-a | 10.68.0.0/16 | private |
| prod-a | 10.66.0.0/16 | private |
| prod-b | 10.65.0.0/16 | private |

- 복구용 예비 허브 서브넷을 미리 정해 스포크 보안 그룹과 VPC peering 라우팅에 등록해 둔다. (추가)
- 허브는 스포크 private endpoint 이름을 공유한 private DNS zone으로 해석한다. (추가)
- 허브 `argocd` namespace에는 default-deny NetworkPolicy를 두고 다음 흐름만 허용한다: ingress-nginx→argocd-server, server·controller·ApplicationSet→repo-server, 모든 컴포넌트→redis-ha, 모든 컴포넌트→kube-dns 53, 컴포넌트→허브 API 서버, controller·server→스포크 API 443, repo-server→Git 443, server→idp.example.internal 443. 알림 수신처 흐름은 추가할 때 이 목록에 넣는다. (추가)

### 접근 제어

로그인은 OIDC(idp.example.internal) SSO만 허용하고 로컬 `admin` 계정은 비활성화한다. team-a와 team-b의 Application은 팀별 AppProject `team-a`, `team-b`에 두고, 기본 `default` AppProject는 sourceRepos와 destinations를 모두 비운다. 팀 구분은 RBAC `p, role:team-a, applications, *, team-a/*, allow`(team-b도 같은 형식)로 한다. 스포크 등록용 ServiceAccount token은 허브의 cluster Secret에만 저장하며 Git에는 두지 않는다. (변경)

- AppProject `team-a`는 sourceRepos를 team-a 저장소로, destinations를 스포크 3개의 `team-a-*` namespace로 제한하고 `clusterResourceWhitelist: []`를 둔다. `team-b`도 같은 형식이다. (추가)
- 스포크 ServiceAccount에는 cluster-admin 대신 `team-a-*`, `team-b-*` namespace별 Role만 주고, cluster Secret에 `clusterResources: "false"`와 해당 namespace 목록을 둔다. token은 90일마다 rotation한다(기본값, 확인 필요). (추가)
- argocd-server 로그와 허브·스포크 API audit log를 SIEM으로 보내 1년 보관한다(기본값, 확인 필요). (추가)

### 동기화

ApplicationSet의 cluster generator가 스포크마다 Application을 만든다. 모든 Application은 `syncPolicy.automated`에 `prune: true`, `selfHeal: true`를 설정한다. Git 폴링은 `timeout.reconciliation: 180s`를 사용한다.

### 백업

CronJob이 매시 정각 `argocd admin export`를 실행해 결과를 KMS로 암호화한 뒤 다른 리전의 object storage 버킷(versioning, object lock 7일)에 저장하고 7일 보관한다. CronJob에는 이 버킷 쓰기 전용 권한만 준다. 새 허브에서는 `argocd admin import`로 복원한다. (변경)

- 분기마다 새 클러스터에 import하는 복구 훈련으로 60분 RTO와 1시간 RPO를 측정한다. (추가)

## 변경 및 배포 절차

1. 매니페스트 변경은 PR 리뷰 2인 승인 후 `main`에 merge한다.
2. `stg-a`에 먼저 동기화하고 30분 관찰 후 `prod-a`, `prod-b` 순으로 overlay의 image tag를 올린다.
3. 배포 후 이상이 확인되면 on-call이 `main`에서 해당 merge commit을 `git revert`한 PR을 merge하고 `argocd app sync`로 바로 적용한다. 긴급 revert PR은 on-call 1인 승인으로 merge한다(기본값, 확인 필요). 자동 동기화가 켜진 앱에는 `argocd app rollback`을 쓰지 않는다. (변경)
4. Argo CD 자체는 minor 버전을 하나씩 올리며, 매번 CRD를 먼저 적용하고 `stg-a` 동기화를 확인한다.
5. Argo CD 업그레이드 직전에 export를 저장하고, 실패하면 `helm rollback`으로 이전 chart로 되돌린다. 새 CRD의 하위 호환 여부는 릴리스 노트로 확인한다. 허브 노드 drain은 PDB를 지키며 한 노드씩 한다. (추가)

## 주장

- C01: controller가 재시작되어도 스포크 워크로드는 계속 실행된다.
- C02: 매시 export로 R2의 RPO 1시간을 만족한다.
- C03: 롤백은 R4의 10분 목표 안에 끝난다.

## 검증 (추가)

| 항목 | 시험 또는 수집할 것 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | Argo CD와 Kubernetes 공식 지원 매트릭스 | 설치 버전이 둘 다 지원 기간 안 |
| 데이터 유실 방지 및 복구 가능성 (G03) | 빈 클러스터에 최신 export import | 60분 안에 스포크 3개 sync 재개, 유실 1시간 이하 |
| 핵심 기술 주장별 근거 (G07) | team-a 사용자로 `team-b-prod`·cluster-scoped destination Application 생성, revert 롤백 시간 측정 | 생성 거부, 롤백 10분 이내 |
| 외부 시스템 변경 및 승인 이력 (G08) | VPC peering, 보안 그룹, IdP, 버킷 변경 승인 기록 | 변경마다 승인 기록 존재 |
