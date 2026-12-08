# Cilium 기반 네임스페이스 간 네트워크 보안 정책 및 모니터링 설계 (검토 반영본)

- 대상: 온프레미스 Kubernetes 1.31 클러스터, 컨트롤 플레인 3대와 워커 6대, Ubuntu 24.04. 새로 구성하는 클러스터이며 CNI는 아직 설치하지 않았다.
- 네임스페이스: `payments`, `orders`, `monitoring`
- 근거 문서: `requirements.md` (N1~N4, 인터넷 비노출, 운영 인력 2명)
- 작성 방식: platform, network, security, reliability 네 관점의 설계안을 종합하고, 직접 검토해 서로 충돌하거나 틀린 부분을 고쳤다. 고친 내역은 §10에 있다.

---

## 1. 설계 원칙

1. **구성요소 최소화.** 운영 인력이 2명이므로 요구사항을 직접 충족하는 컴포넌트만 새로 들인다. 별도 정책 엔진(Kyverno 등)보다 Kubernetes 내장 기능(ValidatingAdmissionPolicy, RBAC)을 먼저 쓴다.
2. **Git을 단일 기준으로 삼는다.** Cilium 설치값, 네트워크 정책, 모니터링 설정을 모두 Git에 두고 Argo CD로 적용한다.
3. **단계적으로 차단한다.** 허용 정책을 먼저 배포하고 audit 모드로 검증한 뒤에 실제 차단을 켠다.
4. **증적은 클러스터 밖에도 남긴다.** 감사 로그와 dead-man 알림을 외부 VM으로 보내 클러스터 전체가 장애여도 남게 한다.

## 2. 전체 구성

```
                  ┌──────────────── 폐쇄망 내부 ─────────────────┐
  Git 서버 ──PR/리뷰──▶ Argo CD ──sync──▶ Cilium CNP / Helm values / 모니터링 스택
                                                   │
  Harbor (이미지·차트 미러) ◀── 반입망에서 digest 고정 미러링
                                                   │
  Cilium agent ─▶ Hubble ─┬─ Relay ─▶ hubble CLI/UI (실시간, port-forward)
                          └─ flow export(파일) ─▶ Alloy ─▶ Loki (15일, N2 이력)
  node-exporter / kubelet(cAdvisor) / KSM / Cilium·Hubble metrics ─▶ Prometheus x2 (15일, N3)
  Prometheus ─▶ Alertmanager ─▶ 사내 메일/메신저 ;  Watchdog ─▶ 외부 운영 VM(dead-man)
  kube-apiserver audit log ─▶ 외부 운영 VM (보관)
                  └──────────────────────────────────────────────┘
```

## 3. 플랫폼: Cilium 설치

### 3.1 설치 순서
1. 컨트롤 플레인 앞에 API VIP를 구성한다(kube-vip, 또는 keepalived와 HAProxy). kube-proxy 대체 모드에서는 Cilium이 이 VIP로 API 서버에 접속하므로 **VIP부터 안정적으로 동작해야 한다.**
2. `kubeadm init --skip-phases=addon/kube-proxy`로 kube-proxy 없이 초기화한다.
3. 처음 한 번은 Helm CLI로 Cilium을 설치하고, 이어서 Argo CD를 설치한다. 그 뒤 같은 values 파일로 Cilium Helm release를 Argo CD Application으로 넘긴다.

### 3.2 버전
- Cilium 1.18.x의 최신 패치를 쓴다. **설치 전에 Cilium 공식 호환표에서 K8s 1.31 지원 여부를 확인한다.** 이 문서를 쓰면서는 확인하지 않았다.
- 마이너 버전은 한 단계씩만 올린다. 순서는 `cilium preflight`, 스테이징 또는 워커 1대에서 리허설, 노드 단위 롤링이다.

