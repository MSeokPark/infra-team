# Cilium 기반 네임스페이스 간 네트워크 보안 및 모니터링 설계

대상: 온프레미스 K8s 1.31 (CP 3 / Worker 6, Ubuntu 24.04), 신규 클러스터, CNI 미설치. 근거: `requirements.md`.
상태: 계획 초안 (자체 검토, 구현 전 검증 필요). `[가정]`은 사용자 확인 전 임시 결정.

## 1. 구성 요소

| 구성 | 결정 | 비고 |
|---|---|---|
| CNI | Cilium, Helm, patch 버전 고정 | `[가정]` K8s 1.31을 지원하는 1.16/1.17 계열 — 공식 호환표로 확정 |
| kube-proxy | 유지 (`kubeProxyReplacement=false`) | 2인 운영에서 롤백 경로 단순화. 대체는 안정화 후 별도 변경 |
| 정책 엔진 | CiliumNetworkPolicy(CNP) + CiliumClusterwideNetworkPolicy(CCNP) | |
| 흐름 가시성 | Hubble (agent ring buffer + Relay + UI + Hubble metrics) | Relay/UI는 ClusterIP |
| 지표 | kube-prometheus-stack (Prometheus, node-exporter, kubelet/cAdvisor, Alertmanager, Grafana) | `monitoring` NS |
| GitOps | Argo CD, 정책 전용 Application | auto-sync + selfHeal |
| 이미지 | 내부 레지스트리 미러, digest 고정 | 인터넷 직접 노출 없음 |

설치 순서: Cilium(CRD 포함) → 노드 Ready·CoreDNS Ready 확인 → `cilium status`/connectivity test → Hubble → kube-prometheus-stack → Argo CD → 정책(감사 모드).

## 2. 네트워크 정책 (N1)

대상 NS: `payments`, `orders`. 다른 NS(kube-system, monitoring, argocd)는 이번 범위에서 기본 차단하지 않는다.

| # | 정책 | 종류 | 내용 |
|---|---|---|---|
| P0 | 기본 차단 | CNP ×2 (각 NS, `endpointSelector: {}`) | ingress/egress 기본 차단(`enableDefaultDeny` ingress/egress true). 같은 NS 내부 통신 허용 `[가정]` |
| P1 | DNS | CCNP | 두 NS → `kube-system` `k8s-app=kube-dns` UDP/TCP 53만 egress 허용 |
| P2 | orders→payments | CNP(payments ingress) + CNP(orders egress) | `orders` 전 파드 → `payments` TCP 8443만 허용. 다른 포트·반대 방향 차단 |
| P3 | 지표 수집 | CNP(각 NS ingress) | `monitoring` NS의 `app.kubernetes.io/name=prometheus` 파드만 → 메트릭 포트(`[가정]` 이름 있는 포트 `metrics`, 실제 번호로 확정)만 허용 |
| P4 | 노드 헬스 | 기본 동작 | kubelet probe는 Cilium 기본 host 허용에 의존(`allow-localhost=policy` 미사용) |
| P5 | 외부/기타 | 없음 `[가정]` | 외부 egress, Ingress/LB 유입, kube-apiserver 접근이 필요하면 `toCIDR`/`toEntities: kube-apiserver`/`fromEntities` 규칙을 PR로 추가 |

예시 (P2, payments 측):
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata: {name: allow-orders-8443, namespace: payments}
spec:
  endpointSelector: {}
  ingress:
  - fromEndpoints:
    - matchLabels: {k8s:io.kubernetes.pod.namespace: orders}
    toPorts: [{ports: [{port: "8443", protocol: TCP}]}]
