# 설계: Cilium 네임스페이스 간 네트워크 정책 + 모니터링 (plan, 초안)

상태: 초안. 승인 아님. 테스트는 실행하지 않았고, 아래 검증 항목은 모두 구현 단계에서 확인한다.
근거 표기: [D]=requirements.md 기재(DOCUMENTED), [I]=추론(INFERRED), [U]=미확인(UNKNOWN), [A]=가정.

## 1. 범위와 경계
- 포함: CNI(Cilium) 설치, `payments`/`orders` 기본 차단 정책, Hubble 흐름 조회, 지표 수집 15일 보관, 정책 GitOps와 긴급 변경 절차.
- 제외: L7 정책, 암호화(WireGuard/IPsec), 멀티클러스터, 로그 수집, etcd 백업 체계 자체(의존성으로만 명시).
- 현행(status quo): CNI 미설치 [D] → 파드 네트워크가 없어 클러스터가 동작하지 않는다. "현행 유지"는 선택지가 아니다.

## 2. 대안 비교
| 항목 | A. 최소안(채택): Cilium + 표준 `NetworkPolicy` 중심 + Hubble + kube-prometheus-stack | B. Calico + Prometheus |
|---|---|---|
| N1 | 충족 | 충족 |
| N2 흐름 조회 | Hubble 내장 | 별도 도구 필요(Calico OSS 흐름 로그 제한) [I] |
| 운영 부담(2명) | 구성요소 적음 | 흐름 가시성 추가 구성 필요 |
| 목표 적합성 | 사용자가 Cilium 지정 | 목표와 불일치 |

결정: A. kube-proxy는 유지(kubeProxyReplacement 미사용)해 변경 면적을 줄인다 [A]. 노드/엔티티 규칙이 필요한 곳만 `CiliumNetworkPolicy`/`CiliumClusterwideNetworkPolicy` 사용.

## 3. 구성요소와 버전
| 구성요소 | 버전(고정) | 배포 | 비고 |
|---|---|---|---|
| Kubernetes | 1.31 [D] | 기존 | Ubuntu 24.04 [D] |
| Cilium + Hubble Relay/UI | 1.18.x 최신 패치 [A] | Helm, `kube-system` | K8s 1.31 호환은 Cilium 호환표로 확인 필요 [U] |
| kube-prometheus-stack | 구현 시점 최신 안정 메이저로 고정 [A] | Helm, `monitoring` | Prometheus, Alertmanager, Grafana, node-exporter, kube-state-metrics |
| Argo CD | 구현 시점 최신 안정 버전 고정 [A] | Helm, `argocd` | 정책 GitOps |
| 내부 레지스트리/Helm 미러 | 기존 여부 [U] | - | 인터넷 비노출 [D] → 이미지·차트 사전 반입 필수 [I] |
| StorageClass | [U] | - | Prometheus PV용 |

## 4. 네트워크 보안 정책 (N1)
| 정책 | 대상 | 규칙 |
|---|---|---|
| P0 default-deny | `payments`, `orders` | ingress/egress 전부 차단 |
| P1 DNS | 두 네임스페이스 egress | `kube-system` `k8s-app=kube-dns` UDP/TCP 53 |
| P2 orders→payments | `payments` ingress + `orders` egress | `orders` 전체 파드 → `payments` TCP 8443만 |
| P3 지표 수집 | 두 네임스페이스 ingress | `monitoring`의 Prometheus 파드 → 앱 metrics 포트(포트 [U]) |
| P4 monitoring | `monitoring` egress | 앱 metrics 포트, `kube-apiserver`/`host`/`remote-node` 엔티티(node-exporter, kubelet/cAdvisor) — CNP 사용 |
- 앱의 kube-apiserver·외부(DB 등) egress 필요 여부 [U]. 미확인 상태로 차단하면 장애 → 질문 Q2.
- `monitoring`은 이번 범위에서 default-deny ingress만 적용, egress는 P4로 제한 [A].
- 도입 순서: 정책 감사 모드(`policyAuditMode`)로 배포 → Hubble에서 `AUDIT` 판정 흐름 확인 → enforce 전환.

## 5. 관측 (N2, N3)
- N2: Hubble Relay(2 replica)+UI, `hubble observe --verdict DROPPED|FORWARDED`. Hubble 메트릭(`drop`, `flow`, `policy`)을 Prometheus로 수집해 15일 집계 조회 [I]. 원시 흐름은 노드별 메모리 링버퍼(기본 4095건 [I])라 단기만 조회 가능 → 장기 원시 흐름 필요 여부 Q3.
- N3: node-exporter(노드), kubelet/cAdvisor(파드), `--storage.tsdb.retention.time=15d` + `retention.size` 상한.
- 용량 추정: 9노드 기준 레플리카당 약 50GiB PV [I, 실측 전].
- Grafana 대시보드는 Git에 코드로 저장.