### 3.3 Helm values (핵심)
```yaml
kubeProxyReplacement: true
k8sServiceHost: <API_VIP>
k8sServicePort: 6443

ipam:
  mode: cluster-pool
  operator:
    clusterPoolIPv4PodCIDRList: ["10.200.0.0/16"]   # 사내 대역과 겹치지 않는지 확인
    clusterPoolIPv4MaskSize: 24

routingMode: tunnel          # 노드가 동일 L2임이 확인되면 native + autoDirectNodeRoutes로 전환 검토
tunnelProtocol: vxlan
bpf:
  masquerade: true

encryption:                  # 노드 간 파드 트래픽 암호화 (payments 보호)
  enabled: true
  type: wireguard

policyEnforcementMode: default
policyAuditMode: false       # 롤아웃 2단계에서만 true (§9)

prometheus: { enabled: true, serviceMonitor: { enabled: true } }
operator:
  prometheus: { enabled: true, serviceMonitor: { enabled: true } }

hubble:
  enabled: true
  relay: { enabled: true }
  ui: { enabled: true }      # Ingress 미생성, port-forward로만 접근
  tls: { enabled: true }     # Relay ↔ agent mTLS
  metrics:
    serviceMonitor: { enabled: true }
    enabled:
      - drop
      - tcp
      - flow
      - "policy:sourceContext=namespace;destinationContext=namespace"
  export:
    static:
      enabled: true
      filePath: /var/run/cilium/hubble/events.log
      fieldMask: [time, verdict, drop_reason, source.namespace, source.pod_name,
                  destination.namespace, destination.pod_name, IP, l4, traffic_direction,
                  policy_match_type, is_reply]
      # allowList는 §6.2 참고
```

### 3.4 폐쇄망 이미지 공급
- 사내 **Harbor**에 다음 이미지를 digest로 미러링한다.
  - cilium, cilium-operator, hubble-relay, hubble-ui
  - envoy: L7을 쓰지 않더라도 차트 기본값에 들어 있으면 함께 미러링한다.
  - Argo CD, kube-prometheus-stack 구성 이미지, Loki, Alloy
- Helm 차트는 Harbor OCI 저장소에 보관하고, values의 `image.repository`와 `digest`를 Harbor 주소로 고정한다.
- 반입할 때 업스트림 cosign 서명을 검증하고 Trivy로 스캔한다. 이 검증은 반입 절차에서 하고, 클러스터 안에서 강제하는 정책 엔진은 2단계 과제로 미룬다.

## 4. 네트워크 정책 (N1)

### 4.1 구조
- Git 경로는 `policies/payments/`와 `policies/orders/`이다.
- 정책은 **네임스페이스별 CiliumNetworkPolicy(CNP)**로 작성한다. CNP에서 `fromEndpoints: [{}]`는 "같은 네임스페이스의 모든 엔드포인트"를 뜻하므로 네임스페이스 내부 통신을 짧게 허용할 수 있다. CCNP로는 "같은 네임스페이스"를 표현하기 어렵다.
- 정책이 엔드포인트를 하나라도 선택하면, 그 방향(ingress 또는 egress)은 명시적으로 허용한 것 말고는 모두 차단된다. 따라서 아래 `baseline` 정책이 곧 기본 차단(default-deny)이다.
- 네임스페이스는 **`k8s:io.kubernetes.pod.namespace` 레이블로만 구분한다.** Cilium이 파드가 실제로 속한 네임스페이스를 보고 붙이는 값이라 사용자가 위조할 수 없다. 네임스페이스 커스텀 레이블(`io.cilium.k8s.namespace.labels.*`)이나 `app=` 레이블은 네임스페이스 구분에 쓰지 않는다.

### 4.2 정책 목록

| 정책 | 위치 | 방향 | 허용 내용 |
|---|---|---|---|
| `baseline` | payments, orders 각각 | ingress | 같은 네임스페이스, monitoring의 Prometheus → 앱 메트릭 포트 |
| `baseline` | payments, orders 각각 | egress | 같은 네임스페이스, kube-dns UDP/TCP 53 |
| `allow-from-orders` | payments | ingress | orders → TCP 8443 |
| `allow-to-payments` | orders | egress | payments TCP 8443 |

