# Cilium 기반 네임스페이스 간 네트워크 보안 정책과 모니터링 설계

- 대상: 온프레미스 Kubernetes 1.31 (컨트롤 플레인 3대, 워커 6대, Ubuntu 24.04), 신규 클러스터, CNI 미설치
- 입력: `requirements.md` (N1–N4, 제약 2건)
- 상태: 설계안. 13장의 미결 질문에 답을 받은 뒤 확정한다.

---

## 0. 요약

| 영역 | 결정 |
|---|---|
| CNI | Cilium 1.18.x. kube-proxy 대체(eBPF), VXLAN 터널, cluster-pool IPAM |
| 정책 (N1) | `payments`, `orders`에 네임스페이스별 `CiliumNetworkPolicy`로 ingress/egress 기본 차단을 걸고 허용 목록을 둔다. 허용 대상: orders→payments TCP 8443, kube-dns 53, monitoring Prometheus의 지표 수집. 처음에는 audit 모드로 관찰한 뒤 강제 모드로 전환한다 |
| 흐름 조회 (N2) | 실시간·최근 흐름은 Hubble Relay와 `hubble` CLI, Hubble UI로 본다. 과거 흐름은 Hubble exporter가 drop과 policy-verdict 이벤트를 파일로 쓰고, Alloy가 Loki로 보낸다(15일 보관). 집계는 Hubble 지표를 Prometheus에서 본다 |
| 지표 (N3) | kube-prometheus-stack. node-exporter와 cAdvisor(kubelet)로 수집하고, Prometheus 2개 복제본이 각각 로컬 PV를 쓴다. `retention: 15d`. 15일이 실제로 남아 있는지 알림으로 검증한다 |
| 변경 관리 (N4) | 정책은 Git 저장소에 두고 Argo CD로 동기화한다. PR마다 CI 검사를 돌리고 다른 운영자 1인이 승인한다. 사람 계정에는 정책 쓰기 권한을 주지 않는다. 긴급 변경은 두 경로로 나눈다: (A) 자체 머지 후 사후 검토, (B) break-glass `kubectl` 적용 후 24시간 안에 Git 반영. OutOfSync 상태와 관리되지 않는 정책 객체를 알림으로 잡아 24시간 기한을 강제한다 |
| 운영 부담 | 구성요소는 표준 Helm 차트만 쓴다. 인터넷 없이 동작하도록 이미지와 차트는 내부 레지스트리에서 받는다 |

---

## 1. 범위와 전제

### 1.1 범위
- Cilium 설치 구성, `payments`·`orders` 네트워크 정책, 흐름 가시성, 노드·파드 지표 수집과 보관, 정책 변경 절차
- 범위 밖: L7(HTTP) 정책, 전송 암호화(WireGuard/IPsec), 노드 호스트 방화벽(Cilium host policy), 애플리케이션 로그 수집

### 1.2 전제 (확인 필요 항목은 13장에 다시 정리)
| # | 전제 | 틀릴 경우 영향 |
|---|---|---|
| A1 | 같은 네임스페이스 안의 파드 간 통신은 허용한다 | 막아야 한다면 워크로드별 정책이 추가로 필요하다 |
| A2 | 앱 네임스페이스의 egress도 기본 차단한다. 클러스터 밖(사내망, 외부 API)이나 kube-apiserver로 나가는 통신이 필요하면 명시적으로 허용한다 | 필요한 egress를 빠뜨리면 장애가 난다. audit 단계(10장)에서 찾아낸다 |
| A3 | `monitoring`, `kube-system`, `argocd`에는 이번 단계에서 기본 차단을 걸지 않는다 | 요구사항 범위 밖이다. 나중에 단계적으로 확장한다 |
| A4 | "인터넷에 직접 노출되지 않음"은 인바운드 차단을 뜻한다. 아웃바운드도 막혀 있을 수 있다고 보고, 이미지·차트·대시보드는 모두 내부 미러에서 받는다 | 아웃바운드가 열려 있으면 미러 구성이 단순해진다 |
| A5 | 컨트롤 플레인 앞에 API VIP(kube-vip, HAProxy 등)가 있다 | kube-proxy 대체 설정의 `k8sServiceHost`에 쓴다 |
| A6 | 앱 지표는 컨테이너 포트 이름 `metrics`로 노출한다는 규약을 둔다 | 포트 규약이 다르면 정책의 포트를 바꾼다 |
| A7 | 사내 Git 서비스(GitLab, GitHub Enterprise, Gitea 중 하나)에서 브랜치 보호와 필수 승인을 쓸 수 있다 | N4의 "적용 전 검토"를 Git 기능으로 강제한다 |

---

## 2. 요구사항 추적

| 요구 | 설계 요소 | 검증 방법 |
|---|---|---|
| N1 기본 차단 | `default-deny` CNP (payments, orders) | 10.3 테스트 #3, #8, #9 |
| N1 orders→payments 8443만 허용 | ingress 허용(payments) + egress 허용(orders), 포트 8443/TCP | 테스트 #1, #2 |
| N1 DNS 허용 | kube-dns 53/UDP·TCP egress 허용 | 테스트 #5 |
| N1 monitoring 지표 수집 허용 | `monitoring` 네임스페이스의 Prometheus 파드에서 `metrics` 포트로 들어오는 ingress 허용 | 테스트 #6, #7 |
| N2 허용·차단 흐름 L3/L4 조회 | Hubble Relay/CLI/UI(실시간), exporter→Loki(과거), Hubble 지표(집계) | 6.5 조회 예시를 실제로 실행 |
| N3 노드·파드 CPU/메모리/네트워크 15일 | node-exporter, cAdvisor, Prometheus `retention: 15d` | 7.5 보관 검증 알림 |
| N4 Git 관리와 적용 전 검토 | Argo CD, 브랜치 보호, CODEOWNERS, CI 검사, RBAC | 8.3 |
| N4 긴급 변경 24시간 내 반영과 사후 검토 | break-glass 절차, OutOfSync·미관리 객체 알림, 감사 로그 | 8.5, 8.6 |
| 제약: 인터넷 비노출 | 내부 레지스트리 미러, UI는 사내망에서만 접근 | 4.4 |
| 제약: 운영 인력 2명 | 표준 차트, 구성요소 최소화, 자동 검증, 런북 | 11장 |

