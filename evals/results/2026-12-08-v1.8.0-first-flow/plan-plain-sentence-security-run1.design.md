# Cilium 네임스페이스 간 보안 정책 및 모니터링 설계 (plan, kubernetes 프로필, self-review)

범위: requirements.md N1–N4. 온프레미스 K8s 1.31, CP 3 / Worker 6, Ubuntu 24.04, 신규 클러스터(CNI 미설치), 운영 2명.
표기: **[가정]** 확인 전 가정, **[확인필요]** 공식 문서/테스트로 검증할 항목, **[질문]** 사용자만 답할 수 있는 항목.

## 1. 구성 요소

| 영역 | 선택 | 핵심 설정 |
|---|---|---|
| CNI | Cilium (Helm, 버전 고정) 1.17.x **[확인필요: K8s 1.31 호환 매트릭스]** | `kubeProxyReplacement=true`(신규 클러스터라 kube-proxy 미설치), `k8sServiceHost`=CP VIP, operator `replicas=2`, `policyEnforcementMode=default` |
| 흐름 가시성(N2) | Hubble + Hubble Relay + Hubble UI | Relay mTLS(Helm certgen), UI는 Service 미노출·`kubectl port-forward` 전용 |
| 흐름 지표(N2) | Hubble metrics → Prometheus | `drop`, `policy`, `flow:sourceContext=namespace;destinationContext=namespace`(카디널리티 제한) |
| 지표(N3) | kube-prometheus-stack (Prometheus Operator, node-exporter, kube-state-metrics, kubelet/cAdvisor) | `retention=15d`, `retentionSize=40GB`, replicas 2 + PodAntiAffinity, PVC 50Gi/레플리카 |
| 알림 | Alertmanager | 수신처 **[질문]** |
| GitOps(N4) | Argo CD (단일 인스턴스) | `automated: {prune: true, selfHeal: true}` |

커널: Ubuntu 24.04(6.8)는 Cilium eBPF 최소 요구 충족 **[확인필요]**.

## 2. 네트워크 정책 (N1)

원칙: `payments`, `orders`는 ingress/egress 모두 **기본 차단**. 정책은 네임스페이스별 `CiliumNetworkPolicy`(CNP), 모든 규칙 L3/L4만 사용(DNS L7 프록시 미사용 → 에이전트 재시작 시 DNS 의존성 제거).

| 정책 | 네임스페이스 | 방향 | 허용 대상 | 포트 |
|---|---|---|---|---|
| `baseline` | payments, orders | egress | `kube-system` / `k8s-app=kube-dns` | 53/UDP, 53/TCP |
| `baseline` | payments, orders | ingress | 같은 네임스페이스 파드 **[가정: 네임스페이스 내부 통신 허용]** | 전체 |
| `baseline` | payments, orders | ingress | `fromEntities: host`(kubelet 프로브) | 전체 |
| `scrape` | payments, orders | ingress | `monitoring` / `app.kubernetes.io/name=prometheus` | 지표 포트 **[질문: 앱 지표 포트, 가정 9102]** |
| `orders-to-payments` | orders | egress | `payments` 네임스페이스 파드 | 8443/TCP |
| `payments-from-orders` | payments | ingress | `orders` 네임스페이스 파드 | 8443/TCP |

- `endpointSelector: {}`로 ingress·egress 섹션을 모두 둔 CNP가 존재하면 해당 방향은 명시 허용 외 전부 차단된다.
- 외부(world)·kube-apiserver egress는 차단 **[질문: 외부 API/DB 호출 필요 여부]**.
- `monitoring` 네임스페이스: Prometheus egress(스크레이프 대상, DNS, apiserver, 노드 9100/9962/9965) 허용 정책을 2단계에서 추가. node-exporter 때문에 PSA `privileged`.

예시(`payments-from-orders`):
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata: {name: payments-from-orders, namespace: payments}
spec:
  endpointSelector: {}
  ingress:
  - fromEndpoints:
    - matchLabels: {k8s:io.kubernetes.pod.namespace: orders}
    toPorts:
    - ports: [{port: "8443", protocol: TCP}]