### 4.3 YAML

```yaml
# policies/payments/baseline.yaml  (orders/baseline.yaml은 namespace만 다름)
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: baseline
  namespace: payments
spec:
  endpointSelector: {}
  ingress:
    - fromEndpoints: [{}]                      # 같은 네임스페이스
    - fromEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: monitoring
            k8s:app.kubernetes.io/name: prometheus
      toPorts:
        - ports: [{ port: "9102", protocol: TCP }]   # 실제 앱 메트릭 포트로 교체, 숫자로 고정
  egress:
    - toEndpoints: [{}]                        # 같은 네임스페이스
    - toEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: kube-system
            k8s:k8s-app: kube-dns
      toPorts:
        - ports:
            - { port: "53", protocol: UDP }
            - { port: "53", protocol: TCP }
---
# policies/payments/allow-from-orders.yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-from-orders
  namespace: payments
spec:
  endpointSelector: {}            # 8443을 받는 워크로드로 좁힐 수 있으면 app 레이블로 한정
  ingress:
    - fromEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: orders
      toPorts:
        - ports: [{ port: "8443", protocol: TCP }]
---
# policies/orders/allow-to-payments.yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-to-payments
  namespace: orders
spec:
  endpointSelector: {}
  egress:
    - toEndpoints:
        - matchLabels:
            k8s:io.kubernetes.pod.namespace: payments
      toPorts:
        - ports: [{ port: "8443", protocol: TCP }]
```

### 4.4 정책에서 놓치기 쉬운 트래픽
- **kubelet probe**: 로컬 호스트에서 오는 트래픽은 Cilium 기본 설정에서 허용되므로 규칙을 따로 쓸 필요가 없다.
- **Service를 거치는 접근**: kube-proxy 대체 모드에서는 ClusterIP가 백엔드 파드 IP로 바뀐 뒤에 정책을 평가한다. 그래서 정책은 파드 기준으로 쓰고, 8443은 **Service port가 아니라 파드의 targetPort**여야 한다. 두 값이 다르면 정책 포트를 targetPort에 맞춘다.
- **kube-apiserver 접근**: 앱이 API 서버를 호출한다면 egress에 `toEntities: [kube-apiserver]`를 추가해야 한다. 요구사항에 없는 내용이라 기본은 차단으로 두고, audit 단계에서 실제로 필요한지 확인한다.
- **클러스터 외부 의존성**(사내 DB, 외부 API 등): 요구사항에 없지만 egress 기본 차단에 막힌다. audit 단계에서 발견되면 `toCIDR`로 명시적으로 허용하고 PR로 기록한다. 미결 사항 §11에 올려 두었다.
- **monitoring 네임스페이스**: N1의 대상은 앱 네임스페이스뿐이므로 monitoring에는 1단계에서 기본 차단을 걸지 않는다. 나중에 monitoring의 egress를 제한할 때는 `toEntities: [host, remote-node, kube-apiserver]`를 반드시 넣는다. Prometheus가 hostNetwork 대상인 node-exporter(9100)와 kubelet(10250)에 접근해야 하기 때문이다.
- **DNS L7 가시성**(`rules.dns`): N2는 L3/L4 가시성만 요구하고, DNS 프록시를 켜면 장애 지점이 하나 늘어난다. 그래서 넣지 않는다.

## 5. 변경 관리 (N4)와 보안 통제

### 5.1 정상 경로
- `policies/`, Cilium values, 모니터링 설정은 PR로만 바꾼다.
- Git 서버 브랜치 보호를 건다.
  - main에 직접 push하는 것을 막는다.
  - **CODEOWNERS로 작성자가 아닌 다른 1명의 승인을 필수로 한다.**
  - CI에서 `kubectl apply --dry-run=server`와 CNP 스키마 검증을 돌린다.