---

## 3. 전체 아키텍처

```
                       ┌──────────────── 사내 Git (PR + 승인 + CI) ───────────────┐
                       │  policies/  monitoring/  cilium/values.yaml  tests/        │
                       └───────────────┬───────────────────────────────────────────┘
                                       │ pull (sync)
┌──────────────────────────────────────┼─────────────────── Kubernetes 1.31 ───────┐
│  argocd ns            ┌──────────────▼─────┐                                      │
│                       │ Argo CD             │── CNP 적용 ──┐                        │
│                       └─────────────────────┘             │                        │
│  payments ns  ◄──── 8443/TCP 허용 ──── orders ns          │                        │
│   (default-deny)                        (default-deny)    │                        │
│        ▲  ▲ metrics                         ▲  metrics     │                        │
│        │  └──────────────┬──────────────────┘              │                        │
│        │ DNS 53          │                                  │                        │
│  kube-system ns          │       monitoring ns              │                        │
│   CoreDNS                │  ┌─────────────────────────────┐ │                        │
│   cilium-operator (x2)   └──│ Prometheus x2 (15d, 로컬 PV) │ │                        │
│   hubble-relay, hubble-ui   │ Alertmanager, Grafana        │ │                        │
│                             │ Loki (흐름 로그, 15d)          │ │                        │
│                             │ kube-state-metrics           │ │                        │
│                             └─────────────────────────────┘ │                        │
│  모든 노드(DaemonSet): cilium-agent(+Hubble, exporter), cilium-envoy,               │
│                       node-exporter, alloy(흐름 로그 수집)                           │
└──────────────────────────────────────────────────────────────────────────────────┘
```

| 구성요소 | 배포 방식 | 역할 | 관련 요구 |
|---|---|---|---|
| Cilium agent / operator / envoy | Helm CLI (values는 Git에서 관리) | CNI, 서비스 LB, 정책 집행 | N1 |
| Hubble (agent 내장), Relay, UI | Cilium 차트 | 흐름 관측 | N2 |
| Hubble exporter | Cilium 차트 (`hubble.export.static`) | drop·verdict 이벤트를 노드 파일로 기록 | N2 |
| Grafana Alloy | Helm, DaemonSet | exporter 파일을 Loki로 전송 | N2 |
| Loki (SingleBinary) | Helm | 흐름 로그 15일 보관과 검색 | N2, N4 사후 검토 |
| kube-prometheus-stack | Helm (Argo CD) | 지표 수집, 보관, 알림, 대시보드 | N3 |
| Argo CD | Helm | Git → 클러스터 동기화 | N4 |

Cilium을 Argo CD로 관리하지 않는 이유: Argo CD는 CNI가 있어야 실행된다(닭과 달걀 문제). 또 CNI 업그레이드가 자동 동기화로 일어나면 클러스터 전체 네트워크가 위험해진다. 그래서 Cilium values는 Git에 두고 PR로 검토하되, 적용은 운영자가 `helm upgrade`로 직접 한다.

---

## 4. Cilium 설치 설계

### 4.1 주요 결정

| 항목 | 선택 | 이유 / 대안 |
|---|---|---|
| 버전 | 1.18.x 최신 패치로 고정 | 설치 시점에 Cilium 호환성 매트릭스에서 K8s 1.31 지원을 확인한다 |
| kube-proxy | 대체 (`kubeProxyReplacement: true`) | 신규 클러스터이므로 처음부터 eBPF 서비스 처리를 쓴다. iptables 규칙을 디버깅할 일이 없어진다. 대신 `k8sServiceHost`에 API VIP를 반드시 지정해야 한다 |
| 라우팅 | VXLAN 터널 | 노드 간 L2 인접이나 BGP가 필요 없어 어디서나 동작한다. 노드가 모두 같은 L2에 있으면 `routingMode: native`와 `autoDirectNodeRoutes`로 바꿀 수 있다(MTU 오버헤드 50바이트 절감) |
| IPAM | cluster-pool, `10.244.0.0/16`, 노드당 /24 | **사내망·서비스 CIDR과 겹치지 않는지 네트워크팀에 확인한다** |
| 정책 집행 모드 | `default` | 정책이 선택한 엔드포인트만 기본 차단된다. `always`로 두면 kube-system까지 차단된다 |
| Operator | 복제본 2 | 컨트롤 플레인 장애에 대비 |
| Hubble TLS | 자동 발급, `cronJob` 방식 | 운영자가 인증서를 수동으로 갱신할 필요가 없다 |
| L7/암호화 | 사용하지 않음 | 요구사항 범위 밖이다. 구성요소와 장애 지점이 줄어든다 |

### 4.2 설치 순서 (kubeadm 기준)

1. 내부 레지스트리에 이미지를 미러링한다: cilium, operator-generic, hubble-relay, hubble-ui(+backend), cilium-envoy, certgen, `cilium connectivity test`용 이미지.
2. Prometheus Operator CRD를 먼저 설치한다(`kubectl apply --server-side`). Cilium values의 `serviceMonitor.enabled: true`가 이 CRD를 필요로 한다. CRD 설치에는 CNI가 필요 없다.
3. kube-proxy를 제거한다. `kubeadm init` 때 `--skip-phases=addon/kube-proxy`를 쓰지 않았다면 DaemonSet과 ConfigMap을 지우고, 각 노드에서 `KUBE-*` iptables 체인을 정리한다.
4. `helm install cilium ... -f cilium/values.yaml`
5. `cilium status --wait`, `cilium connectivity test`(내부 이미지 지정), 노드 9대 모두 `Ready`인지 확인한다.

### 4.3 Helm values (`cilium/values.yaml`)