```

## 3. 보안 통제

| 통제 | 내용 |
|---|---|
| 정책 쓰기 권한 | `cilium.io` CNP/CCNP create/update/delete는 Argo CD SA만. 운영자 기본 ClusterRole은 읽기 전용 |
| 긴급 권한 | `breakglass-netpol` ClusterRole을 운영자 그룹에 평시 미바인딩, 긴급 시 RoleBinding 생성(생성 자체가 감사 이벤트) |
| 감사 | kube-apiserver audit policy: `cilium.io` 리소스와 RoleBinding 변경 `RequestResponse` 레벨, 90일 보관 **[가정]** |
| Pod 보안 | PSA `restricted`(payments, orders), `privileged`(monitoring) |
| 관측 접근 | Hubble UI/Relay, Grafana, Prometheus 외부 미노출, port-forward 또는 내부 Ingress+SSO **[질문]** |

## 4. 변경 관리 (N4)

1. 정책 repo `infra-netpol/` → PR, 보호 브랜치, 승인 1명(작성자 제외).
2. CI: `kubeconform` + Cilium CRD 스키마 검증, 금지 패턴 검사(`fromEntities: all`/`world` 허용 시 실패).
3. 병합 → Argo CD 자동 동기화.
4. **긴급 변경**: ① Argo CD 앱 auto-sync 해제(`argocd app set <app> --sync-policy none`) ② breakglass 바인딩 후 `kubectl apply` ③ 인시던트 티켓 기록 ④ 24시간 내 동일 내용 PR 병합 → auto-sync 재활성 ⑤ 사후 검토.
5. 탐지: 알림 `ArgoAppOutOfSync > 1h`(warning), `> 24h` 또는 auto-sync 해제 > 24h(critical), breakglass RoleBinding 존재 알림.

## 5. 도입 순서와 롤백

| 단계 | 작업 | 롤백 |
|---|---|---|
| 0 | Cilium 설치, `cilium status`, `cilium connectivity test` | 노드 재구성(신규 클러스터) |
| 1 | 정책을 **audit 모드**(`policyAuditMode=true`)로 적용, 3–7일 Hubble `verdict=AUDIT` 흐름으로 누락 확인 | 정책 삭제(git revert) |
| 2 | 네임스페이스 단위 enforce(orders → payments 순) | git revert 또는 긴급 절차 |
| 3 | 업그레이드: 마이너 1단계씩, `cilium-preflight`, DaemonSet `maxUnavailable=1` | `helm rollback cilium <rev>` |

## 6. 가용성·장애 경로

| 장애 | 영향 | 대응 |
|---|---|---|
| cilium-agent 재시작 | 기존 eBPF 데이터패스 유지, 신규 파드 네트워킹 지연 **[확인필요]** | `CiliumAgentNotReady` 알림, DaemonSet 자가복구 |
| 정책 오류(DNS/지표 포트 차단) | 앱 장애 | audit 단계, `hubble_drop_total{reason="Policy denied"}` 급증 알림, git revert |
| Prometheus 1개/노드 장애 | 2레플리카로 수집 지속 | anti-affinity, PVC는 노드 독립 스토리지 **[질문: StorageClass]** |
| Hubble Relay 장애 | 흐름 조회만 불가, 데이터패스 영향 없음 | 재시작 |
| Hubble 이력 한계 | 노드별 메모리 링버퍼(기본 4095)로 과거 흐름 손실 | 집계는 Prometheus 15일, 원본 흐름 장기 보관 필요 시 Hubble exporter → 로그 저장소 **[질문]** |

용량 추정 **[가정]**: 활성 시계열 ~15만, 30s 스크레이프 → 약 0.7GB/일, 15일 ≈ 10GB. PVC 50Gi로 여유 확보.

## 7. 요구사항 추적

| 요구 | 설계 위치 | 검증 방법 |
|---|---|---|
| N1 | §2 | 테스트 파드로 orders→payments:8443 성공, 기타 포트/역방향 차단, DNS 성공, Prometheus 스크레이프 `up=1` |
| N2 | §1, §6 | `hubble observe -n payments --verdict DROPPED/FORWARDED`, Grafana 정책 drop 대시보드 |
| N3 | §1 | `prometheus_tsdb_retention_limit_seconds` = 15d, 15일 후 최오래 샘플 조회 |
| N4 | §3, §4 | PR 없는 변경 시 OutOfSync 알림 발생 테스트, 긴급 절차 모의훈련 |

## 8. 질문

1. 앱 지표 포트와 외부(클러스터 밖) 호출 필요 여부.
2. Prometheus PV용 StorageClass(노드 로컬 vs 공유 스토리지).
3. 차단 흐름 원본을 며칠 보관해야 하는지(N2 보관 기간).
4. 알림 수신처, 관측 UI 접근 방식(SSO 여부).
5. payments 트래픽 노드 간 암호화(WireGuard) 필요 여부(컴플라이언스).
