# Cilium 네임스페이스 보안 정책 및 모니터링 설계 (plan, kubernetes 프로필)

## 1. 범위와 가정
| ID | 내용 | 상태 |
|---|---|---|
| A1 | Cilium 1.17.x(최신 패치), Helm 설치. K8s 1.31 지원 여부는 공식 호환성 표로 확인 필요 | 가정 |
| A2 | 컨트롤 플레인 3대 앞에 API 서버 VIP(예: kube-vip/HAProxy)가 있다 | 가정·질문 Q1 |
| A3 | Prometheus용 CSI StorageClass(복제형, 노드 장애 시 재부착 가능)가 있다 | 가정·질문 Q2 |
| A4 | 같은 네임스페이스 내부 트래픽은 허용한다 | 가정·질문 Q3 |
| A5 | 애플리케이션 파드의 클러스터 외부 egress는 차단한다 | 가정·질문 Q4 |
| A6 | 스테이징 클러스터가 없으면 Audit 모드로 운영 클러스터에서 사전 검증한다 | 가정·질문 Q5 |

## 2. 구성 요소
| 구성 요소 | 네임스페이스 | 설정 |
|---|---|---|
| Cilium agent/operator | kube-system | `kubeProxyReplacement=true`, `k8sServiceHost=<API VIP>`, operator 2 replicas, 노드 분산 |
| Hubble relay + UI | kube-system | `hubble.tls.auto` (certgen), relay 2 replicas, UI는 ClusterIP 전용 (port-forward 접근) |
| Hubble metrics | kube-system | `dns, drop, tcp, flow, policy:sourceContext=namespace;destinationContext=namespace` (파드 단위 라벨 금지, 카디널리티 제한) |
| kube-prometheus-stack | monitoring | Prometheus 2 replicas, `retention=15d`, `retentionSize=40GB`, PVC 50Gi(각), Alertmanager 3, Grafana 1, node-exporter, kube-state-metrics |
| Argo CD | argocd (신규) | 정책·Helm values 동기화, `automated: prune+selfHeal` |

## 3. 네트워크 정책 (N1)
`payments`, `orders` 각각에 CiliumNetworkPolicy를 둔다. 인그레스/이그레스 규칙이 하나라도 선택된 엔드포인트는 해당 방향이 기본 차단된다.

| 정책 | 대상 | 허용 |
|---|---|---|
| `default-baseline` (두 네임스페이스) | `endpointSelector: {}` | ingress: 같은 네임스페이스 파드, `monitoring`의 `app.kubernetes.io/name=prometheus` → 이름 있는 포트 `metrics`(TCP) / egress: 같은 네임스페이스, `kube-system`의 `k8s-app=kube-dns` UDP/TCP 53 |
| `payments-allow-orders` | payments 서비스 파드 | ingress: `k8s:io.kubernetes.pod.namespace=orders` → TCP 8443만 |
| `orders-egress-payments` | orders 클라이언트 파드 | egress: payments 파드 TCP 8443 |
| `monitoring-egress` | monitoring 전체 | egress: 모든 파드의 `metrics` 포트, `host`/`remote-node` 엔티티 TCP 10250·9100·9962·9965(Cilium/Hubble), `kube-apiserver` 엔티티, DNS |

- kubelet 프로브는 Cilium 기본값(host → 로컬 파드 허용)으로 유지한다.
- L7(DNS 프록시) 규칙은 쓰지 않는다: N2가 L3/L4만 요구하고, 프록시 장애 경로를 없앤다.
- 외부 진입 경로(Ingress 컨트롤러 등)는 Q6 답변 후 `fromEndpoints` 규칙을 추가한다. 추가 전 적용하면 사용자 트래픽이 차단된다.

## 4. 흐름 조회 (N2)
| 용도 | 수단 | 보관 |
|---|---|---|
| 실시간·최근 흐름 (허용/차단, L3/L4) | `hubble observe --namespace payments --verdict DROPPED`, Hubble UI | 노드별 링버퍼(`hubble.eventBufferCapacity=65535`) |
| 추이·감사 집계 | Hubble `drop`/`flow`/`policy` 지표 (src/dst 네임스페이스, verdict, 포트) | Prometheus 15일 |
| 개별 흐름 장기 보관 | Hubble exporter → 로그 파이프라인 | Q7 답변 후 결정 (기본 미포함) |