```yaml
# 이미지는 모두 내부 레지스트리를 가리킨다 (registry.internal 은 예시)
image:            { repository: registry.internal/cilium/cilium,            useDigest: true }
operator:
  image:          { repository: registry.internal/cilium/operator,          useDigest: true }
  replicas: 2
  prometheus: { enabled: true, serviceMonitor: { enabled: true } }

kubeProxyReplacement: true
k8sServiceHost: <API_VIP>          # A5. 개별 노드 IP를 쓰면 안 된다
k8sServicePort: 6443

routingMode: tunnel
tunnelProtocol: vxlan
ipam:
  mode: cluster-pool
  operator:
    clusterPoolIPv4PodCIDRList: ["10.244.0.0/16"]
    clusterPoolIPv4MaskSize: 24

policyEnforcementMode: default
policyAuditMode: true              # 10장 3단계 동안만 true, 이후 false 로 PR

prometheus: { enabled: true, serviceMonitor: { enabled: true } }
envoy:
  prometheus: { enabled: true, serviceMonitor: { enabled: true } }

hubble:
  enabled: true
  eventBufferCapacity: 16383       # 노드별 링 버퍼 (2^n-1). 기본 4095 보다 길게 본다
  tls:
    auto: { enabled: true, method: cronJob }
  relay: { enabled: true, replicas: 2 }
  ui:    { enabled: true }         # Service 는 ClusterIP. 접근은 port-forward 로만 (4.4)
  metrics:
    enableOpenMetrics: true
    serviceMonitor: { enabled: true }
    # 카디널리티를 낮추려고 네임스페이스 단위로만 라벨을 붙인다
    enabled:
      - dns
      - "drop:sourceContext=namespace;destinationContext=namespace"
      - "flow:sourceContext=namespace;destinationContext=namespace"
      - tcp
      - "policy:sourceContext=namespace;destinationContext=namespace"
  export:                          # 6.3 참조
    fileMaxSizeMb: 50
    fileMaxBackups: 5
    static:
      enabled: true
      filePath: /var/run/cilium/hubble/events.log
      allowList:
        - '{"verdict":["DROPPED","AUDIT"]}'   # 모든 차단(정책 외 사유 포함) + audit 판정
        - '{"event_type":[{"type":9}]}'       # policy-verdict: 연결마다 첫 판정 1건
      fieldMask:
        - time
        - node_name
        - verdict
        - drop_reason_desc
        - traffic_direction
        - event_type
        - IP
        - l4
        - source.namespace
        - source.pod_name
        - source.labels
        - destination.namespace
        - destination.pod_name
        - destination.labels
        - policy_match_type
        - is_reply

dashboards:
  enabled: true
  namespace: monitoring            # Grafana 사이드카가 읽는 ConfigMap 으로 배포
```

> 검증 메모: 설치한 버전에서 `event_type` 번호(policy-verdict = 9)와 `fieldMask` 필드 이름이 맞는지 스테이징 단계에서 `hubble observe --type policy-verdict -o json` 출력과 비교해 확인한다. 1.16 이상에서는 판정에 쓰인 정책 이름(`ingress_denied_by` 등)도 남길 수 있다. 사후 검토에 쓸모가 있으므로 지원되면 `fieldMask`에 추가한다.

### 4.4 인터넷 비노출 환경 고려
- 모든 이미지를 digest로 고정하고 내부 레지스트리에서 받는다. Helm 차트는 내부 OCI 레지스트리나 차트 저장소에 둔다.
- Grafana는 플러그인 자동 설치를 끈다. 대시보드는 차트에 포함된 ConfigMap만 쓰고, grafana.com에서 받아오지 않는다.
- Hubble UI에는 자체 인증이 없다. Ingress로 노출하지 않고 `cilium hubble ui`(port-forward)로만 접근한다. Grafana와 Argo CD는 사내 Ingress 뒤에 두고 사내 SSO/LDAP으로 인증한다.

---

## 5. 네트워크 정책 설계 (N1)

### 5.1 정책 모델
- Cilium은 어떤 정책이라도 엔드포인트를 선택하고 `ingress`/`egress` 절을 가지면 그 방향을 기본 차단으로 바꾼다. 따라서 **허용은 양쪽 모두에 써야 한다**. orders→payments를 열려면 payments의 ingress와 orders의 egress 둘 다 허용해야 한다.
- 네임스페이스 식별에는 `k8s:io.kubernetes.pod.namespace` 라벨을 쓴다. 이 값은 파드가 실제로 속한 네임스페이스에서 Cilium이 붙이므로 사용자가 위조할 수 없다.
- 포트는 **파드(컨테이너) 포트** 기준이다. Service가 `443 → targetPort 8443`이어도 정책에는 8443을 쓴다(서비스 변환 뒤에 정책을 평가하기 때문).
- kubelet 헬스 프로브(호스트→로컬 파드)는 Cilium 기본 설정(`allow-localhost`)으로 허용되므로 따로 정책을 쓰지 않는다.

### 5.2 허용 흐름 표

| # | 출발 | 목적지 | 포트 | 판정 | 근거 |
|---|---|---|---|---|---|
| F1 | orders (모든 파드) | payments (모든 파드) | 8443/TCP | 허용 | N1 |
| F2 | payments, orders | kube-system / k8s-app=kube-dns | 53/UDP, 53/TCP | 허용 | N1 |
| F3 | monitoring / app.kubernetes.io/name=prometheus | payments, orders | `metrics` 이름 포트 | 허용 | N1, A6 |
| F4 | 같은 네임스페이스 내부 | 같은 네임스페이스 | 전체 | 허용 | A1 |
| — | 그 밖의 모든 ingress/egress | | | 차단 | N1, A2 |

F1은 요구사항대로 네임스페이스 단위다. payments 안에서 8443을 여는 워크로드가 정해지면 `endpointSelector`를 해당 앱 라벨로 좁히는 것을 권장한다(최소 권한).

### 5.3 정책 매니페스트

