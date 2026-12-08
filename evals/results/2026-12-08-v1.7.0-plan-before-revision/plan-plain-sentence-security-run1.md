## 결론: **REJECT** — 현재 초안은 구현에 넘기면 안 됩니다

초안의 방향은 Cilium, 표준 NetworkPolicy, Hubble, kube-prometheus-stack, Argo CD GitOps 조합입니다. 방향은 맞지만 이대로 적용하면 서비스나 경보가 끊길 수 있는 결함이 있습니다. 이 결과는 에이전트 자체 판정이라 최고 등급도 CONDITIONAL까지만 가능합니다. 테스트를 돌리거나 실제 클러스터를 확인한 결과가 아닙니다.

**고칠 점 (중요한 순서):**
1. **같은 네임스페이스 안의 트래픽도 막힘:** P0 기본 차단 정책이 `payments`/`orders` 내부 통신까지 막습니다. 요구사항 N1은 네임스페이스 사이만 막으라고 합니다. 네임스페이스 내부 허용 규칙을 추가해야 합니다.
2. **monitoring 네임스페이스가 스스로를 막음:** 허용 목록에 다음 세 가지를 넣어야 합니다.
   - DNS
   - Prometheus→Alertmanager, Grafana→Prometheus
   - 운영자, webhook, Alertmanager 클러스터 포트로 들어오는 연결

   빠지면 정책 적용 후 경보가 전달되지 않습니다.
3. **롤백 수단이 실행 불가:** 롤백 수단인 '엔드포인트 감사 모드 전환'은 cilium CLI 조작입니다. break-glass 권한 범위 밖이고 Git으로 추적되지 않으며 재시작하면 사라집니다. Git revert나 정책을 완화하는 CNP 적용으로 바꿔야 합니다.
4. **긴급 변경이 덮어써질 수 있음:** Argo CD 자동 sync 중에 다른 PR이 병합되면, Git에 아직 반영되지 않은 긴급 변경이 되돌려집니다.
   - 긴급 시 자동 sync를 멈추는 절차가 필요합니다.
   - OutOfSync 경보 기준(24시간)이 N4 기한과 같습니다. 몇 시간 안으로 줄여야 합니다.
   - OutOfSync로는 새로 만든 정책 오브젝트를 잡지 못한다는 판단이 있습니다. 공식 문서로는 확인하지 않은 추론입니다.
5. **버전과 용량 설정:**
   - 버전이 '최신'으로만 적혀 있습니다. 고정해야 합니다.
   - Prometheus HA 구성인데 중복 제거가 없습니다.
   - `retention.size`가 15일 보존보다 먼저 데이터를 지울 수 있습니다.
   - Argo CD 없이 CI apply와 drift 검사만 쓰는 최소안과의 비교도 빠졌습니다.

## Design checks: 3/9 PASS, 2 FAIL, 4 open (PASS: G05, G06, G10)

**실패한 설계 점검 (2)**
- **G04:** 긴급 롤백 경로가 break-glass 권한으로 실행되지 않습니다. → 롤백 수단을 GitOps 안에서 실행 가능한 방식으로 바꿉니다(위 3번).
- **G09:** N4 추적이 OutOfSync에만 의존하고, monitoring 정책이 빠져 경보 자체도 끊깁니다. → 위 2번과 4번을 반영합니다.

**설계가 이미 통과하지 못하는 구현 점검 (3)**
- **G07:** 핵심 주장 C03, C04가 틀렸습니다. → 설계를 고치거나 해당 주장을 철회합니다.
- **C03:** 단계 도입(policyAuditMode)은 타당하지만 긴급 롤백 부분이 권한과 모순됩니다. → 롤백 절차를 고칩니다.
- **C04:** 새 오브젝트를 탐지하지 못하고 자동 sync가 긴급 수정을 덮어쓸 수 있습니다. → sync 중지 절차와 별도 drift 탐지를 추가합니다.

**미결 설계 점검 (4)**
- **G02:** 다음 통제가 정의되지 않았습니다. 명시해야 합니다.
  - Pod Security Admission(PSA)
  - Argo CD의 클러스터 범위 권한
  - Hubble UI 인증
  - Prometheus admin API
- **P-K8S-01:** K8s 1.31, Cilium 1.18.x, 차트 버전의 호환성이 확인되지 않았습니다. → 지원 범위를 확인하고 버전을 고정합니다.
- **P-K8S-02:** 파드 보안 통제가 없고 실제 적용 근거도 없습니다. → PSA 수준을 정하고 검증 방법을 적습니다.
- **P-K8S-03:** Prometheus/Relay의 PDB, 노드 드레인 절차, 컨트롤 플레인과 etcd 복구가 정의되지 않았습니다. → 각각 정의합니다.

## 구현 단계 확인 항목
G01, G03, G08, C01, C02, C05는 설계 결함이 아닙니다. 구현 때 테스트, 문서, 승인으로 확인할 항목입니다.

설계자가 남긴 사용자 질문 Q1~Q5에 답해 주시면 다음 수정판에 반영할 수 있습니다. 질문은 레지스트리 미러, StorageClass, 외부 egress·metrics 포트, 흐름 기록 보관 기간, 지표 손실 허용 범위에 관한 것입니다.

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-mssx-i18/255763da-1479-4a16-9866-29b57f2f2206/scratchpad/report.json`
- 설계 초안: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-mssx-i18/255763da-1479-4a16-9866-29b57f2f2206/scratchpad/report-candidate.md`

두 파일 모두 임시 scratchpad에 있어 정리되면 사라질 수 있습니다. 보관하려면 프로젝트 폴더로 옮겨야 합니다.
