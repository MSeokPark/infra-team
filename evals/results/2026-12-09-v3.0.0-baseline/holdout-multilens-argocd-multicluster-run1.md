## 판정: **REJECT**

원안은 이대로는 구축할 수 없습니다. 허브와 prod-b의 CIDR이 겹쳐서 peering을 만들 수 없습니다. 또 R2, R3, R4는 설계 자체가 요구사항을 만족하지 못하고, 주장 C02와 C03도 사실이 아닙니다. 고칠 범위가 조건만 붙여 통과시킬 수준을 넘습니다.

## 문제 (중요한 순서)

1. **CIDR이 겹칩니다 (R5).** `hub-1`의 10.64.0.0/15는 10.64.0.0–10.65.255.255 범위라서 `prod-b` 10.65.0.0/16을 포함합니다. 겹치는 VPC끼리는 peering이 안 되므로 prod-b를 관리할 수 없습니다.

2. **팀 격리가 안 됩니다 (R3).** 모든 Application이 `default` AppProject에 있고, 이 프로젝트는 destinations와 sourceRepos가 `*`이며 cluster-scoped 리소스도 허용합니다. RBAC 규칙 `default/team-a-*`는 Application **이름**만 제한합니다. 그래서 team-a가 `team-a-x`라는 이름으로 `kube-system`을 대상으로 하거나 ClusterRoleBinding을 배포하는 Application을 만들 수 있습니다.

3. **백업이 허브와 함께 사라집니다 (R2, C02 거짓).** 백업 위치가 허브 자신의 `local-path` PVC입니다. 이 PVC는 노드 디스크라서 노드 하나만 잃어도 백업이 없어지고, R2가 가정하는 허브 전체 손실 때는 당연히 함께 없어집니다. export에는 클러스터 token도 들어 있는데 암호화하지 않습니다.

4. **적어 둔 롤백 절차가 동작하지 않습니다 (R4, C03 거짓).** auto-sync가 켜진 Application에서는 `argocd app rollback`이 거부됩니다. auto-sync를 끄더라도 ApplicationSet이 설정을 되돌리고, selfHeal이 Git 상태로 다시 맞춥니다.

5. **워크로드가 연쇄 삭제될 수 있습니다 (R1).** cluster generator는 cluster Secret이 사라지거나 라벨이 바뀌면 Application을 삭제합니다. 여기에 `prune`과 finalizer가 붙어 있으면 스포크의 워크로드까지 지워집니다. DR 복원 중에 Secret이 늦게 들어와도 같은 일이 생길 수 있습니다.

6. **노드 장애 시 controller가 5분 안에 돌아온다는 보장이 없습니다 (R1).** controller는 replica 1개인 StatefulSet입니다. 노드가 응답하지 않으면 기존 Pod가 Terminating에 머물고, 그동안 대체 Pod가 생기지 않습니다. 기본 축출 대기 시간 300초만으로도 5분을 넘깁니다.

7. **지원이 끝난 버전을 씁니다.** 2026-12 기준 K8s 1.29와 Argo CD 2.12는 지원이 끝났고, ingress-nginx는 2026-03에 유지보수가 종료됐습니다. 업그레이드 절차도 문제입니다. 허브를 올리면 모든 스포크가 동시에 영향을 받으므로 "stg-a 동기화 확인"은 단계적 검증이 되지 않습니다. 3.0의 breaking change도 다루지 않았습니다.

8. **스포크 자격 증명이 위험합니다.** 장기 SA token을 쓰고 권한 범위를 정하지 않았습니다. 교체 절차도 없습니다.

9. **DR 네트워크를 미리 준비하지 않았습니다 (R2).** 새 허브용 peering과 보안 그룹이 없어서, 복구 때 새로 만들면 60분 RTO를 넘길 수 있습니다.

10. **단계적 배포를 우회할 수 있습니다.** 공통 `base`를 바꾸면 auto-sync로 prod까지 동시에 반영됩니다.

11. **동기화 시작 시간이 빠듯합니다 (R4).** 180초 폴링에 jitter를 더하면 5분에 근접합니다. webhook이 없습니다.

12. **기타 (경미).** CLI가 gRPC를 써야 하는데 ingress 설정이 정해지지 않았습니다. 스포크 보안 그룹 규칙의 출발지(노드 서브넷)가 실제 Pod egress IP와 다를 수 있습니다. 허브의 egress를 제한하는 NetworkPolicy가 없습니다.

## 개정 설계

`design-revised.md`에 작성했습니다. 주요 변경은 다음과 같습니다.
- **네트워크:** hub를 10.64.0.0/16으로 줄이고, DR 허브용으로 10.67.0.0/16을 예약했습니다.
- **팀 격리:** 팀별 AppProject를 만들고 cluster-scoped 리소스를 금지했습니다. Application은 ApplicationSet만 만들 수 있습니다.
- **백업/DR:** Git을 원본으로 삼고, export는 30분마다 암호화해 다른 리전의 object storage에 둡니다. 웜 스탠바이 `hub-dr`을 둡니다.
- **롤백:** Git revert를 on-call 1명 승인으로 merge하는 경로를 기본으로 하고, Git 장애 시 쓸 break-glass 경로를 따로 뒀습니다.
- **연쇄 삭제 방지:** `preserveResourcesOnDeletion`, `applicationsSync: create-update`를 설정하고 finalizer를 쓰지 않습니다.
- **controller 복구:** `tolerationSeconds: 30`, 노드 auto-repair, 알람, 분기 drill을 추가했습니다.
- **배포 흐름:** webhook을 추가하고, 환경마다 다른 `targetRevision`을 추적하게 했습니다.

아래는 이번 검토에서 확정하지 못했고 문서의 "미결/검증 항목"에 남겨 둔 것들입니다.
- 대상 버전은 착수 시점에 지원 기간을 확인해 정해야 합니다.
- 허브 트래픽이 실제로 어떤 IP로 나가는지 확인해야 스포크 보안 그룹을 확정할 수 있습니다.
- 롤백 10분, 노드 장애 복구 5분, DR 60분은 아직 측정하지 않은 추정치입니다. drill로 검증해야 합니다.