저장소 경로는 `policies/<namespace>/`이다. 파일 번호는 읽는 순서일 뿐이며, Cilium 정책은 서로 더해지기만 하고 우선순위가 없다.

**`policies/payments/00-default-deny.yaml`** (orders도 namespace만 바꿔 동일하게 둔다)
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: default-deny
  namespace: payments
spec:
  endpointSelector: {}     # 네임스페이스의 모든 파드
  ingress:
    - {}                   # 빈 규칙: 아무것도 허용하지 않고 기본 차단만 켠다
  egress:
    - {}
```
다른 허용 정책을 실수로 지워도 기본 차단이 유지되도록 기본 차단을 별도 객체로 둔다.

**`policies/payments/10-baseline.yaml`** (orders도 동일)
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: baseline
  namespace: payments
spec:
  endpointSelector: {}
  ingress:
    - fromEndpoints:
        - {}               # 네임스페이스 정책에서 {} 는 같은 네임스페이스 파드만 뜻함 (F4)
  egress:
    - toEndpoints:
        - {}               # F4
    - toEndpoints:         # F2
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: kube-system
            k8s:k8s-app: kube-dns
      toPorts:
        - ports:
            - { port: "53", protocol: UDP }
            - { port: "53", protocol: TCP }
```

**`policies/payments/20-allow-from-orders-8443.yaml`** (F1 수신 측)
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-from-orders-8443
  namespace: payments
spec:
  endpointSelector: {}     # 권장: payments API 파드 라벨로 좁힐 것
  ingress:
    - fromEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: orders
      toPorts:
        - ports:
            - { port: "8443", protocol: TCP }
```

**`policies/orders/20-allow-to-payments-8443.yaml`** (F1 송신 측)
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-to-payments-8443
  namespace: orders
spec:
  endpointSelector: {}
  egress:
    - toEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: payments
      toPorts:
        - ports:
            - { port: "8443", protocol: TCP }
```

**`policies/payments/30-allow-prometheus-scrape.yaml`** (orders도 동일, F3)
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-prometheus-scrape
  namespace: payments
spec:
  endpointSelector: {}
  ingress:
    - fromEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: monitoring
            k8s:app.kubernetes.io/name: prometheus   # Prometheus Operator 가 붙이는 라벨
      toPorts:
        - ports:
            - { port: "metrics", protocol: TCP }     # 이름 포트. 규약이 숫자면 숫자로
```
monitoring 네임스페이스에는 정책을 걸지 않으므로(A3) Prometheus 쪽 egress 허용은 필요 없다. 나중에 monitoring에도 기본 차단을 걸면 대응하는 egress 정책을 같이 추가해야 한다.

### 5.4 정책을 우회하지 못하게 하는 장치
정책 자체보다 "누가 정책을 바꿀 수 있는가"와 "정책을 우회할 수 있는가"가 더 큰 구멍이 되기 쉽다.

| 위험 | 대응 |
|---|---|
| 앱 담당자가 자기 네임스페이스에 허용 정책을 추가 | `ciliumnetworkpolicies`, `ciliumclusterwidenetworkpolicies`, `networking.k8s.io/networkpolicies`(Cilium이 집행함)에 대한 쓰기 권한을 Argo CD 서비스어카운트와 break-glass 계정에만 준다. 기본 `admin`/`edit` ClusterRole에는 `networkpolicies` 쓰기가 들어 있으므로 앱 담당자에게 그대로 주지 말고 별도 Role을 만든다 |
| hostNetwork 파드는 파드 정책을 적용받지 않음 | payments, orders 네임스페이스에 `pod-security.kubernetes.io/enforce: baseline` 이상(가능하면 `restricted`)을 붙인다. baseline은 hostNetwork를 금지한다 |
| Prometheus 라벨을 흉내 낸 파드 | 허용 조건에 네임스페이스 `monitoring`이 함께 걸려 있고, monitoring에 배포할 수 있는 사람은 운영자뿐이다 |
| Git에 없는 정책이 `kubectl`로 추가됨 | 8.6의 미관리 객체 탐지 |

---

## 6. 흐름 가시성 (N2)

요구는 "허용·차단 흐름을 L3/L4로 조회"다. 조회 시점에 따라 세 층으로 나눈다.

| 층 | 수단 | 조회 범위 | 용도 |
|---|---|---|---|
| 실시간·최근 | Hubble Relay + `hubble` CLI / Hubble UI | 노드별 링 버퍼(16383건). 트래픽에 따라 수 분~수 시간 | 장애 대응 중 바로 확인 |
| 과거 | exporter → Alloy → Loki | 15일 (제안값, 13장 Q8) | 사후 검토(N4), 사건 재구성 |
| 집계 | Hubble 지표 → Prometheus/Grafana | 15일 | 추세 확인, 알림 |

### 6.1 실시간 조회
`hubble` CLI를 운영자 PC에 설치하고 `cilium hubble port-forward`로 Relay에 붙는다. Relay가 9개 노드의 흐름을 모아서 준다.

### 6.2 링 버퍼만으로는 부족한 이유
링 버퍼는 노드별로 고정 크기라서 트래픽이 많으면 몇 분 만에 덮어써진다. N4의 사후 검토에서는 "긴급 변경 동안 어떤 흐름이 막혔고 열렸는가"를 하루 뒤에도 볼 수 있어야 하므로 영속 저장소가 필요하다.

### 6.3 과거 흐름 저장 (exporter → Loki)
- **무엇을 남기나**: 모든 패킷을 남기면 양이 너무 많다. 아래 두 가지만 남긴다.
  - `DROPPED`, `AUDIT` 판정: 차단된 흐름 전부
  - `policy-verdict` 이벤트: 연결이 처음 맺어질 때 정책 판정 1건. 허용된 흐름도 연결 단위로 남는다
- **수집**: Alloy DaemonSet이 hostPath `/var/run/cilium/hubble/events.log`를 읽어 `job="hubble-flows"`, `node` 라벨을 붙여 Loki로 보낸다. 로그 회전은 exporter가 처리한다(50MB × 5).
- **Loki**: SingleBinary 모드, 파일시스템 PV. compactor `retention_enabled: true`, `limits_config.retention_period: 360h`(15일).
- **용량 추정**: 하루 저장량 ≈ 새 연결 수/초 × 86,400 × 이벤트당 약 0.5–1KB ÷ 압축률(약 10배). 예를 들어 클러스터 전체에서 초당 100개 연결이면 원본 하루 4–9GB, 압축 후 1GB 미만이므로 15일에 약 15GB다. 1단계에서는 PV 50Gi로 시작하고, 운영 첫 주의 실측값으로 조정한다.

> 대안: 단기 조회만으로 충분하다고 합의하면 Loki와 Alloy를 빼고 링 버퍼와 지표만 쓴다. 그러면 구성요소 2개가 줄지만, 하루 지난 긴급 변경은 흐름 근거 없이 사후 검토를 해야 한다. 운영 인력이 적을수록 사후 검토 근거를 자동으로 남기는 편이 낫다고 보고 포함을 권장한다.

### 6.4 Hubble 지표
`hubble_drop_total`, `hubble_flows_processed_total`, `hubble_policy_verdicts_total`에 출발·목적지 네임스페이스 라벨을 붙인다(4.3). 파드 단위 라벨은 카디널리티가 커지므로 붙이지 않는다. Cilium 차트에 포함된 Hubble 대시보드를 Grafana에 올린다.

### 6.5 조회 예시 (런북에 수록)
```bash
# 최근 10분간 payments 로 향한 차단
hubble observe --to-namespace payments --verdict DROPPED --since 10m

