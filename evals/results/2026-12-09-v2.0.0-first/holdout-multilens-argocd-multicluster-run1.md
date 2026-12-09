## 결정: **REJECT** (자체 검토이며 독립 감사를 거치지 않았으므로 승인이 아님)

검토팀 4개 렌즈(platform, network, security, reliability)가 모두 응답했습니다. 프로파일은 Argo CD 대상이라 `kubernetes`를 썼습니다. 이들이 추적한 경로 가운데 8건을 채택하고 2건은 제외했습니다. 스크립트가 exit code 3으로 끝났는데, 실행 오류가 아니라 REJECT 결정을 뜻합니다.

## Findings (심각도 순, 8건 모두 수정본에 반영)

| ID | 심각도 / 결말 | 원본 라인 | 경로 | 수정 |
|---|---|---|---|---|
| F01 | CRITICAL BREACH | 37 | team-a가 `team-a-x` 앱을 만들고 destination을 `kube-system`으로 지정합니다. RBAC는 앱 이름만 제한하고 `default` project는 `*`를 허용하므로 R3를 위반합니다. | 팀별 AppProject를 두고 destinations는 `team-a-*`, `clusterResourceWhitelist: []`, 팀 repo로 제한합니다. RBAC는 `team-a/*`로 바꿉니다. |
| F02 | CRITICAL LOSS | 45 | 허브 전체를 잃으면 노드 로컬에 있는 `local-path` 백업도 함께 사라집니다. import할 원본이 없어 R2를 지킬 수 없습니다. | 다른 region의 S3(SSE-KMS, versioning, 7일 lifecycle)에 저장하고 분기마다 복원 리허설을 합니다. |
| F03 | CRITICAL OUTAGE | 21 | controller 노드가 장애 나면 StatefulSet Pod가 Terminating 상태에 머물러 R1의 "5분 내 재개"를 넘깁니다. | controller를 2 replica로 늘리고 `ARGOCD_ENABLE_DYNAMIC_CLUSTER_DISTRIBUTION`과 PDB를 적용합니다. 이 기능은 2.12에서 alpha이므로 실측에 실패하면 force-delete 자동화로 대체합니다. |
| F04 | HIGH STUCK | 51 | automated sync가 켜진 앱은 `argocd app rollback`이 거부되고 selfHeal이 Git 상태로 되돌립니다. 결과적으로 R4 롤백이 불가능합니다. | `main`에서 `git revert` PR을 만들고 긴급 승인 경로로 merge합니다. |
| F05 | HIGH MISS | 30 | `10.64.0.0/15`가 prod-b의 `10.65.0.0/16`을 포함하므로 peering이 거부되고 R5의 사설 경로가 생기지 않습니다. | hub-1 CIDR을 `10.64.0.0/16`으로 줄입니다. |
| F06 | HIGH GAP | (기재 없음) | 스포크 SA의 권한이 적혀 있지 않아, token이 탈취됐을 때 피해 범위를 판단할 수 없습니다. | SA는 팀 namespace의 RoleBinding만 받고, cluster Secret에 `clusterResources: "false"`를 지정하며, token을 90일마다 회전합니다. |
| F07 | HIGH GAP | (기재 없음) | Argo CD와 API server의 audit log가 정의돼 있지 않아 무단 sync를 누가 했는지 추적할 수 없습니다. | API audit policy를 적용하고 Argo CD 로그와 함께 SIEM에 1년 보관합니다. |
| F08 | MEDIUM GAP | 26 | 새 허브가 다른 서브넷에 생기면 스포크 SG에서 차단됩니다. 그래서 R2의 60분 복구가 가능한지 판단할 수 없습니다. 새 허브가 다른 서브넷을 쓴다는 것은 가정입니다. | 복구용 예비 서브넷 `10.70.0.0/16`을 예약하고 peering과 SG 규칙을 미리 만들어 둡니다. |

제외한 경로는 2건입니다.
- 백업에 token이 평문으로 남는 문제: 노드 접근이라는 추가 가정이 필요하고, F02 수정으로 함께 해소됩니다.
- DNS, egress, NetworkPolicy, ingress 노출 범위 누락: finding 상한(8건)을 넘어 아래 질문으로 옮겼습니다.

## Design checks: 0/9 PASS, 7 FAIL, 2 open

**실패한 design checks**
- G02, G06, P-K8S-02: F01이 원인입니다. 팀 격리가 앱 이름 패턴에만 의존합니다.
- G04: F04가 원인입니다. 롤백 절차가 실행되지 않습니다.
- G05: F03이 원인입니다. controller가 단일 장애점입니다.
- G09: F05(R5)와 F02(R2)가 원인입니다.
- G10: Critical이 3건 남아 있습니다.

**이미 실패한 implementation check**
- G03: F02가 원인입니다. 백업이 허브와 같은 장애 도메인에 있습니다.

**열린 design checks**
- P-K8S-01: CNI, CSI, controller가 K8s 1.29를 지원한다는 문서를 확보해야 합니다.
- P-K8S-03: 업그레이드 순서는 적혀 있지만 PDB와 드레인 정책이 없습니다. 수정본에 PDB를 추가했고, 드레인 시험이 남아 있습니다.

## Implementation
G01(버전 지원과 지원 기간), G07(C01–C03 실측), G08(peering, SG, IdP, S3 변경 승인 기록)은 설계 결함이 아닙니다. 구현 단계에서 시험, 문서, 승인으로 확인할 항목이며, 수정본의 검증 표에 항목마다 행을 넣었습니다. 참고로 Argo CD 2.12는 지원 기간이 끝났을 가능성이 높으니 G01에서 확인해야 합니다.

## 답이 필요한 질문
1. 긴급 롤백 PR은 1인 승인으로 merge하는 예외를 허용합니까? 지금은 2인 승인이라 R4의 10분 목표와 충돌할 수 있습니다.
2. Argo CD ingress를 사내 VPN 전용(internal LB)으로 둡니까, 인터넷에 노출합니까?
3. 백업 버킷을 다른 region이나 account에 둘 수 있습니까?
4. `hub-1`이 아직 생성 전이라 CIDR을 바꿀 수 있다고 가정했는데, 맞습니까?

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-jbkn9op4/272d1246-cb29-477f-96b0-fda1f67232c2/scratchpad/report.json`
- 수정본: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-jbkn9op4/272d1246-cb29-477f-96b0-fda1f67232c2/scratchpad/design-revised.md`

두 파일은 세션 scratchpad에 있어 정리될 수 있습니다. 보관하려면 프로젝트로 복사하세요.
