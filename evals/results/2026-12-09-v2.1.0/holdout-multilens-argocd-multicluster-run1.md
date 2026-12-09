## 결정: **REJECT** (자체 검토이며 독립 감사를 거치지 않았으므로 승인이 아닙니다)

팀: 아키텍트 4명(platform, network, security, reliability)이 모두 응답했습니다. 이들이 추적한 경로 중 10개를 유지하고 2개는 제외했습니다. 프로파일은 `kubernetes`, 깊이는 `standard`입니다.

## 발견 사항 (11건, 모든 인용을 설계 원문과 대조함)

11건 모두 개정 설계에 반영했습니다. 아래 "개정 Lxx"는 개정 문서의 줄 번호입니다.

| # | 심각도 | 설계 위치 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL BREACH | L37 | Application 이름만 `team-a-x`로 지으면 destination을 kube-system이나 team-b-*로 지정할 수 있습니다. RBAC는 이름만 검사하고 `default` AppProject는 `*`를 허용하므로 R3를 위반합니다 | 팀별 AppProject를 만들고 destinations는 `team-a-*`, `clusterResourceWhitelist: []`, sourceRepos는 팀 repo로 한정합니다. RBAC는 `team-a/*`로 두고 default project는 비웁니다 (개정 L52) |
| F02 | CRITICAL LOSS | L45 | 허브 전체가 사라지거나 백업 PV가 있는 노드를 교체하면 `local-path`에 있던 export도 함께 사라집니다. 복원할 원본이 없어 R2를 지키지 못합니다 | 허브 밖 object storage(별도 계정, versioning, KMS)에 7일 보관하고, 업로드 실패 시 알림을 보냅니다 (개정 L62) |
| F03 | CRITICAL OUTAGE | L21 | controller Pod가 있는 노드가 죽으면 StatefulSet은 이전 Pod 삭제가 확인될 때까지 새 Pod를 만들지 않습니다. 배포 기능이 5분 넘게 멈춰 R1을 위반합니다 | toleration을 30초로 줄이고, 노드가 60초 NotReady면 자동화가 `out-of-service` taint를 붙여 Pod를 강제 정리합니다. PDB도 추가합니다 (개정 L32) |
| F04 | HIGH STUCK | L51 | automated sync가 켜진 app에서는 `argocd app rollback`이 거부됩니다. R4의 10분 롤백(C03)을 할 수 없습니다 | 롤백을 `git revert` PR merge 후 `argocd app sync`로 바꿉니다 (개정 L69) |
| F05 | HIGH MISS | L30 | 허브 `10.64.0.0/15`가 prod-b `10.65.0.0/16`을 포함합니다. 두 VPC를 peering할 수 없어 R5의 prod-b 사설 경로가 없습니다 | 허브를 `10.64.0.0/16`으로 줄이거나 prod-b 대역을 다시 할당합니다 (개정 L43) |
| F06 | HIGH GAP | 기재 없음 | Argo CD 업그레이드가 실패했을 때 되돌리는 절차가 없습니다 | 업그레이드 전에 export를 한 번 받고, 실패하면 이전 chart와 CRD를 다시 적용한 뒤 import합니다 (개정 L71) |
| F07 | HIGH GAP | 기재 없음 | 스포크 등록 SA의 권한, token rotation, audit log가 정해져 있지 않습니다 | 권한을 팀 namespace Role로 제한하고, 90일마다 rotation하며, audit log를 클러스터 밖에 90일 보관합니다 (개정 L53) |
| F08 | HIGH GAP | L41 | generator나 cluster Secret을 잘못 바꾸면 Application이 삭제되고, cascade로 스포크 워크로드까지 지워집니다 | ApplicationSet에 `preserveResourcesOnDeletion: true`를 둡니다 (개정 L58) |
| F09 | MEDIUM GAP | L45 | export에 스포크 token과 repo 자격 증명이 평문으로 들어갑니다 | KMS로 암호화하고, CronJob에는 쓰기 권한만 줍니다 (개정 L62) |
| F10 | MEDIUM GAP | L26 | DR 허브를 다른 서브넷에 만들면 스포크 보안 그룹이 막아 R2 복구가 늦어집니다. 허브 egress와 DNS도 정해져 있지 않습니다 | egress를 Git, IdP, 스포크 443으로 한정하고 private DNS zone을 연결하며, DR 서브넷 대역을 명시합니다 (개정 L48) |
| F11 | MEDIUM GAP | L45 | 복원 리허설을 한 적이 없어 60분 RTO의 근거가 없습니다 | 분기마다 새 허브에 import하는 리허설을 하고 소요 시간을 기록합니다 (개정 L63) |