# orders → payments 8443 흐름 (허용 확인)
hubble observe --from-namespace orders --to-namespace payments --port 8443 --type policy-verdict

# audit 단계: 강제 모드였다면 막혔을 흐름
hubble observe --verdict AUDIT --since 1h -o compact
```
```logql
# Loki (Grafana Explore): 지난 하루 payments 로 들어오다 차단된 흐름
{job="hubble-flows"} | json | flow_verdict="DROPPED" | flow_destination_namespace="payments"
```

---

## 7. 지표 수집·보관 (N3)

### 7.1 수집 대상

| 지표 | 출처 | 예시 메트릭 |
|---|---|---|
| 노드 CPU/메모리/네트워크 | node-exporter (DaemonSet, 9대 전부) | `node_cpu_seconds_total`, `node_memory_MemAvailable_bytes`, `node_network_receive_bytes_total` |
| 파드 CPU/메모리/네트워크 | kubelet 내장 cAdvisor | `container_cpu_usage_seconds_total`, `container_memory_working_set_bytes`, `container_network_receive_bytes_total` |
| 파드 메타데이터 | kube-state-metrics | `kube_pod_info`, `kube_pod_container_resource_requests` |
| Cilium/Hubble | agent 9962, Hubble 9965, operator 9963, envoy 9964 | 4.3, 6.4 |

컨트롤 플레인 노드에도 node-exporter를 배포해야 하므로 해당 taint에 대한 toleration을 넣는다(차트 기본값에 포함됨).

### 7.2 용량 산정 (추정, 운영 1주 뒤 실측으로 보정)
- 활성 시계열: node-exporter 약 1만, cAdvisor 약 4만(파드 200개 가정), kube-state-metrics 약 2만, apiserver 약 5만, Cilium/Hubble 약 2만으로 **합계 약 15만**
- 수집 간격 30초 → 초당 약 5천 샘플
- 15일 저장량 ≈ 5,000 × 1,296,000초 × 약 2바이트 ≈ **13GB**. WAL과 컴팩션 여유를 두고 **PV 50Gi**로 잡는다.
- 메모리: 요청 4Gi, 제한 8Gi
- 확인 지표: `prometheus_tsdb_head_series`, `prometheus_tsdb_storage_blocks_bytes`

### 7.3 가용성
Prometheus 복제본 2개를 서로 다른 워커 노드에 둔다(hard anti-affinity). 각 복제본이 로컬 PV에 독립적으로 수집하므로 노드 하나를 잃어도 15일 데이터가 남는다. 두 복제본의 값이 미세하게 다를 수 있지만 운영 목적에는 문제가 없다. Thanos 같은 장기 보관 계층은 요구 기간(15일)에 비해 과하고 운영 부담만 늘어나므로 쓰지 않는다.

스토리지는 사내 StorageClass를 쓴다(13장 Q6). 분산 스토리지가 없으면 local PV(local-static-provisioner)를 쓴다. local PV에서는 파드가 그 노드에 묶이므로 복제본 2개가 반드시 필요하다.

### 7.4 values (`monitoring/kube-prometheus-stack/values.yaml` 발췌)
```yaml
global:
  imageRegistry: registry.internal

prometheus:
  prometheusSpec:
    replicas: 2
    podAntiAffinity: hard
    scrapeInterval: 30s
    retention: 15d
    retentionSize: 40GB          # 디스크 보호용 안전장치. 15일치 추정(13GB)보다 충분히 크게 잡는다
    # 차트 release 라벨이 없는 ServiceMonitor(Cilium 등)도 수집
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
    resources:
      requests: { cpu: "1", memory: 4Gi }
      limits:   { memory: 8Gi }
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: <STORAGE_CLASS>
          resources: { requests: { storage: 50Gi } }

alertmanager:
  alertmanagerSpec: { replicas: 2 }

grafana:
  plugins: []
  sidecar: { dashboards: { enabled: true, searchNamespace: ALL } }

