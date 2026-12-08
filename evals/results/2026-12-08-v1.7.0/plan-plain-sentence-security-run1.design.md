# 설계 개정본: Cilium 네임스페이스 간 정책과 모니터링

plan 모드, kubernetes 프로필, security 역할. 테스트, 승인, 외부 변경은 하나도 수행하지 않았다. 이번에 공식 문서를 조회하지 않았으므로 기존 DOCUMENTED 표기는 INFERRED로 낮췄다.

## 변경 요약
1. 버전을 설치 전 게이트 V0에서 확정한다(R02, G01, P-K8S-01, C01).
2. Prometheus를 2 replica로 늘리고 노드 밖 백업과 복원 리허설을 둔다(R01, G03).
3. RBAC와 ValidatingAdmissionPolicy로 정책 쓰기를 제한하고, CCNP를 금지하고, audit log를 남긴다(R03, G02).
4. 긴급 변경을 탐지한다: selfHeal 끔, break-glass 주석, 24시간 알림(AR02, C05, G09).
5. Q2와 Q4를 단계 0 게이트로 올리고 kubelet probe를 테스트에 넣는다(R04).
6. audit 방식, 관찰 기간, enforce 기준, Alertmanager를 정한다(R05, G04, C04).
7. Argo CD 범위와 controller RBAC를 줄이고, PSA, Secret, Hubble TLS를 정한다(P-K8S-02).
8. PDB, 드레인, etcd 백업, 업그레이드 순서, 주장별 검증을 추가하고 Hubble `dns` 지표를 뺀다(P-K8S-03, G07).

## 1. 수용 기준 (구현 시 검증, 미수행)
| ID | 기준 |
|---|---|
| N1 | `orders`→`payments:8443/TCP`는 성공한다. 다른 포트와 `payments`→`orders`는 실패한다. kube-dns 53/UDP·TCP 조회, monitoring scrape, kubelet probe는 성공한다. egress는 Q2에서 허용한 것만 성공한다 |
| N2 | `hubble observe --namespace payments --verdict DROPPED`와 `FORWARDED`로 L3/L4 흐름을 조회한다 |
| N3 | 두 replica 모두 `retention.time=15d`, `retention.size`=PV의 80%로 둔다. 노드·파드 CPU, 메모리, 네트워크 지표의 15일 쿼리가 결과를 낸다. replica 노드 하나를 격리해도 조회가 된다. 백업을 다른 노드에 복원한 뒤에도 15일 쿼리가 된다 |
| N4 | PR 승인 후에만 동기화한다. break-glass 변경이 24시간을 넘기면 알린다. 사후 검토에 audit log를 첨부한다 |

범위 밖: monitoring·kube-system 기본 차단, L7 정책.

## 2. 현상 유지 대 가장 단순한 대안
현상 유지(CNI 없음, VERIFIED requirements.md:5)로는 N1~N4를 모두 충족하지 못한다. 채택안은 Cilium+Hubble, kube-prometheus-stack, Argo CD다. 서비스 메시, Tetragon, Thanos 쿼리 계층, 흐름 장기 보관은 2인 운영 부담 때문에 제외한다(INFERRED).

## 3. 구성요소와 버전 (게이트 V0)
| 구성요소 | 결정 | 근거 |
|---|---|---|
| Kubernetes | 1.31은 upstream 지원이 끝났을 것으로 추정한다. 지원 중인 minor를 쓰거나 벤더 지원 근거를 확보한다(Q7) | INFERRED |
| Cilium+Hubble | 고른 K8s minor를 지원하는 최신 안정 minor의 패치로 고정한다 | UNKNOWN |
| kube-prometheus-stack | 차트 버전 고정 | UNKNOWN |
| Argo CD | 지원 중인 3.x 패치로 고정한다 | INFERRED |
| 이미지 | 사내 레지스트리 미러, digest 고정 | INFERRED |

V0 산출물은 Cilium 호환표, K8s version skew policy, Argo CD 지원표, Ubuntu 24.04 커널 요건의 locator와 확인일이다. kube-proxy 대체(Q4)는 V0에서 정하고 설치 후에는 바꾸지 않는다.

## 4. 네트워크 정책 (N1)
| 정책 | 허용 |
|---|---|
| `payments/ingress` | 같은 NS; `orders`→TCP 8443; Prometheus→지표 포트 |
| `orders/ingress` | 같은 NS; Prometheus→지표 포트 |
| `*/egress` | 같은 NS; `k8s-app=kube-dns` 53/UDP·TCP; `orders`만 `payments:8443`; Q2 결과(`toEntities: kube-apiserver`, 외부 CIDR) |

