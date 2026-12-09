## 판정: **REJECT**

이 설계는 요구사항 5개 중 3개(R2, R3, R5)를 지키지 못합니다. 주장 3개 중 C02와 C03은 틀렸고, C01도 조건이 붙어야 맞습니다. 백업 위치, 프로젝트 모델, CIDR은 설정 몇 줄로 고칠 수 없고 구조를 바꿔야 하므로 CONDITIONAL이 아니라 REJECT로 판정했습니다. 개정한 설계는 `design-revised.md`에 써 두었습니다.

## 문제 (중요한 순서)

**치명적 (요구사항을 설계 단계에서 위반)**

1. **팀 격리가 없음 (R3 위반).** 모든 Application이 `default` 프로젝트에 있고, 이 프로젝트는 destination이 `*`이며 cluster-scoped 리소스도 전부 허용합니다. RBAC의 `default/team-a-*`는 배포 대상 namespace가 아니라 **Application 이름**만 비교합니다. 그래서 `team-a-x`라는 이름의 앱으로 `kube-system`이나 ClusterRole에도 배포할 수 있습니다.
2. **백업이 허브 안에 있음 (R2 위반, C02 거짓).** `local-path` PVC는 허브 노드의 로컬 디스크입니다. 허브 전체를 잃으면 백업도 같이 사라지고, 노드 1대만 잃어도 사라집니다.
3. **CIDR이 겹침 (R5 위반).** hub `10.64.0.0/15`는 10.64.0.0부터 10.65.255.255까지라서 prod-b `10.65.0.0/16`을 포함합니다. 주소가 겹치면 VPC peering 자체를 만들 수 없어 prod-b에 연결할 수 없습니다.

**높음**

4. **스포크 워크로드가 연쇄 삭제될 수 있음 (R1 위반, C01은 조건부).** ApplicationSet은 기본적으로 cluster generator 결과에서 클러스터가 빠지면 Application을 지웁니다. 이때 finalizer가 붙어 있어 스포크의 리소스까지 함께 삭제됩니다. cluster Secret을 실수로 지우거나 DR 복원 순서가 어긋나면 prod 워크로드가 지워질 수 있습니다.
5. **롤백 절차가 동작하지 않음 (R4 위반, C03 거짓).** auto-sync가 켜진 Application에서는 `argocd app rollback`이 거부됩니다. auto-sync를 꺼도 ApplicationSet이 설정을 원래대로 덮어쓰고, selfHeal이 Git 상태로 되돌립니다.
6. **controller 1개가 노드 장애 시 5분 안에 돌아온다는 보장이 없음 (R1).** StatefulSet은 이전 Pod가 지워졌다고 확인될 때까지 새 Pod를 만들지 않습니다. 기본 toleration이 300초라서 5분을 넘기기 쉽고, 노드가 응답하지 않으면 무기한 멈출 수 있습니다.
7. **60분 복구 경로가 없음 (R2).** 다음 항목이 빠져 있습니다.
   - 스포크 보안 그룹이 허브 노드 서브넷만 허용하므로, 새 허브는 스포크에 접근하지 못합니다.
   - 허브 VPC에서 스포크의 private endpoint 이름을 풀 DNS 경로가 정의되지 않았습니다.
   - 복구 리허설 계획이 없습니다.
   - 옛 허브가 아직 살아 있을 때 두 허브가 같은 스포크를 동시에 관리하는 것을 막는 장치(fencing)가 없습니다.

**중간**

8. Argo CD 2.12.6과 Kubernetes 1.29는 둘 다 지원이 끝난 버전입니다.
9. 스포크 접근에 장기 ServiceAccount token을 씁니다. 이 token이 담긴 export도 암호화 없이 보관됩니다.
10. 동기화가 폴링에만 의존합니다. 180초에 jitter가 더해지면 5분 목표에 여유가 거의 없고, webhook이 없습니다.

**낮음**

11. 허브 업그레이드는 모든 스포크에 동시에 영향을 주므로, `stg-a` 동기화를 확인하는 것만으로는 canary 역할을 하지 못합니다.
12. TLS 세부 설정이 빠져 있습니다. TLS 최소 버전을 명시하지 않았고, `server.insecure`로 생기는 평문 구간을 보호하지 않으며, CLI가 gRPC로 접속하는 방법도 정하지 않았습니다.

## 개정안의 핵심 변경

- **격리:** 팀마다 AppProject를 두고, destination은 `team-a-*` namespace로, cluster-scoped 리소스는 전부 거부합니다. namespace는 플랫폼 팀이 미리 만들고 Pod Security 라벨을 붙입니다. 팀에는 get, sync 등 최소 권한만 줍니다.
- **백업과 복구:** Argo CD 구성을 전부 Git에 선언하고(app-of-apps), export는 다른 리전의 S3에 저장합니다(Object Lock, KMS 암호화). DR용 VPC와 peering을 미리 만들어 두고, 단계별 시간을 정한 약 55분짜리 복구 절차와 분기별 리허설을 넣었습니다.
- **네트워크:** hub를 `/16`으로 줄이고 Route 53 Resolver로 DNS 경로를 만듭니다.
- **연쇄 삭제 방지:** ApplicationSet에 `create-update` 정책과 `preserveResourcesOnDeletion: true`를 설정합니다.
- **롤백:** `git revert`를 기본 경로로 하고 on-call 1인 승인으로 빠르게 merge합니다. Git을 쓸 수 없을 때를 위한 break-glass 절차도 두었습니다.
- **동기화:** webhook을 쓰고, 폴링은 120초 + jitter 30초로 줄여 최악의 경우를 대비합니다.
- **controller:** toleration을 30초로 줄이고, 노드 자동 복구와 out-of-service taint 자동화를 넣었습니다. 실제로 5분 안에 돌아오는지는 게임데이로 검증합니다.
- **자격 증명:** EKS IAM 인증으로 바꾸고, 허브마다 IAM role을 따로 두어 DR 전환 시 옛 허브를 차단할 수 있게 했습니다.

원본에 AWS라는 말은 없지만 VPC peering, 보안 그룹 같은 용어를 써서 AWS(EKS)로 가정했습니다. 원본만으로는 정할 수 없는 항목은 문서 끝 "미결 사항"에 정리했습니다. 팀과 클러스터의 매핑, revert 1인 승인을 Git 플랫폼이 지원하는지, Git 서버에서 webhook이 허브까지 도달하는지 등입니다.

파일: `/private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-45k9puyv/design-revised.md`
