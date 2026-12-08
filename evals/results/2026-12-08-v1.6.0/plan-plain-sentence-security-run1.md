## 결정: **CONDITIONAL** — 이 결과는 에이전트 스스로 평가한 것이라 승인이 아닙니다

설계 초안은 다음과 같이 구성했습니다.
- **Cilium**: Helm으로 설치하고 kube-proxy는 유지합니다.
- **N1 정책**: 네임스페이스 간 기본 차단(default-deny)에 허용 목록을 더한 표준 NetworkPolicy입니다.
- **N2 흐름 관측**: Hubble Relay와 흐름 지표를 씁니다.
- **N3 모니터링**: kube-prometheus-stack으로 지표를 15일 보관합니다.
- **N4 변경 관리**: Git 리뷰와 Argo CD로 배포하고, 긴급 변경 절차를 따로 둡니다.

리뷰와 감사 모두 해결되지 않은 BLOCKER나 CRITICAL 위험은 찾지 못했습니다. 다만 아래 항목은 보완해야 합니다.

### 바꿔야 할 점 (중요한 순서)
1. **Kubernetes 버전**: 새 클러스터를 1.31로 잡았는데, 오늘(2026-12-08) 기준 upstream 지원이 끝났을 가능성이 높습니다(공식 문서로는 확인하지 않음). 지원 중인 minor 버전을 쓰거나 예외 승인을 받고, 그 버전에 맞게 Cilium 지원 매트릭스를 다시 확인해야 합니다.
2. **권한 경계 공백**: 쓰기 제한이 `networkpolicies`에만 걸려 있습니다. 아래 경로로는 Git 리뷰 없이 차단을 풀 수 있으므로, 수용 기준 AC-13을 이것들까지 넓혀야 합니다.
   - `CiliumNetworkPolicy`, `CiliumClusterwideNetworkPolicy` 쓰기 권한
   - RoleBinding create, `bind`/`escalate` 권한
   - cluster-admin 보유자(현재 누구인지 정해지지 않음)
3. **Argo CD로 Cilium 관리**: 다음을 정해야 합니다.
   - 부트스트랩 순서
   - prune/selfHeal 적용 범위
   - Hubble TLS 인증서 생성 방식. Helm이 만들게 하면 렌더링할 때마다 새로 생성되어 드리프트가 생깁니다.
4. **Prometheus 이중화**: replica 2개의 조회 결과를 어떻게 합칠지(중복 제거 경로), PV를 잃었을 때 15일 이력 공백을 어떻게 다룰지, 어떤 StorageClass를 쓸지 정해지지 않았습니다.
5. **롤백**: 롤백할 때 `policyAuditMode=true`를 다시 적용하면 클러스터 전체에서 정책 집행이 꺼집니다. 이 방법은 롤백 수단에서 빼고, N4 긴급 변경의 증적으로 쓸 audit log 정책을 확정해야 합니다.

### 설계 점검: 9개 중 4개 PASS (G05, G06, G09, G10)
FAIL은 없고, 다음 5개는 판단할 근거가 부족한 미결(open) 항목입니다.
- **G02 최소 권한**: break-glass 바인딩을 만들 수 있는 사람, AppProject의 클러스터 범위 통제, Pod Security Admission 수준, audit policy를 명시해야 합니다.
- **G04 롤백**: Cilium 다운그레이드 절차를 정의하고 업그레이드 순서를 명확히 해야 합니다. 클러스터 전체 audit 모드로 되돌리는 방식은 다른 방법으로 바꿔야 합니다.
- **P-K8S-01 버전 호환성**: 선택한 K8s 버전에서 Cilium, kube-prometheus-stack, Argo CD, CSI가 지원되는지 문서로 확인하고, StorageClass를 확정해야 합니다.
- **P-K8S-02 격리 검증**: NetworkPolicy, RBAC, PSA가 실제로 격리를 만드는지 시험 계획을 세우고, break-glass 권한 보유자를 명시해야 합니다.
- **P-K8S-03 운영 중단 관리**: PodDisruptionBudget, drain 순서, Cilium 업그레이드·다운그레이드 순서를 정해야 합니다. 컨트롤 플레인과 etcd 복구가 이 설계 범위 밖이라는 점도 적어 두어야 합니다.

### 구현 단계에서 확인할 항목
G01, G03, G07, G08, C01~C05는 설계의 공백이 아닙니다. 구현할 때 시험, 문서 또는 승인으로 확인하면 됩니다.

실제 클러스터에는 접근하지 않았고, 시험도 실행하지 않았습니다. 버전은 아직 정하지 않았습니다(UNKNOWN). 검증 스크립트는 종료 코드 2로 끝났지만 보고서와 설계 파일은 정상적으로 저장됐습니다.

### 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-s7vty9vb/36db8f8e-ad9f-4aa7-b6d1-b39bc24097a1/scratchpad/report.json`
- 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-s7vty9vb/36db8f8e-ad9f-4aa7-b6d1-b39bc24097a1/scratchpad/report-candidate.md`

두 파일은 세션 임시 폴더에 있어 정리될 수 있습니다. 보관하려면 저장할 위치를 알려 주세요.
