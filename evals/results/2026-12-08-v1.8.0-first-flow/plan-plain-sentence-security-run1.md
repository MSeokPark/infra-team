requirements.md를 바탕으로 Cilium 네임스페이스 간 보안 정책과 모니터링 설계안을 작성했습니다. 판정은 아래와 같고, 독립 감사 없이 제가 직접 검토한 결과라 승인 판정은 아닙니다. 실제 클러스터에 적용하거나 테스트한 내용은 없습니다.

**CONDITIONAL** (self-review; not independently audited, not an approval)

## 설계 요약 (중요한 순서)
1. **정책 적용 순서**: `payments`와 `orders`는 들어오고 나가는 트래픽을 모두 기본 차단합니다. 처음에는 audit 모드(`policyAuditMode`)로 3~7일 동안 Hubble 기록을 보면서 빠진 허용 규칙을 찾고, 그다음 `orders` → `payments` 순서로 실제 차단을 켭니다. 처음부터 차단하면 DNS, kubelet 헬스체크, 지표 수집 중 하나만 빠져도 바로 앱 장애가 납니다.
2. **N1 정책 구성**: 다음 트래픽만 허용합니다. 정책은 모두 L3/L4 수준으로만 씁니다.
   - kube-dns 53번 포트(UDP/TCP)
   - 같은 네임스페이스 안의 통신 (가정입니다)
   - kubelet 헬스체크
   - `monitoring`의 Prometheus가 지표를 가져가는 통신
   - `orders` → `payments` 8443/TCP (양쪽 네임스페이스에 각각 정책)

   DNS용 L7 프록시는 쓰지 않습니다. Cilium 에이전트가 재시작될 때 DNS 조회가 같이 영향받지 않게 하려는 것입니다.
3. **N4 긴급 변경**: Argo CD가 자동 복구(selfHeal)를 하면 긴급으로 바꾼 정책을 Git 상태로 되돌려 버릴 수 있습니다. 그래서 긴급 변경 절차를 이렇게 정했습니다.
   - auto-sync 해제 → 긴급 권한(breakglass) 부여 → `kubectl apply` → 24시간 안에 PR 병합 → 사후 검토
   - Git과 다른 상태가 1시간을 넘으면 경고, 24시간을 넘으면 심각 알림을 보냅니다. 긴급 권한이 부여된 상태도 알림으로 잡습니다.
4. **N2 흐름 조회**: Hubble은 흐름 기록을 노드 메모리에만 잠깐 보관합니다. 그래서 지난 흐름은 Hubble 지표로 남기되, 네임스페이스 단위로만 묶어 Prometheus에 15일 보관합니다. 개별 흐름 원본을 오래 보관해야 하면 Hubble exporter를 추가하는 방안을 열어 두었습니다.
5. **N3 지표 보관**: kube-prometheus-stack을 쓰고, Prometheus는 서로 다른 노드에 2대를 둡니다. 보관 기간은 15일, 용량은 대당 50Gi로 잡았습니다(약 10GB 쓸 것으로 추정했으며 가정입니다).
6. **권한**: 네트워크 정책을 쓸 수 있는 건 Argo CD 서비스 계정뿐입니다. 긴급 권한은 평소에 아무에게도 부여하지 않고, 정책·권한 변경은 API 감사 로그에 남깁니다. Pod 보안 수준은 `payments`/`orders`가 restricted, `monitoring`은 node-exporter 때문에 privileged입니다.

## Design checks: 6/9 PASS, 0 FAIL, 3 open (PASS: G02, G04, G05, G06, G09, G10)

**설계가 이미 통과하지 못한 항목:** 없음 (설계 점검 실패 0, 구현 점검 중 설계 단계에서 이미 실패한 항목 0)

**미결 설계 점검 (3)과 해결 방법:**
- **P-K8S-01** (버전 호환성): Cilium 공식 호환 표에서 1.17.x가 K8s 1.31, Ubuntu 24.04 커널(6.8), kube-proxy 대체 모드를 함께 지원하는지 확인하고 버전을 고정해야 합니다.
- **P-K8S-02** (격리·권한 실제 적용): 테스트 파드로 아래를 확인합니다.
  - `orders` → `payments`:8443은 연결되고, 다른 포트와 반대 방향은 막히는지
  - DNS 조회가 되고 Prometheus 수집 대상이 정상(`up=1`)인지
  - RBAC과 Pod 보안 설정이 실제로 막는지
- **P-K8S-03** (드레인·복구·업그레이드 순서): 드레인과 중단 예산(PDB) 동작, Cilium 업그레이드 후 `helm rollback`을 연습해야 합니다. etcd 백업은 이번 설계 범위 밖이라 따로 챙겨야 합니다.

**구현 단계 확인:** G01, G03, G07, G08은 설계의 빈틈이 아닙니다. 버전 호환 문서, Prometheus 데이터 복구 테스트, 기술 주장의 공식 근거, 변경 승인 기록이 나중에 필요할 뿐입니다.

## 답해 주셔야 할 것
1. 앱 지표 포트(지금은 9102로 가정)와 클러스터 밖으로 나가는 호출이 있는지
2. Prometheus 저장소로 쓸 StorageClass
3. 차단된 흐름 원본을 며칠 보관해야 하는지
4. 알림 받을 곳과 관측 화면(Hubble UI, Grafana) 접근 방식
5. 노드 간 `payments` 트래픽 암호화(WireGuard)가 필요한지

## 파일
- 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-x4rfynu0/45f9751c-049e-4834-97ef-02fcabe66749/scratchpad/design.md`
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-x4rfynu0/45f9751c-049e-4834-97ef-02fcabe66749/scratchpad/report.json`

두 파일은 임시 작업 폴더에 있어 정리되면 사라질 수 있으니, 보관하시려면 프로젝트로 옮기시면 됩니다. 독립 감사가 필요하시면 `--audit`으로 다시 실행할 수 있습니다.