- Argo CD Application은 `automated: { prune: true, selfHeal: true }`로 둔다.

### 5.2 권한 (RBAC + ValidatingAdmissionPolicy)
- `cilium.io` 정책 리소스(CNP, CCNP)에 쓰기 권한은 **Argo CD 애플리케이션 컨트롤러 SA**와 **`breakglass` 그룹**에만 준다. 운영자의 일상 계정은 읽기 전용이다.
- RBAC 설정이 잘못될 경우에 대비해 **ValidatingAdmissionPolicy**로 한 번 더 막는다. 위 두 주체가 아니면 `cilium.io` 정책을 만들거나 바꾸거나 지울 수 없게 한다. VAP는 K8s 1.30에서 GA되어 추가 설치가 필요 없다.
- `payments`와 `orders`의 파드 생성 권한은 각 팀의 배포 SA로 제한한다. 네임스페이스 레이블은 위조할 수 없으므로, orders로 위장하는 방법은 orders 네임스페이스에 파드를 직접 만드는 것밖에 없다. 즉 orders의 파드 생성 권한이 곧 payments 8443 접근 권한이며, RBAC 설계에 이 점을 반영한다.

### 5.3 긴급 변경 (break-glass)
아래 순서대로 사용한다.

1. **긴급 PR(1순위)**
   - PR에 `emergency` 레이블을 붙이면 작성자 혼자 머지할 수 있다(브랜치 보호 예외 규칙).
   - 머지되면 CI가 사후 리뷰 이슈를 자동으로 만든다.
   - 변경이 바로 Git에 들어가므로 24시간 조건은 자동으로 충족된다.
2. **kubectl 직접 변경(2순위, Git이나 Argo CD가 장애일 때만)**
   - 금고에 보관한 `breakglass` 그룹 인증서를 쓴다. 인증서는 유효기간을 짧게 발급한다.
   - 해당 Argo CD Application의 selfHeal을 끈다. 끄지 않으면 수정 내용이 바로 Git 상태로 되돌아간다.
   - 차단 정책 때문에 장애가 났다면 **문제 정책을 지우거나 허용 정책을 추가**한다. `policyAuditMode`로 전환하는 방법은 cilium-config를 바꾸고 agent를 재시작해야 해서 긴급 대응에 맞지 않는다.
3. **사후 처리 강제**
   - kube-apiserver 감사 정책에서 `cilium.io` 리소스와 RBAC 리소스를 `RequestResponse` 수준으로 기록하고, 로그를 외부 운영 VM으로 보낸다.
   - 감사 로그에 `breakglass` 그룹의 요청이 나타나면 바로 알림을 보낸다.
   - Argo CD `OutOfSync`나 selfHeal 꺼짐 상태가 **20시간 이어지면 경고, 24시간이면 page**를 보낸다.
   - 24시간 안에 바꾼 내용을 PR로 Git에 반영하고, 나머지 1명이 사후 리뷰한다.

### 5.4 2인 체제의 한계
- 1명이 자리를 비우면 서로 승인할 수 없다. 이때는 긴급 PR 경로로 혼자 머지하고, 상대가 복귀한 뒤 사후 리뷰한다.
- 두 사람이 담합하는 경우는 기술적으로 막을 수 없다. 대신 감사 로그를 외부에 오래 보관해(1년 이상 권장) 나중에 추적할 수 있게 한다.

### 5.5 관측 데이터 접근
- Hubble UI와 Grafana는 Ingress로 노출하지 않는다. `kubectl port-forward`로 접근하고, 사내 SSO가 있으면 OIDC로 연동해 내부망에서만 연다.
- Loki의 flow 로그에는 파드 IP와 통신 관계가 들어 있다. Grafana에서 Loki 데이터소스 접근 권한은 운영자로 제한한다.

## 6. 흐름 가시성 (N2)

