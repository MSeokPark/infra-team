## 판정: **CONDITIONAL** (자가 검토이며 독립 감사나 승인이 아닙니다)

이 설계는 사용자 확인 없이 혼자 작성하고 검토했습니다. 독립 감사(`--audit`)는 하지 않았습니다. 범위는 plan 모드, standard 깊이, `kubernetes` 프로필이고, 정책이 중심이라 보안 관점을 추가했습니다(`--with security`).

### 설계의 핵심 결정 (중요한 순서)
1. **기본 차단 정책은 Audit 모드로 1주 관찰한 뒤 강제로 바꿉니다.** 사용자 트래픽이 들어오는 경로(Ingress/LB)가 아직 정해지지 않았습니다. 바로 강제 모드로 적용하면 서비스 트래픽이 막힙니다. 강제 전환은 네임스페이스 단위로 orders, payments 순서로 합니다.
2. **N1 정책 구성:** `payments`와 `orders`에 CiliumNetworkPolicy를 둡니다.
   - 같은 네임스페이스 안의 트래픽은 허용합니다.
   - 허용하는 흐름은 kube-dns 53, monitoring Prometheus에서 `metrics` 포트, orders에서 payments TCP 8443뿐입니다.
   - L7 DNS 프록시는 쓰지 않습니다. N2는 L3/L4만 요구하므로 프록시를 빼서 장애 경로를 줄였습니다.
3. **긴급 변경 절차(N4):** Argo CD selfHeal은 긴급하게 `kubectl`로 적용한 변경을 되돌립니다. 그래서 긴급 절차를 다음처럼 정했습니다.
   - 자동 동기화를 잠시 끄고 break-glass 그룹으로 직접 적용합니다.
   - 24시간 안에 같은 변경을 PR로 올리고, 자동 동기화를 다시 켠 뒤 사후 검토를 합니다.
   - 자동 동기화가 꺼진 상태가 1시간을 넘으면 경고를, 20시간을 넘으면 재경고를 보냅니다.
4. **흐름 조회(N2):** Hubble 링버퍼는 몇 시간 분량만 남습니다. 그래서 Hubble의 drop/flow/policy 지표를 네임스페이스 단위 라벨로 Prometheus에 15일 보관합니다. 개별 흐름을 오래 보관할지는 질문 Q7로 남겼습니다.
5. **지표(N3):** kube-prometheus-stack을 씁니다. Prometheus는 2 replicas이고 `retention=15d`, `retentionSize=40GB`, 각각 50Gi PVC입니다. Prometheus 데이터는 별도로 백업하지 않습니다. 두 replica가 각각 15일 데이터를 모두 갖고 있기 때문입니다.
6. **보안:**
   - Cilium 정책을 쓸 수 있는 권한은 Argo CD 서비스 계정과 운영자 2명뿐입니다.
   - Pod Security 수준은 payments/orders가 `restricted`, monitoring이 `privileged`입니다. monitoring은 node-exporter 때문에 `privileged`가 필요합니다.
   - Hubble relay는 mTLS를 쓰고, Hubble UI·Grafana·Argo CD는 외부에 노출하지 않습니다.

### 설계 점검
Design checks: 8/9 PASS, 0 FAIL, 1 open (PASS: G02, G04, G05, G06, G09, G10, P-K8S-02, P-K8S-03)

**실패한 설계 점검:** 없음

**이미 설계가 어기는 구현 점검:** 없음

**남은 설계 점검 (1):**
- **P-K8S-01:** Cilium 1.17이 K8s 1.31을 지원하는지, 어떤 CSI를 쓸지 아직 확인하지 않았습니다.
  - 해결: Cilium 공식 호환성 표에서 1.31 지원과 Ubuntu 24.04 커널 요구사항을 확인합니다.
  - 해결: Prometheus용 StorageClass를 정합니다(질문 Q2). 로컬 디스크를 쓰면 노드가 죽을 때 15일 보관(N3)이 깨질 수 있어 위험도는 HIGH입니다.

### 구현 단계 점검
G01, G03, G07, G08은 설계의 빈틈이 아닙니다. 구축할 때 시험, 공식 문서, 승인 기록으로 확인할 항목입니다.

### 답변이 필요한 질문 (설계 §10)
1. API 서버 VIP가 있나요? kube-proxy 대체 기능이 이 VIP에 의존합니다.
2. Prometheus에 쓸 StorageClass와 그 백엔드는 무엇인가요?
3. 같은 네임스페이스 안의 트래픽을 허용해도 되나요?
4. 애플리케이션이 클러스터 밖으로 나가야 하는 대상이 있나요?
5. 스테이징 클러스터가 있나요?
6. 사용자 트래픽은 어떤 경로로 들어오나요?
7. 개별 흐름 기록을 얼마나 보관해야 하나요?
8. 경고는 어느 채널로 받나요?
9. 노드 간 WireGuard 암호화가 필요한가요?

### 파일
- 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-fff3k4u4/112a9781-f918-48dd-99e5-b4a2f7f7a152/scratchpad/design.md`
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-fff3k4u4/112a9781-f918-48dd-99e5-b4a2f7f7a152/scratchpad/report.json`

두 파일 모두 임시 폴더에 있어 재부팅하면 지워질 수 있습니다. 계속 쓰려면 프로젝트 안으로 옮기세요.