## 5. 지표 (N3)
- node-exporter(노드 CPU/메모리/네트워크), kubelet cAdvisor(파드), Cilium/Hubble 지표를 30초 간격 수집.
- 용량 산정(가정): 약 10만 시리즈 × 2,880 샘플/일 × 15일 × 1.5B ≈ 7GB → PVC 50Gi, `retentionSize` 40GB로 디스크 고갈 방지.
- Prometheus 2 replicas가 각각 전체 수집(HA 쌍). TSDB 백업은 하지 않는다: 한 replica 유실 시 다른 replica가 15일 데이터를 보유.
- 대시보드는 JSON으로 Git에 둔다(Grafana 상태 백업 불필요).

## 6. 변경 관리 (N4)
| 경로 | 절차 |
|---|---|
| 일반 | Git PR → CI(`kubeconform` + Cilium CRD 스키마 검증, `kubectl apply --dry-run=server`) → 2명 중 다른 1명 승인 → main 병합 → Argo CD 동기화 |
| 긴급 | ① Argo CD 앱 `policies`의 자동 동기화 일시 해제 ② break-glass 그룹으로 `kubectl apply` ③ 티켓 기록 ④ 24시간 안에 같은 변경을 PR로 반영 ⑤ 자동 동기화 재개 ⑥ 사후 검토 |
| 감시 | API 감사 로그에 `ciliumnetworkpolicies` 변경 기록, Argo CD `OutOfSync` 또는 자동 동기화 해제가 1시간 넘으면 경고, 20시간 넘으면 재경고 |

## 7. 보안
- RBAC: `cilium.io` 정책 쓰기는 Argo CD SA와 `breakglass` 그룹(운영자 2명)만. 개발자는 읽기 전용.
- Pod Security Admission: `payments`/`orders` = `restricted`, `monitoring` = `privileged`(node-exporter hostNetwork/hostPID), `argocd` = `restricted`.
- Hubble relay mTLS, Hubble UI·Grafana·Argo CD는 외부 노출하지 않고 내부 인증 뒤에 둔다. 이미지는 공식 레지스트리 digest 고정.

## 8. 가용성과 장애
| 장애 | 영향 | 대응 |
|---|---|---|
| Cilium agent 재시작 | 기존 BPF 데이터패스 유지, 신규 파드 지연 | DaemonSet 롤링, `CiliumAgentDown` 경고 |
| operator 1대 장애 | 없음(2 replicas) | PDB `minAvailable=1` |
| 정책 오류로 정상 트래픽 차단 | 서비스 중단 | 신규 정책은 `policyAuditMode`로 1주 관찰 후 강제, Git revert로 복구 |
| 워커 노드 장애 | Prometheus 1개 재스케줄 | podAntiAffinity, PDB `maxUnavailable=1` |
| 경고 | `cilium_policy_change_total{outcome="fail"}`, Hubble drop 급증, Prometheus 디스크 80% | Alertmanager → 사내 채널(Q8) |

## 9. 롤아웃과 롤백
1. Cilium 설치(kube-proxy 없이) → `cilium status`, `cilium connectivity test`.
2. 모니터링·Argo CD 설치.
3. 정책을 Audit 모드로 적용 → Hubble에서 `AUDIT` 판정 흐름 1주 검토.
4. 강제 모드 전환(네임스페이스 단위, orders → payments 순).
- 업그레이드: 한 번에 마이너 1단계, `cilium-preflight` 실행, 노드 drain 순서는 워커 1대씩. 실패 시 `helm rollback`(Cilium 공식 다운그레이드 절차 준수). 정책 롤백은 Git revert.

## 10. 사용자 질문
- Q1 API 서버 VIP가 있는가?
- Q2 사용할 StorageClass와 백엔드는?
- Q3 같은 네임스페이스 내부 트래픽을 허용해도 되는가?
- Q4 애플리케이션의 외부(사내 DB·외부 API) egress 대상은?
- Q5 스테이징 클러스터가 있는가?
- Q6 사용자 트래픽 진입 경로(Ingress/LoadBalancer)는?
- Q7 개별 흐름 기록을 얼마나 보관해야 하는가(감사 요구)?
- Q8 경고 수신 채널은?
- Q9 payments 트래픽에 노드 간 암호화(WireGuard)가 필요한가?