### 6.1 실시간
- L3/L4 수준의 허용·차단 흐름은 `hubble observe`로 조회한다. 예:
  - `hubble observe --namespace payments --verdict DROPPED`
  - `hubble observe --namespace payments --verdict FORWARDED`
  - `hubble observe --from-namespace orders --to-port 8443`
- Hubble 링버퍼는 노드 메모리에 있어 재시작하면 사라진다. 실시간 조회와 디버깅에만 쓴다.

### 6.2 이력 (15일)
- 수집 경로: Hubble static exporter가 노드의 파일에 쓰고, Alloy DaemonSet이 그 파일을 수집해 Loki에 저장한다. Loki는 단일 바이너리 모드와 로컬 PV로 운영한다.
- 보존 기간은 15일로 해서 N3와 맞춘다.
- 저장 범위(allowList):
  - `verdict: DROPPED`와 `verdict: AUDIT`은 모두 저장한다.
  - payments나 orders가 출발지 또는 목적지인 **네임스페이스 간 흐름**은 FORWARDED까지 저장한다.
  - 같은 네임스페이스 안의 FORWARDED 흐름은 볼륨을 줄이려고 저장하지 않는다. 이 흐름은 실시간 Hubble로만 조회할 수 있다. **N2의 "허용된 흐름"을 정책 경계를 넘는 흐름으로 해석한 결과이므로, 이 해석은 검토 때 합의가 필요하다.**
- Loki 용량은 100Gi로 시작한다. **audit 단계 1주일 동안 실제 하루 유입량을 재고 그 값으로 다시 산정한다.** 추정치를 그대로 확정하지 않는다.
- Grafana에서 쓰는 Loki 쿼리 예: `{source="hubble"} | json | verdict="DROPPED" | destination_namespace="payments"`

## 7. 지표 수집 (N3)

### 7.1 스택
- kube-prometheus-stack을 쓴다. 구성은 Prometheus Operator, node-exporter, kube-state-metrics, kubelet/cAdvisor 수집, Alertmanager, Grafana다.
- 수집 대상:
  - 노드 지표: node-exporter
  - 파드 CPU, 메모리, 네트워크: cAdvisor
  - Cilium과 Hubble 메트릭
  - 앱 메트릭

### 7.2 용량
- 추정치: 활성 시계열 약 10만 개, 수집 주기 30초, 샘플당 약 1.5B. 이 기준이면 15일에 약 6.5GB다.
- **레플리카마다 로컬 PV 50Gi**를 붙이고 `retention: 15d`로 설정한다.
- `retentionSize: 45GB`는 디스크가 가득 차는 것을 막는 안전장치로만 둔다. 용량 기준 삭제가 일어나면 15일 보관을 지킬 수 없으므로 **사용률 70%에서 경고**를 띄운다.
- 스토리지는 로컬 PV(local-path 또는 TopoLVM)를 쓰고, TSDB가 손상될 위험이 있는 NFS는 쓰지 않는다.

### 7.3 가용성
- **Prometheus**: 레플리카 2개를 서로 다른 워커에 두고(anti-affinity), 각자 같은 대상을 수집한다. Grafana에는 데이터소스를 2개 등록하고 평소에는 한쪽을 조회한다. Thanos 같은 중복 제거 계층은 운영 부담 때문에 두지 않는다.
- **Alertmanager**: 레플리카 2개로 클러스터링한다.
- **Grafana**: 레플리카 1개로 둔다. 대시보드와 데이터소스는 Git 프로비저닝으로 관리하므로 재기동하면 같은 상태로 돌아온다.

## 8. 알림과 운영 (2인 기준)

### 8.1 Page 알림 (5개 이하로 유지)
| 알림 | 조건 |
|---|---|
| CiliumAgentDown | cilium agent가 5분 이상 unready |
| PolicyDropSpike | payments/orders의 `hubble_drop_total{reason="POLICY_DENIED"}`가 평소보다 급증 |
| BreakglassUsed / GitDrift24h | §5.3에 적은 조건 |
| WatchdogMissing | 외부 운영 VM에 Watchdog 신호가 끊김. Prometheus, Alertmanager, monitoring 네임스페이스 전체 장애를 모두 잡는다 |
| HubbleExportStalled | Alloy가 Loki로 보내는 전송량이 10분 이상 0이거나 오류가 남. N2 증적 유실을 막는다 |