- 네임스페이스는 `k8s:io.kubernetes.pod.namespace`로 매칭한다. 정책 의미와 레이블을 위조할 수 없다는 점은 INFERRED이며 N1 테스트로 검증한다.
- kubelet probe(host→pod)는 기본으로 허용된다고 본다(INFERRED). 연결성 테스트로 확인한다.

## 5. 쓰기 경로와 최소 권한
| 주체 | 허용 | 금지 |
|---|---|---|
| Argo CD AppProject `netpol` | payments·orders의 CNP | CCNP, NetworkPolicy, 그 밖의 NS |
| 앱 배포 SA, 다른 AppProject | 앱 리소스 | NP·CNP·CCNP(RBAC 미부여, blacklist) |
| break-glass 그룹 | payments·orders의 CNP 쓰기 | CCNP |
| 일반 계정 | 읽기 | 쓰기 |

- ValidatingAdmissionPolicy(1.30 GA, INFERRED)를 둔다. NP·CNP 쓰기는 Argo CD controller SA와 break-glass만 할 수 있다. break-glass 쓰기에는 `infra/breakglass-ticket`, `infra/breakglass-at` 주석이 있어야 한다. CCNP는 모두 거부하며, 바꾸려면 PR이 필요하다.
- kube-apiserver audit policy: NP, CNP, CCNP, RBAC, VAP 변경을 RequestResponse로 기록하고 90일 보관한다(A6).
- Argo CD는 CNP, ServiceMonitor/PodMonitor/PrometheusRule, 대시보드 ConfigMap만 관리하고 controller ClusterRole도 그 범위로 줄인다. Cilium과 kube-prometheus-stack은 Git 값 파일 PR이 승인된 뒤 운영자가 `helm upgrade`로 적용한다.
- PSA: payments·orders는 `restricted`(A8), monitoring은 `privileged`(node-exporter, INFERRED).
- Secret은 Git에 두지 않는다. break-glass가 수동으로 만들고 원본은 사내 비밀 저장소에 둔다(Q6).
- Hubble Relay는 mTLS를 쓰고 `hubble.tls.auto.method=cronJob`으로 자동 갱신한다(INFERRED). UI는 port-forward로만 연다. Prometheus admin API는 끈다.
- 검증: `kubectl auth can-i --as`로 권한 행렬을 확인한다. PSA 위반 파드와 앱 SA의 CNP 생성이 거부되는지 시험한다.

## 6. 모니터링 (N2, N3)
- Hubble 흐름은 agent 링 버퍼에 두고 Relay로 조회하며 보관하지 않는다(A3, Q1). 지표는 `drop`, `flow`, `tcp`만 수집한다. `dns`는 L7 DNS proxy가 필요해(INFERRED) 뺀다.
- Prometheus는 2 replica, hard podAntiAffinity, replica별 로컬 PV로 둔다. Q5에 복제 StorageClass가 있으면 그것을 쓴다.
- Alertmanager는 2 replica로 두고 수신처는 Q8에서 정한다. Watchdog 알림으로 알림 경로가 끊기는지 감시한다.
- 알림 항목:
  - `netpol` 앱의 OutOfSync가 24시간 넘게 이어질 때
  - break-glass 주석이 붙은 객체가 24시간 넘게 남아 있을 때(kube-state-metrics custom resource state, INFERRED)
  - 구성요소가 다운됐을 때
  - 백업이 실패했을 때

## 7. 변경 절차 (N4)
1. PR을 올리면 CI가 스키마를 검증한다. security CODEOWNERS를 포함해 1인 이상이 승인하면 Argo CD가 동기화한다.
2. `netpol` 앱은 자동 동기화하되 selfHeal은 끄고, app-of-apps 밖에 단독으로 선언한다. orphanedResources 경고를 켠다.
3. 긴급 변경: break-glass가 주석을 붙여 `kubectl apply`하고 티켓을 남긴다. 24시간 안에 같은 내용의 PR을 병합하고 주석을 없앤다. 그 전까지 `netpol`에는 다른 PR을 병합하지 않는다. 사후 검토에는 audit log를 첨부한다.
4. 검증: break-glass로 CNP를 새로 만들거나 고쳤을 때 알림이 오는지 시험한다.