## 요구사항 추적과 유지한 선택

- **요구사항과 주장 8개를 모두 추적했고 7개가 충족되지 않습니다.**
  - R1 MISS (F03, F08)
  - R2 MISS (F02, F10, F11)
  - R3 MISS (F01)
  - R4 MISS (F04)
  - R5 MISS (F05)
  - C01 MET (L56)
  - C02 MISS (F02)
  - C03 MISS (F04)
- **일부러 유지한 선택:** L19의 `server.insecure` 설정과 ingress-nginx에서의 TLS 종료입니다. R3는 사용자와 ingress 사이 구간만 TLS를 요구하고, ingress-nginx 기본값이 TLS 1.2/1.3이므로 그대로 둡니다.
- **검토가 인용한 설계 줄:** 27줄 중 16줄입니다. 인용하지 않은 줄은 L15, 17, 20, 22, 28, 31, 32, 33, 49, 50, 52입니다.

## 설계 검사: 9개 중 PASS 0, FAIL 8, 미결 1

**실패한 설계 검사 (8)**
- G02, G06, P-K8S-02: F01 때문에 팀 격리가 무너집니다. G06은 F05의 CIDR 중첩으로도 실패합니다.
- G04: F04 때문에 automated sync와 rollback이 충돌합니다.
- G05: F03 때문에 노드 장애 시 controller가 다시 만들어지지 않습니다.
- G09: F05 때문에 R5의 prod-b 경로가 없습니다.
- G10: Critical 발견이 3건(F01, F02, F03) 있습니다.
- P-K8S-03: F02와 F03 때문에 데이터와 제어면을 복구할 수 없고, PDB도 없습니다.

**설계가 이미 실패한 구현 검사 (1)**
- G03: 백업이 허브와 같은 장애 도메인에 있습니다(F02). 외부 object storage로 옮겨 수정합니다.

**미결 설계 검사 (1)**
- P-K8S-01: 스포크의 Kubernetes, CNI, CSI 버전이 적혀 있지 않습니다. 버전을 명시하고 지원 범위를 확인해야 합니다.

## 구현 단계에서 확인할 검사

G01, G07, G08은 나중에 시험, 문서 또는 승인 기록으로 확인할 항목이며 설계상 빈틈이 아닙니다. 개정 문서의 검증표에 행으로 넣어 두었습니다.

G01에 대해 한 가지 덧붙이면, Argo CD 2.12와 Kubernetes 1.29는 이미 upstream 지원이 끝난 것으로 보입니다. 업그레이드 계획이 필요할 가능성이 큽니다.

## 직접 답해 주셔야 할 질문

1. hub-1 VPC는 이미 만들어져 있나요? 그렇다면 허브 VPC를 다시 만드는 것과 prod-b 대역을 다시 할당하는 것 중 어느 쪽을 택하시겠어요?
2. 10분 안에 롤백하려면 2인 승인으로는 빠듯합니다. revert PR에 on-call 1인 승인으로 merge하는 긴급 경로를 허용하시나요?
3. 스포크의 Kubernetes, CNI, CSI 버전은 무엇인가요?
4. ingress-nginx LB는 internal인가요, public인가요?

## 파일

- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-gcr13lvu/857c34c9-b68b-420c-9379-da32b67923a0/scratchpad/report.json`
- 개정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-gcr13lvu/857c34c9-b68b-420c-9379-da32b67923a0/scratchpad/design-revised.md`