### 8.2 티켓 알림 (업무 시간 처리)
- endpoint regeneration 실패
- Prometheus나 Loki PV 사용률 70% 초과
- 인증서 만료 30일 전
- 24시간이 지나지 않은 Argo CD OutOfSync

### 8.3 운영
- 1주 단위로 교대한다.
- 런북은 Git의 `runbooks/`에 둔다. 필수 런북은 API VIP 장애, Cilium agent 장애, 정책 오차단 롤백, break-glass, Loki 디스크 부족이다.
- 분기마다 1번 break-glass 훈련과 API VIP 장애 훈련을 한다.

## 9. 롤아웃 계획

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| 0 | API VIP, Cilium, Harbor 미러, Argo CD를 설치한다 | `cilium status`와 `cilium connectivity test`(내부 미러 이미지 사용)가 통과한다 |
| 1 | 모니터링 스택, Hubble export, Loki, 외부 dead-man을 구성한다 | 노드·파드 지표가 수집되고 flow 로그가 조회된다 |
| 2 | `policyAuditMode: true`를 켜고(agent 재시작 포함) §4의 정책을 전부 배포한다 | 1주일 동안 예상하지 못한 `AUDIT` verdict가 0건이다. 발견된 흐름은 PR로 허용하거나, 의도한 차단으로 문서화한다 |
| 3 | 업무 영향이 적은 시간대에 `policyAuditMode: false`로 바꿔 실제 차단을 켠다. 정책이 선택한 payments와 orders만 차단 대상이다 | 전환 후 2시간 동안 두 사람이 함께 관찰하고, PolicyDropSpike 알림이나 앱 오류율 상승이 없다 |
| 4 | 운영으로 이관한다. 런북을 확정하고 첫 break-glass 훈련을 한다 | — |

- **롤백**: 기본은 Git revert 후 Argo CD 동기화다. 급할 때는 §5.3의 2순위 절차로 문제 정책을 지운다.
- `policyAuditMode`는 전역 설정이라 네임스페이스별로 켜고 끌 수 없다. 그래서 audit 해제는 한 번에 한다. 대신 단계 2에서 두 네임스페이스를 모두 검증해 두는 것으로 위험을 낮춘다.

## 10. 자체 검토에서 고친 점

네 관점의 원안을 종합한 뒤 다음 충돌과 오류를 고쳤다.