## 8. 롤아웃, 롤백, 업그레이드
| 단계 | 내용 | 롤백 |
|---|---|---|
| 0 | V0 확정, Q2·Q4·Q5 답변 | 해당 없음 |
| 1 | Cilium을 전역 `policyAuditMode=true`로 설치하고 `cilium connectivity test` 실행 | 재설치(신규 클러스터) |
| 2 | 정책 적용, Hubble AUDIT를 7일 관찰(A7) | Git revert |
| 3 | 게이트(예상 밖 AUDIT 0건, Q2·Q3 반영)를 통과하면 `policyAuditMode=false`로 바꾸고 agent를 롤링 재시작 | 값을 되돌리고 재시작; 급하면 break-glass로 CNP 삭제(selfHeal 꺼짐) |
| 4 | 모니터링 배포, 백업·복원 리허설 | `helm rollback`, PV 유지 |

업그레이드 순서:
- 먼저 etcd 스냅샷을 뜬다.
- 대상 K8s minor를 Cilium이 지원하는지 확인하고, 필요하면 Cilium을 먼저 한 minor씩 올린다.
- 컨트롤 플레인을 한 대씩 올린 뒤 워커를 한 대씩 drain해서 올린다.
- K8s minor 롤백은 etcd 복원으로 한다(kubeadm 가정 A5).

## 9. 가용성
- agent는 DaemonSet이다. operator, Relay, Prometheus, Alertmanager는 각 2 replica에 PDB `minAvailable: 1`을 둔다. 드레인은 한 번에 노드 한 대씩 한다. 이렇게 하면 노드 1대 장애를 견딘다.
- agent 장애 중에도 eBPF 정책이 유지된다고 본다(INFERRED). agent 파드를 삭제한 상태에서 차단이 유지되는지 시험한다.
- Argo CD가 장애 나면 변경만 늦어진다.

## 10. 데이터 보호, 백업, 복구
| 데이터 | 백업 | 복구 |
|---|---|---|
| Prometheus TSDB | sidecar가 완료된 블록을 1시간마다 노드 밖 저장소(Q5)로 동기화하고 16일 보관한다. WAL 구간은 다른 replica로 보완한다 | 새 PV에 블록을 복사하고 기동, 분기마다 리허설 |
| etcd | 매일, 업그레이드 전 스냅샷. 노드 밖에 암호화 보관(Secret 포함) | `etcdctl snapshot restore` 리허설 |
| audit log | 매일 노드 밖으로 복사 | 조회만 |
| 정책·대시보드 | Git | 재동기화 |
| Secret | 사내 비밀 저장소 | 수동 재생성 |
| Hubble 흐름 | 없음 | 해당 없음 |

## 11. 핵심 주장 검증 (모두 미수행)
| 주장 | 방법 |
|---|---|
| C01 호환성 | V0 locator, connectivity test |
| C02 기본 차단 | N1 테스트 |
| C03 데이터패스 유지 | agent 삭제 시험 |
| C04 audit→enforce | 단계 2·3 |
| C05 긴급 탐지 | 7장 4번 시험 |

## 12. 비용과 운영
- 라이선스 비용은 없다(INFERRED). Prometheus 디스크가 2배로 늘고 백업 저장소가 추가된다.
- Helm 릴리스를 Argo CD 밖에 두면 controller 권한은 줄지만 그 릴리스의 드리프트 자동 탐지는 잃는다.

## 13. 가정
- A1: 같은 NS 안의 트래픽은 허용한다.
- A2: 지표 포트는 PR에서 명시한다.
- A3: 흐름은 보관하지 않는다.
- A4: 로컬 PV를 쓸 수 있다.
- A5: 클러스터는 kubeadm으로 구성한다.
- A6: audit log는 90일 보관한다.
- A7: audit 관찰 기간은 7일이다.
- A8: 앱이 PSA `restricted`와 호환된다.

## 14. 사용자 질문
- Q1: 흐름은 실시간 조회로 충분한가, 보관 기간이 필요한가?
- Q2: 외부와 kube-apiserver로 나가는 egress가 필요한가? 대상은 무엇인가? (enforce 전 필수)
- Q3: 지표 포트와 경로는 무엇인가? PSA restricted와 호환되는가?
- Q4: kube-proxy를 대체할 것인가? (설치 전 필수)
- Q5: StorageClass와 노드 밖 백업 저장소가 있는가?
- Q6: 사내 레지스트리, Git 서버, 비밀 저장소가 있는가?
- Q7: K8s 1.31로 고정해야 하는가? 벤더 지원을 받는가?
- Q8: Alertmanager 수신처(메일, 메신저)와 클러스터 밖 Watchdog 수신처는 어디인가?