## 6. 변경 관리 (N4)
- 정책·Helm values는 Git 저장소, PR 승인 1인 필수(2인 체계상 작성자≠승인자).
- CI: `kubeconform` 스키마 검증 + `kubectl diff`(서버 측, 읽기 전용 권한) 결과를 PR에 첨부.
- Argo CD: 자동 sync 사용, selfHeal 끔 → 긴급 수동 변경이 `OutOfSync`로 드러남.
- 긴급 변경: break-glass 계정으로 직접 적용 → 이슈 생성 → 24시간 내 Git PR 반영 → 사후 검토. `OutOfSync`가 24시간 지속되면 Alertmanager 경보.

## 7. 최소 권한
| 주체 | 권한 |
|---|---|
| Argo CD AppProject | 대상 네임스페이스 3개 + `kube-system`(Cilium), 허용 kind 목록 제한 |
| 운영자 일상 계정 | 읽기 전용 + Argo CD sync |
| break-glass | `networkpolicies`, `ciliumnetworkpolicies` 쓰기, 사용 시 감사 로그·경보 |
| CI | `kubectl diff`용 get/list만 |
| Hubble UI/Grafana | 내부망만, 인증(사내 SSO 여부 [U]), Grafana 기본 Viewer |

## 8. 가용성과 장애 허용
| 장애 | 영향 | 대응 |
|---|---|---|
| cilium-agent 1개 중단 | 기존 eBPF 데이터패스 유지, 해당 노드 신규 파드 네트워크 불가 [I] | DaemonSet 재시작, 경보 |
| cilium-operator | 2 replica | PDB |
| Prometheus | 2 replica(HA 페어), 노드 분산 | 단일 손실 시 지표 공백 없음 |
| Alertmanager | 2 replica | - |
| 모니터링 전체 중단 | 데이터 플레인 무영향 | 정책은 fail-closed 유지 |

## 9. 롤백
- 정책: Git revert → Argo CD sync. 긴급 시 P0 삭제 대신 해당 엔드포인트 감사 모드로 전환.
- Cilium/스택 업그레이드: `helm rollback`, 이전 values는 Git에 보존. Cilium 마이너 업그레이드는 한 단계씩 + pre-flight 체크.

## 10. 데이터 보호와 복구
| 데이터 | 원본/백업 | 복구 |
|---|---|---|
| 정책, values, 대시보드 | Git(원본) | 재동기화 |
| Prometheus TSDB | 2 replica 중복; 손실 허용 여부 Q4 | 스냅샷 API로 주 1회 백업 [A] |
| 클러스터 상태 | etcd 백업(범위 외 의존성) [U] | - |
- 복구 리허설: 빈 클러스터에 Git만으로 정책 재적용하는 절차를 구현 단계에서 1회 수행.

## 11. 수용 기준 (구현 시 검증)
| ID | 기준 |
|---|---|
| N1 | `orders`→`payments`:8443 성공, 다른 포트·역방향·`payments`→`orders` 실패, 양쪽 DNS 조회 성공, Prometheus 타깃 `up=1` |
| N2 | 위 시험 흐름이 Hubble에서 FORWARDED/DROPPED로 조회됨 |
| N3 | 노드·파드 CPU/메모리/네트워크 쿼리 결과 존재, 15일 경과분 삭제 확인 |
| N4 | 리뷰 없는 PR 병합 불가, 수동 변경 시 OutOfSync 경보 발생 |

## 12. 비용·운영 트레이드오프
- 추가 비용: 하드웨어 없음 가정 [A], PV 약 100GiB(2 replica) [I].
- 리소스: cilium-agent 노드당 수백 MiB, Prometheus 수 GiB 메모리 [I, 실측 필요].
- 2인 운영: GitOps·경보 자동화로 수작업 축소, 대신 Argo CD 운영 부담 1개 추가.

## 13. 사용자 질문
- Q1: 내부 레지스트리/Helm 미러와 StorageClass가 있는가?
- Q2: 앱이 클러스터 외부(DB 등)나 kube-apiserver로 나가야 하는가? metrics 포트는?
- Q3: N2 "조회"는 실시간만인가, 과거 원시 흐름 보관(기간)이 필요한가?
- Q4: 지표 손실 허용 범위와 백업 필요 여부는?
- Q5: 사내 SSO, 기존 GitOps 도구, Cilium 버전 표준이 있는가?