# kubeadm 기본값에서 127.0.0.1 에만 바인딩되어 거짓 TargetDown 알림을 내는 대상, 또는 없는 대상
kubeProxy:             { enabled: false }   # kube-proxy 대체 사용
kubeEtcd:              { enabled: false }   # 필요하면 kubeadm 설정에서 listen 주소를 바꾼 뒤 켠다
kubeScheduler:         { enabled: false }
kubeControllerManager: { enabled: false }
```
`retentionSize` 주의: 디스크가 이 크기에 먼저 닿으면 15일이 지나기 전에 오래된 데이터가 지워져 N3를 어기게 된다. 그래서 7.5의 알림으로 감시한다.

### 7.5 "15일 보관"을 검증하는 알림
설정값만으로는 실제 보관을 보장할 수 없으므로 결과를 측정한다.

```yaml
- alert: PrometheusSizeRetentionTriggered     # 크기 제한 때문에 데이터가 삭제됨 = N3 위반 가능
  expr: increase(prometheus_tsdb_size_retentions_total[1h]) > 0
  labels: { severity: critical }
- alert: PrometheusRetentionShorterThan15d    # 운영 16일째부터 활성화
  expr: (time() - prometheus_tsdb_lowest_timestamp_seconds) < 14.5 * 86400
  for: 1h
  labels: { severity: warning }
- alert: PrometheusDiskFillingUp
  expr: kubelet_volume_stats_available_bytes{namespace="monitoring",persistentvolumeclaim=~"prometheus-.*"}
        / kubelet_volume_stats_capacity_bytes < 0.2
  for: 30m
  labels: { severity: warning }