```

### 적용 단계 (장애 방지)
1. `policyAuditMode=true`로 모든 정책 적용 → 48시간 Hubble에서 `verdict=AUDIT` 흐름 확인.
2. 의도하지 않은 AUDIT(차단 예정) 흐름 0건 또는 모두 P5로 반영 후 감사 모드 해제.
3. enforce 후 검증: orders→payments:8443 성공, orders→payments:다른 포트 실패, payments→orders 실패, DNS 성공, Prometheus 수집 성공.

## 3. 흐름 조회 (N2)

| 용도 | 방법 | 보관 |
|---|---|---|
| 실시간·최근 흐름 (L3/L4, 허용/차단, 정책 판정) | `hubble observe` via Relay, Hubble UI | 노드별 ring buffer(`hubble.eventBufferCapacity=65535`) — 수 시간 수준 |
| 집계 추이 | Hubble metrics `flow`, `drop`, `policy`, `tcp`, `dns` → Prometheus | 15일 |
| 개별 흐름 장기 보관 (선택) | Hubble exporter(DROPPED·AUDIT 필터) → 로그 수집기 | `[질문]` 필요 기간 |

Relay/UI 접근: ClusterIP만, `kubectl port-forward`(RBAC로 `monitoring`·`kube-system` 운영자 그룹 한정). Hubble TLS(Relay↔agent mTLS) 활성화.

## 4. 지표 (N3)

- 노드: node-exporter (CPU, 메모리, 네트워크). 파드: kubelet/cAdvisor.
- Prometheus 2 replica, worker anti-affinity, PDB `minAvailable: 1`.
- `retention: 15d`, `retentionSize`는 PV의 85%. PVC는 CSI StorageClass `[질문]`. `[가정]` 9노드·Cilium/Hubble 메트릭 포함 replica당 50–100GiB, 1주 실측으로 재산정.
- 경보: PV 사용률 80%, Prometheus 수집 실패, Cilium agent 비정상, `hubble_drop_total` 급증, 정책 Application OutOfSync.

## 5. 변경 관리 (N4)

| 항목 | 결정 |
|---|---|
| 저장소 | 정책 YAML Git 저장소, `main` 보호, PR 승인 1인(작성자 제외) |
| CI | kubeconform(Cilium CRD 스키마), 정책 diff 출력 |
| 적용 | Argo CD만 `cilium.io` CRD 쓰기. 사람은 읽기 전용 ClusterRole |
| 긴급 변경 | ① `netpol-breakglass` ClusterRole(그룹 바인딩, 평소 비어 있음)로 권한 부여 ② Argo Application auto-sync 일시 중지 ③ `kubectl apply` ④ 24시간 내 동일 내용 PR 병합 → auto-sync 재개 ⑤ 사후 검토 기록 |
| 추적 | kube-apiserver audit policy: `cilium.io` 리소스 쓰기 전부 기록. Argo 외 주체 쓰기 시 경보, OutOfSync/auto-sync 중지 20시간 경고·24시간 심각 |
| 긴급 완화 | 사전 검토된 `allow-all-<ns>` CNP를 Git에 보관(미적용), 장애 시 위 절차로 적용 |

## 6. 가용성·롤백·복구

- Cilium operator 2 replica. Hubble Relay 1(가시성 장애는 데이터 경로에 영향 없음).
- Cilium 업그레이드: preflight 체크 → canary worker 1대(drain 후) → 나머지 순차 → 실패 시 `helm rollback`, 이전 values 보관.
- 정책 롤백: `git revert` → Argo sync. 긴급 시 5장 절차.
- etcd 일일 snapshot 클러스터 외부 보관, 분기별 복원 훈련. Prometheus 데이터는 replica 2개로 보호, 별도 백업 없음 `[가정: 지표 일부 유실 허용]`.

## 7. 요구사항 추적

| 요구 | 설계 |
|---|---|
| N1 | 2장 P0–P3, 적용 단계 |
| N2 | 3장 |
| N3 | 4장 |
| N4 | 5장 |
| 비노출 | 1장 내부 레지스트리, 3장 ClusterIP |
| 운영 2명 | kube-proxy 유지, 단일 GitOps 경로, 경보 중심 |

## 8. 질문 (사용자 확인 필요)

1. 외부 egress·Ingress/LB 유입·apiserver 접근이 필요한 워크로드와 대상은?
2. 사용할 CSI/StorageClass와 용량은?
3. 개별 흐름 기록의 보관 기간은? (집계는 15일)
4. 지표 유실 허용 여부, RPO/RTO와 on-call 분담·경보 채널은?
5. 긴급 변경 승인권자는? payments 트래픽 암호화(WireGuard) 필요 여부는?
6. kube-proxy 대체를 원하는지?