| # | 원안 | 문제 | 수정 |
|---|---|---|---|
| 1 | (network) CCNP 하나로 기본 차단과 같은 네임스페이스 허용을 처리 | CCNP로는 "같은 네임스페이스"를 짧게 표현할 수 없음 | 네임스페이스별 CNP `baseline`에 `fromEndpoints: [{}]`를 쓰도록 바꿈 |
| 2 | (reliability) audit 검증 후 네임스페이스 단위로 강제 | `policyAuditMode`는 전역 설정이라 네임스페이스별로 켤 수 없음 | audit은 한 번에 해제하고, 그 전에 두 네임스페이스를 모두 검증하도록 바꿈 (§9) |
| 3 | (reliability) 긴급 시 audit 모드로 전환 | agent를 재시작해야 해서 장애 중에는 느리고 위험함 | 긴급 시에는 정책을 지우거나 허용 정책을 추가하도록 바꿈 (§5.3) |
| 4 | (security) `app=orders` 레이블을 VAP로 통제 | 네임스페이스는 Cilium 레이블로 판별하므로 필요 없음. 실제로 막아야 할 지점은 파드 생성 권한임 | 레이블 VAP를 빼고 파드 생성 RBAC 제한으로 대체 (§5.2) |
| 5 | (security) Kyverno로 이미지 서명 검증 | 2인 운영에 컴포넌트가 하나 더 늘어남 | 서명 검증은 반입 단계에서 하고, 클러스터 안 강제는 2단계 과제로 미룸. RBAC 강제는 내장 VAP로 처리 |
| 6 | Prometheus 용량: platform은 200Gi, reliability는 50GB | 두 안의 산정 근거가 다름 | 계산 근거(약 6.5GB)를 적고 50Gi로 확정. retentionSize 때문에 15일 보관이 깨지지 않도록 70% 경고를 추가 |
| 7 | (reliability) Grafana 레플리카 2개 | 레플리카 간 공유 DB가 필요해 복잡해짐 | Git 프로비저닝을 쓰는 레플리카 1개로 바꿈 |
| 8 | (network) DNS L7 규칙(`rules.dns`) | N2는 L3/L4만 요구하는데 DNS 프록시라는 장애 지점이 늘어남 | 제외 |
| 9 | (reliability) Loki 150GB 고정 | 근거 없는 추정치 | 100Gi로 시작하고 audit 단계 실측값으로 다시 산정 |
| 10 | (reliability) flow 저장 필터 | 같은 네임스페이스 안의 허용 흐름이 빠져서 N2 해석이 갈릴 수 있음 | 해석을 문서에 명시하고 합의 항목으로 올림 (§6.2) |
| 11 | 8443 포트 | Service port와 targetPort가 섞일 수 있음 | 정책 포트는 파드 targetPort 기준임을 명시 (§4.4) |
| 12 | 긴급 변경 경로가 원안마다 다름 (selfHeal 해제 vs 긴급 PR) | 절차가 일관되지 않음 | 긴급 PR을 1순위, kubectl을 2순위로 정하고 24시간 강제 알림을 하나로 통일 |
| 13 | 알림 목록 | platform 원안이 리스크로 지적한 Hubble export 중단이 알림 목록에는 빠져 있었음 | HubbleExportStalled를 page 알림으로 추가 |

## 11. 미결 사항과 확인 필요

1. 앱이 클러스터 밖으로 나가는 egress 대상(DB, 외부 API)과 API 서버 호출 여부. audit 단계에서 확정한다.
2. 앱 메트릭 포트 번호. 문서에는 예시로 9102를 넣었다.
3. 노드가 같은 L2에 있는지. 같다면 native routing으로 바꿀지 결정한다.
4. Pod CIDR `10.200.0.0/16`이 사내 대역과 겹치는지.
5. N2의 "허용 흐름" 범위. 같은 네임스페이스 안의 흐름도 이력으로 보관해야 하는지.
6. Cilium 1.18.x가 K8s 1.31과 호환되는지, Hubble export의 fieldMask/allowList 문법이 실제 차트 버전과 맞는지.
7. 감사 로그 보관과 dead-man 수신에 쓸 외부 운영 VM이 있는지, 감사 로그를 얼마나 보관할지.

## 12. 주요 리스크 요약

| 리스크 | 영향 | 대응 |
|---|---|---|
| 정책 오적용으로 DNS나 의존성이 막힘 | payments/orders 장애 | 1주일 audit, 전환 직후 집중 관찰, 정책 삭제 런북 |
| API VIP 장애 (kube-proxy 대체 모드) | Cilium이 기동하지 못해 클러스터 전체 장애 | VIP 이중화, 장애 훈련 |
| flow 이력 유실 (export 중단, Loki 디스크 고갈) | N2 증적 손실 | export 중단 page 알림, PV 70% 경고, 실측 기반 용량 산정 |
| break-glass로 GitOps를 우회해 드리프트가 남음 | 감사되지 않은 정책이 계속 남음 | 외부 감사 로그, 24시간 page, 사후 리뷰 이슈 자동 생성 |
| 2인 운영 과부하 | 알림 피로, 대응 지연 | page 알림 5개 이하, 컴포넌트 최소화, 런북 |