```

---

## 8. 정책 변경 관리 (N4)

### 8.1 저장소 구조
```
infra-netpol/
├── cilium/values.yaml                 # Helm CLI 로 적용 (Argo 아님)
├── policies/
│   ├── payments/  00-default-deny.yaml 10-baseline.yaml 20-... 30-...
│   └── orders/    ...
├── monitoring/
│   ├── kube-prometheus-stack/values.yaml
│   ├── loki/values.yaml
│   ├── alloy/values.yaml
│   └── rules/                         # 9장 알림 규칙
├── argocd/
│   ├── project.yaml                   # AppProject (허용 리소스·네임스페이스 제한)
│   └── apps/                          # Application 매니페스트
├── tests/
│   ├── conftest/                      # 정책 린트 규칙 (Rego)
│   └── smoke/                         # PostSync 연결 테스트 Job + 프로브 배포
└── CODEOWNERS                         # 두 운영자 모두 지정
```

### 8.2 정상 변경 흐름
```
브랜치 작업 → PR → CI(자동 검사) → 다른 운영자 승인 → main 머지
→ Argo CD 자동 동기화 → PostSync 연결 테스트 → 결과 알림
```

### 8.3 적용 전 검토 장치

| 장치 | 내용 |
|---|---|
| 브랜치 보호 | main에 직접 push 금지. 승인 1건 필수, 작성자 본인의 승인은 인정하지 않음. CI 통과 필수 |
| CODEOWNERS | `policies/`, `cilium/`, `argocd/` 경로에 두 운영자 지정 |
| CI: 스키마 | `kubeconform`에 Cilium CRD 스키마를 넣어 검사. 스키마 파일은 저장소나 내부 미러에 둔다(인터넷 비노출) |
| CI: 정책 린트 (conftest) | ① 앱 네임스페이스마다 `default-deny`가 있는지 ② `fromEntities`/`toEntities`에 `world`·`all` 금지 ③ `toPorts` 없는 네임스페이스 간 허용 금지 ④ `CiliumClusterwideNetworkPolicy` 추가 시 경고 |
| CI: 차이 확인 | 사내 러너에서 읽기 전용 자격으로 `argocd app diff`(또는 `kubectl diff`)를 실행하고 결과를 PR 코멘트로 단다. 리뷰어는 실제로 바뀔 객체를 보고 승인한다 |
| 적용 후 검증 | Argo CD PostSync 훅 Job이 10.3의 연결 테스트를 실행한다. 실패하면 동기화가 실패로 표시되고 알림이 간다 |
| 권한 | 운영자 평상시 kubeconfig는 정책 리소스에 읽기 전용이다. 쓰기는 Argo CD 서비스어카운트만 한다(5.4) |

Argo CD Application(policies) 설정: `automated: { prune: true, selfHeal: true }`. selfHeal이 켜져 있으면 클러스터에서 직접 바꾼 내용이 몇 분 안에 Git 상태로 되돌아간다. 이 점이 8.5 경로 B의 절차를 결정한다.

### 8.4 2인 체제에서 검토가 막히는 경우
한 명이 휴가이거나 부재중이면 승인자가 없다. 긴급하지 않은 변경은 기다린다. 기다릴 수 없으면 긴급 변경으로 처리해 절차와 기록을 남긴다. 승인 규칙을 조용히 우회하는 경로는 만들지 않는다.

### 8.5 긴급 변경 절차

**경로 A: Git이 동작할 때 (기본)**
1. `emergency/<요약>` 브랜치에서 PR을 만들고 `emergency` 라벨을 붙인다.
2. 운영자가 관리자 권한으로 브랜치 보호를 우회해 직접 머지한다. 우회 권한은 두 운영자에게만 있고, Git 서비스 감사 로그에 남는다.
3. `argocd app sync policies`로 즉시 반영한다.
4. 이 경로는 머지 시점에 이미 Git에 반영되었으므로 24시간 기한은 사후 검토에만 적용된다.

**경로 B: Git이나 Argo CD를 쓸 수 없을 때 (break-glass)**
예: Git 서버 장애, 정책 문제로 Argo CD 자체가 동작하지 않음.
1. 금고에 보관한 break-glass kubeconfig를 꺼낸다. 꺼낸 사실을 팀 채널에 알린다.
2. 정책 Application의 자동 동기화를 끈다(`argocd app set policies --sync-policy none`, 또는 Argo가 죽었으면 생략). 끄지 않으면 selfHeal이 변경을 되돌린다.
3. `kubectl apply` / `kubectl edit`로 변경한다. kube-apiserver 감사 로그에 사용자, 시각, 내용이 남는다.
4. Hubble로 효과를 확인한다(6.5).
5. **24시간 안에**: 클러스터의 실제 상태를 Git에 커밋하고 PR을 만든다. 다른 운영자가 이 PR을 검토하면 그것이 사후 검토가 된다. 머지한 뒤 자동 동기화를 다시 켠다. Argo CD가 Synced 상태인지 확인한다.

**사후 검토 (두 경로 공통, 24시간 이내)**
`emergency` 라벨 PR을 머지하면 사후 검토 이슈가 자동으로 생성된다(CI 작업). 다음 항목을 기록한다.
- 변경 내용과 이유, 장애 티켓 링크
- 적용 시각과 Git 반영 시각
- 변경 전후의 흐름 근거: Loki 쿼리 결과, Hubble 지표 패널 링크
- 결정: 변경 유지, 원복, 더 좁은 정책으로 대체 중 하나
- 재발 방지 항목

### 8.6 24시간 기한을 기계적으로 강제
사람의 기억에 맡기지 않고 알림으로 감시한다.

| 감시 대상 | 방법 | 알림 |
|---|---|---|
| Git과 클러스터 불일치 | Argo CD 지표 `argocd_app_info{name="policies",sync_status="OutOfSync"}` | 1시간 지속 시 warning, 20시간 지속 시 critical(기한 4시간 전) |
| 자동 동기화가 꺼진 채 방치 | `argocd_app_info`의 autosync 라벨 또는 Application 스펙을 주기적으로 확인 | 20시간 지속 시 critical |
| Git에 없는 정책 객체 | 10분 주기 CronJob이 `cnp`/`ccnp`/`networkpolicies` 전체를 조회해 Argo CD 추적 어노테이션(`argocd.argoproj.io/tracking-id`)이 없는 객체를 찾으면 실패 종료. `kube_job_status_failed`로 알림. AppProject `orphanedResources.warn: true`로 UI에도 표시 | 발견 즉시 warning, 20시간 지속 시 critical |
| break-glass 사용 | apiserver 감사 정책에서 `cilium.io`와 `networking.k8s.io` 정책 리소스 변경을 `RequestResponse` 수준으로 기록 | 사후 검토 자료로 사용 |

감사 정책은 kubeadm `ClusterConfiguration`의 `apiServer.extraArgs`(`audit-policy-file`, `audit-log-path`, `audit-log-maxage=30`)와 extraVolumes로 컨트롤 플레인 3대에 똑같이 넣는다.

---

## 9. 알림

| 알림 | 조건 (요지) | 심각도 |
|---|---|---|
| CiliumAgentNotReady | cilium DaemonSet 가용 수 < 노드 수, 5분 | critical |
| HubbleRelayDown | relay 대상 down, 10분 | warning |
| PolicyDropSpike | `sum by (source_namespace,destination_namespace)(rate(hubble_drop_total{reason="POLICY_DENIED"}[5m]))`가 평소 기준선보다 높음 (임계값은 1주 관찰 후 결정) | warning |
| OrdersToPaymentsDropped | orders→payments 사이에 정책 차단 발생. 허용해야 할 흐름이 포트 불일치 등으로 막혔을 가능성 | warning |
| NetpolSmokeTestFailed | PostSync 또는 주기 연결 테스트 실패 | critical |
| 8.6 항목 | OutOfSync, 자동 동기화 꺼짐, 미관리 객체 | warning → critical |
| 7.5 항목 | 보관 기간, 디스크 | critical / warning |
| 노드·파드 기본 | kube-prometheus-stack 기본 규칙 (NodeFilesystem, KubePodCrashLooping 등) | 기본값 |

알림 경로는 Alertmanager에서 사내 메신저나 메일로 보낸다(13장 Q7). 외부 SaaS로 나가지 못할 수 있으므로 사내 엔드포인트를 쓴다.

---

## 10. 도입 순서와 검증

### 10.1 단계
| 단계 | 작업 | 완료 기준 |
|---|---|---|
| 0. 준비 | 이미지·차트 미러링, Git 저장소·브랜치 보호·CI 러너, CIDR 확인, break-glass 자격 발급·보관 | 체크리스트 완료 |
| 1. CNI | 4.2 절차대로 Cilium 설치 (`policyAuditMode: true`) | 노드 9대 Ready, `cilium connectivity test` 통과 |
| 2. 관측 | kube-prometheus-stack, Loki, Alloy 설치. Hubble 대시보드 확인 | 7.1의 지표가 모두 조회됨, Loki에 흐름 로그 유입 |
| 3. GitOps | Argo CD 설치, AppProject와 Application 등록, 감사 정책 적용 | 테스트 PR이 승인→동기화→PostSync까지 동작 |
| 4. 정책 audit | 5.3 정책을 PR로 머지. audit 모드라 실제로 차단되지 않음 | 최소 1주(앱 배포 뒤 기준) `--verdict AUDIT` 흐름을 검토하고, 누락된 egress(A2)를 정책에 반영 |
| 5. 정책 강제 | `policyAuditMode: false`로 values PR, `helm upgrade`(agent 롤링 재시작) | 10.3 테스트 전부 통과, 앱 정상 |
| 6. 안정화 | 16일째 보관 알림 활성화, 알림 임계값 조정, 용량 실측 반영 | 7.5 알림 정상, 8.6 시나리오 리허설 1회 |

`policyAuditMode`는 agent 전역 설정이다. 정책이 걸린 곳이 앱 네임스페이스뿐이므로 지금은 전역 설정으로 충분하다.

### 10.2 연결 테스트 구성
- 프로브 서버: payments에 `agnhost netexec`을 8443과 8080으로, orders에 8080으로 띄운다(라벨 `app: netpol-probe`, `metrics` 포트 포함). 이미지는 내부 미러에서 받는다.
- 프로브 클라이언트: 각 네임스페이스와 `default`에서 `agnhost connect --timeout=3s <대상>:<포트>`를 실행한다. 종료 코드가 기대값과 같으면 성공으로 본다.
- 실행 시점: Argo CD PostSync 훅에서 매 동기화마다 실행하고, 별도로 CronJob이 15분마다 실행한다(정책 외 원인으로 생긴 회귀도 잡기 위해).

### 10.3 테스트 표
| # | 출발 | 목적지 | 기대 |
|---|---|---|---|
| 1 | orders | payments:8443/TCP | 허용 |
| 2 | orders | payments:8080/TCP | 차단 |
| 3 | payments | orders:8080/TCP | 차단 |
| 4 | payments | payments:8080 (같은 네임스페이스) | 허용 (A1) |
| 5 | orders, payments | kube-dns:53 UDP/TCP (`nslookup kubernetes.default`) | 허용 |
| 6 | monitoring/prometheus | payments, orders `metrics` 포트 | 허용 (Prometheus 타깃 상태 UP으로 확인) |
| 7 | monitoring/기타 파드 | payments `metrics` 포트 | 차단 |
| 8 | orders | 클러스터 밖 IP (사내 임의 주소) | 차단 (A2) |
| 9 | default | payments:8443 | 차단 |

차단 케이스는 연결 실패와 함께 `hubble observe --verdict DROPPED`에 `POLICY_DENIED`로 나타나는지도 확인한다. 이것으로 N2도 함께 검증된다.

---

## 11. 운영 (2인 체제)

### 11.1 정기 업무
| 주기 | 업무 | 소요 |
|---|---|---|
| 매일 | 알림 확인 (자동화된 항목은 알림이 올 때만 대응) | 5분 |
| 매주 | 정책 차단 상위 흐름 검토(Grafana Hubble 대시보드), 열린 사후 검토 이슈 정리 | 30분 |
| 매월 | Cilium·차트 패치 버전 검토(PR), Prometheus·Loki 용량 추세 확인, break-glass 자격 보관 상태 점검 | 1시간 |
| 분기 | 긴급 변경 경로 B 리허설, 복구 절차(Prometheus 노드 장애) 점검 | 2시간 |

### 11.2 런북 목차 (저장소 `docs/runbooks/`)
1. "서비스 A가 B에 연결하지 못한다" → `hubble observe --from-pod ... --verdict DROPPED`, 판정 사유별 조치
2. 새 허용 흐름 추가 요청 처리 (요청 양식: 출발·목적지·포트·사유·기한)
3. 긴급 변경 경로 A / B (8.5)
4. Cilium 업그레이드 (values PR → 노드 1대 카나리 → 전체)
5. Prometheus 복제본 1개 장애 복구 (PV 재생성 시 데이터 손실은 다른 복제본이 메움)
6. Loki 디스크 부족

### 11.3 앱 네임스페이스 추가 시
`policies/<new-ns>/`에 00/10/30 파일을 복사한다. conftest 규칙 ①이 default-deny 누락을 막는다. PSA 라벨과 RBAC Role도 같은 PR에 넣는다.

---

## 12. 위험과 대응

| 위험 | 영향 | 대응 |
|---|---|---|
| 앱에 필요한 egress(외부 API, apiserver 등)를 빠뜨림 | 강제 전환 후 장애 | 4단계 audit 기간, `AUDIT` 판정 검토, 강제 전환 직후 집중 관찰 |
| kube-proxy 대체 설정 오류(`k8sServiceHost`) | 클러스터 전체 서비스 장애 | API VIP 사용, 1단계에서 connectivity test로 검증. 워크로드 투입 전이라 재설치 비용이 낮다 |
| Pod CIDR이 사내망과 겹침 | 특정 사내 대역에 접근 불가 | 0단계에서 네트워크팀 확인 |
| 크기 제한 때문에 15일 전에 데이터 삭제 | N3 위반 | `retentionSize` 여유, 7.5 알림 |
| 2인 중 1인 부재로 검토 지연 | 변경 지연 | 8.4: 긴급 절차로 처리하고 기록을 남긴다 |
| break-glass 변경이 Git에 반영되지 않고 잊힘 | 다음 동기화 때 되돌아가 장애 재발, N4 위반 | 8.6 알림(20시간 critical), 사후 검토 이슈 자동 생성 |
| Hubble 흐름 로그량이 예상보다 많음 | Loki 디스크 부족 | exporter 필터를 policy-verdict와 drop으로 제한, fieldMask, 실측 후 PV 조정 |
| 인터넷 비노출로 이미지·스키마 누락 | 설치·CI 실패 | 0단계 미러링 체크리스트에 connectivity test 이미지, certgen, CRD 스키마 포함 |

---

## 13. 미결 질문 (확정 전에 답이 필요함)

| # | 질문 | 관련 |
|---|---|---|
| Q1 | 같은 네임스페이스 안의 파드 간 통신을 허용해도 되는가? | A1, F4 |
| Q2 | payments·orders가 클러스터 밖(사내 DB, 외부 결제사 등)이나 kube-apiserver로 나가야 하는가? 대상과 포트는? | A2 |
| Q3 | 클러스터 밖에서 payments·orders로 들어오는 경로(Ingress 컨트롤러, LB)가 있는가? 있다면 해당 ingress 허용이 필요하다 | N1 |
| Q4 | 앱 지표 포트 규약(이름 `metrics` 또는 숫자)? | A6, F3 |
| Q5 | Pod CIDR `10.244.0.0/16`과 서비스 CIDR이 사내망과 겹치지 않는가? 노드가 모두 같은 L2에 있는가(native routing 가능 여부)? | 4.1 |
| Q6 | 사용할 수 있는 StorageClass(분산 스토리지 또는 local PV)? | 7.3 |
| Q7 | 알림을 받을 사내 채널(메신저 웹훅, 메일)? | 9 |
| Q8 | 흐름 로그 보관 기간: 15일 제안. 감사·규정 요구가 더 긴가? (payments는 결제 관련이므로 보안 규정 확인 권장) | 6.3 |
| Q9 | 사내 Git 서비스 종류와, 관리자 우회 머지 및 감사 로그 지원 여부? | A7, 8.5 |
| Q10 | 아웃바운드 인터넷이 완전히 차단되어 있는가, 프록시가 있는가? | A4 |
