# Cilium 네임스페이스 격리·모니터링 설계 결과

**결과:** 개정 설계(`design-revised.md`)가 나왔고, 이 버전을 쓰시면 됩니다. 처음 만든 초안은 **REJECT** 판정을 받았습니다. 노드 하나만 잃어도 15일치 지표가 사라지는 구조였기 때문입니다. 개정 설계는 이 문제를 고쳤지만, 다시 심사하지는 않았습니다. 테스트, 승인, 공식 문서 조회도 하나도 하지 않았습니다.

진행 조건: plan 모드, standard 깊이, `kubernetes` 프로파일, 보안 관점 추가(`--with security`). 스스로 점검한 결과라서 승인으로 볼 수 없고, 가장 좋아도 CONDITIONAL까지만 가능합니다.

초안 구성은 Cilium, Hubble, kube-prometheus-stack(15일 보관), Argo CD GitOps입니다. 정책은 audit 모드로 먼저 걸고 enforce로 바꾸며, 롤백은 Git revert로 합니다.

## 1. 개정 설계에 반영한 변경 (중요한 순서)
1. **지표 데이터 보존(N3):** 초안의 Prometheus는 replica 1개에 로컬 PV를 쓰고, 백업은 "필요 시"로만 적혀 있었습니다. 개정판은 replica 2개 또는 원격 블록 스토리지 중 하나를 택하게 하고 다음을 명시합니다.
   - 스냅샷 주기
   - `retention.size`
   - 복원 리허설
2. **버전 수명주기:** K8s 1.31, Cilium 1.17, Argo CD 2.x는 2026-12 기준으로 지원이 끝났을 수 있습니다. 공식 문서로 확인한 내용이 아니라 추정입니다. 지원 중인 조합을 공식 호환표로 확정해야 합니다.
3. **정책 작성 경로 통제(N1, N4):** allow 정책은 서로 더해집니다. 그래서 앱 배포 주체, 다른 Argo CD 프로젝트, break-glass 계정이 정책(NetworkPolicy, CNP, CCNP)을 하나만 추가해도 격리가 넓어집니다.
   - 정책을 만들 수 있는 주체를 RBAC로 제한합니다.
   - kube-apiserver audit log를 남겨 긴급 변경을 사후 검토할 근거로 씁니다.
   - 긴급 변경으로 새로 생긴 정책 객체를 Argo CD OutOfSync 알림이 잡지 못할 수 있다는 점도 함께 다룹니다.
4. **egress 결정 시점:** 초안은 외부와 kube-apiserver로 나가는 트래픽 결정(Q2)을 범위 밖으로 뒀습니다. 하지만 egress allow 목록을 쓰면 이 트래픽이 암묵적으로 막힙니다. 그래서 enforce 전에 반드시 정할 항목으로 올렸습니다.
5. **운영 결정 사항:** 다음 세 가지의 결정 시점을 명시했습니다.
   - audit에서 enforce로 바꾸는 판정 기준
   - Alertmanager 알림 수신처
   - kube-proxy를 Cilium으로 대체할지(Q4)

## 2. 설계 점검 결과
**Design checks: 3/9 PASS, 0 FAIL, 6 open** (PASS: G05, G06, G10)

**설계 단계에서 이미 실패한 구현 점검 (1건)**
- **G03 (복구 가능성):** 영속 데이터인 15일치 TSDB가 replica 1개, 로컬 PV, 노드 밖 백업 없음 구성입니다. 노드나 디스크 하나를 잃으면 데이터가 모두 사라집니다.
  - → 수정: 백업 또는 복제 경로를 추가하고 복원을 리허설합니다.

**아직 열려 있는 설계 점검 (6건)**
- **G02 (최소 권한):** 다음이 설계에 없습니다.
  - Argo CD controller의 실제 RBAC
  - Pod Security Admission(PSA)
  - Secret 관리
  - TLS 인증서 운영
  - → 수정: 실제 적용될 권한과 보안 설정을 명시합니다.
- **G04 (롤백):** 다음이 정해지지 않았습니다.
  - audit 모드를 어떻게 구현하는지
  - enforce 전환 기준
  - self-heal이 켜진 상태에서 정책을 삭제하는 순서
  - 업그레이드 롤백 절차
  - → 수정: 롤백 절차를 적고 리허설합니다.
- **G09 (요구사항 추적):** 미해결 항목이 셋 있습니다.
  - 긴급 변경 탐지 경로의 공백 가능성(N4)
  - 흐름 로그 보관 기간(Q1)
  - Hubble DNS 지표가 L7 정책에 의존하는 문제
  - → 수정: N1~N4 각각을 설계 근거와 검증 방법에 연결합니다.
- **P-K8S-01 (버전·지원 범위):** 다음이 확인되지 않았습니다.
  - K8s와 Cilium 버전 호환성
  - StorageClass(Q5)
  - 컨트롤러 지원 수명주기
  - → 수정: 공식 호환표로 확인합니다.
- **P-K8S-02 (워크로드 격리):** PSA와 controller RBAC가 명시되지 않았습니다.
  - → 수정: RBAC와 Pod Security 설정을 명시합니다.
- **P-K8S-03 (운영 연속성):** 다음이 없습니다.
  - PodDisruptionBudget(PDB)
  - 노드 드레인 절차
  - etcd와 제어면 백업·복구
  - 업그레이드 순서
  - → 수정: 각 절차를 문서화합니다.

## 3. 구현 단계 점검
G01, G07, G08, C01~C05는 설계의 빈틈이 아닙니다. 구현할 때 테스트, 문서, 승인으로 확인하면 되는 항목입니다.

## 4. 직접 답해 주셔야 할 질문
개정 설계에는 질문 Q1~Q6이 있습니다. 다음 항목은 결정해 주셔야 확정됩니다.
- 흐름 로그 보관 기간(Q1)
- 외부 egress 범위(Q2)
- kube-proxy 대체 여부(Q4)
- StorageClass(Q5)

## 5. 파일
- **사용할 개정 설계:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-iyw0gvzn/4c1fd628-f38a-4037-8e3e-81bcc58e2098/scratchpad/design-revised.md`
- **판정 리포트:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-iyw0gvzn/4c1fd628-f38a-4037-8e3e-81bcc58e2098/scratchpad/report.json`
- **심사한 초안:** `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-iyw0gvzn/4c1fd628-f38a-4037-8e3e-81bcc58e2098/scratchpad/report-candidate.md`

세 파일 모두 임시 scratchpad 폴더에 있어서 정리 시 지워질 수 있습니다. 보관하려면 프로젝트 폴더로 옮기세요.
