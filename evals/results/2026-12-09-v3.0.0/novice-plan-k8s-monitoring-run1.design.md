# k8s-monitoring 설계 (plan)

## 1. 요약

단일 Kubernetes 클러스터(v1.31 이상, 노드 30–50대, Pod 약 1,500개)에 메트릭·로그·알림 모니터링 스택을 kube-prometheus-stack과 Loki로 구축한다. 아래 값은 모두 기본값이며 확인이 필요하다.

| 구성 | 이 규모의 값 (기본값, 확인 필요) | 상향 시점 |
|---|---|---|
| Prometheus | 2 replicas, 각 8 vCPU, memory 16Gi req·24Gi limit, PVC 200Gi, 보존 15d | active series 1.5M 초과 또는 PVC 사용률 80% 초과 시 Thanos/Mimir 도입 |
| Alertmanager | 3 replicas, 각 0.5 vCPU / 512Mi | 고정 |
| Grafana | 2 replicas, 각 1 vCPU / 1Gi, 외부 PostgreSQL | 동시 사용자 200명 초과 시 replica 증설 |
| Loki 3.x (SimpleScalable) | write 3 / read 3 / backend 3, S3 보존 14d | 하루 로그 500GB 초과 시 microservices 모드 |
| 모니터링 노드풀 | AZ당 2노드, 총 6노드, 각 16 vCPU / 64Gi | 노드 CPU 70% 이상 지속 시 증설 |

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| R1 (가정) | 노드·Pod·컨트롤플레인 메트릭 수집과 대시보드 제공 | 범위가 넓으면 exporter 추가 |
| R2 (가정) | 알림 경로 가용성 99.9%, 알림 지연 5분 이하 | 더 높으면 클러스터 외부 Alertmanager 필요 |
| R3 (가정) | 메트릭 15일, 로그 14일 보존 | 더 길면 Thanos/Mimir 도입 |
| R4 (가정) | Grafana만 사내망에 노출, SSO 로그인 | 외부 노출 시 WAF와 MFA 추가 |
| CNI | NetworkPolicy를 강제하는 CNI(Calico 또는 Cilium) | 강제하지 않으면 4절 격리가 무효 |
| 외부 egress | NAT로 직접 송신 | proxy 사용 시 egress 허용 목적지를 proxy로 변경 |
| Grafana 에디션 | Grafana 12 OSS | Enterprise면 감사 로그 사용 |
| 오브젝트 스토리지 | S3 호환(클라우드 S3 또는 MinIO) | MinIO면 그 자체의 HA와 백업 설계 추가 |
| Grafana DB | 외부 PostgreSQL 16, PITR 지원 | 없으면 SQLite+단일 replica로 축소 |
| 비밀 저장소 | External Secrets Operator + Vault 또는 클라우드 KMS | 없으면 sealed-secrets |
| 로그 PII | 토큰·PII가 섞일 수 있다고 가정 | 없으면 마스킹 단계 생략 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 전환 시점 |
|---|---|---|---|
| 메트릭 | Prometheus v3.x HA 2 replicas, 로컬 TSDB | Thanos/Mimir | 15일 초과 보존 또는 멀티 클러스터 |
| 로그 | Loki SimpleScalable + Alloy DaemonSet | OpenSearch | 전문(full-text) 검색이 필수일 때 |
| 배포 | Argo CD, CRD 전용 Application(sync-wave -1) + ServerSideApply=true | Helm 직접 설치 | Argo CD가 없을 때 |
| 노출 | Grafana만 internal Ingress + TLS(cert-manager) + OIDC | 각 UI 개별 노출 | 없음 |
| 비밀 | ESO로 주입, S3는 IRSA/Workload Identity | 정적 S3 키 | 클라우드 IAM이 없을 때 |
| 알림 감시 | Watchdog 알림을 외부 dead-man's switch로 1분 주기 전송, 5분 무수신 시 on-call 호출 | 감시 없음 | 없음 |

## 4. 토폴로지와 흐름

- namespace: monitoring은 restricted PSA, monitoring-agents는 privileged PSA이며 node-exporter와 Alloy만 둔다.
- 스케줄링: 노드풀 label role=monitoring, taint dedicated=monitoring:NoSchedule, zone topologySpreadConstraints. DaemonSet에는 모든 taint toleration.
- StorageClass: volumeBindingMode WaitForFirstConsumer, allowVolumeExpansion true.

| 출발 | 도착 | 포트 |
|---|---|---|
| 사내망 사용자 | Ingress controller → Grafana | 443 → 3000 |
| Grafana | Prometheus / Loki gateway | 9090 / 3100 |
| Grafana | PostgreSQL / OIDC IdP | 5432 / 443 |
| Prometheus | Pod metrics, kubelet, node-exporter, API server | 각 포트, 10250, 9100, 443 |
| Prometheus | Alertmanager | 9093 |
| Alertmanager 상호 | gossip | 9094 TCP/UDP |
| Alertmanager | Slack / SMTP / dead-man's switch | 443 / 587 / 443 |
| Alloy | Loki gateway | 3100 |
| Loki | S3 | 443 |
| operator, kube-state-metrics, Alloy | API server | 443 |
| 모든 Pod | kube-dns | 53 TCP/UDP |

NetworkPolicy: 두 namespace에 default-deny(ingress·egress)를 적용하고 위 표의 흐름만 허용한다. 스크레이프 대상 namespace에 default-deny가 있으면 monitoring 발신 ingress 허용 정책을 함께 배포한다.

## 5. 보안과 접근

- Grafana OIDC: 기본 Viewer, Admin은 지정 그룹만, basic auth와 anonymous 비활성.
- Loki auth_enabled=true, gateway 경유로만 push와 query 허용.
- 비밀: PostgreSQL, OIDC client secret, Slack webhook, SMTP는 ESO로 주입하고 Git 평문 금지, 90일 회전.
- RBAC: operator, kube-state-metrics, Prometheus는 chart 기본 read-only ClusterRole만 사용.
- 공급망: chart 버전과 image digest 고정, cosign 검증.
- 감사: K8s audit 로그로 monitoring secrets 접근 기록, Argo CD 이력 보존. Grafana OSS에는 감사 로그가 없음.
- 로그 마스킹: Alloy에서 Authorization 헤더와 토큰 패턴 제거.

## 6. 운영 (day-2)

- 업그레이드 순서: CRD → operator → Prometheus/Alertmanager → Loki → Grafana, 단계마다 Argo CD sync 후 확인.
- 롤백: Git revert로 이전 chart 버전 복귀. CRD는 하위 호환이므로 롤백하지 않는다. Grafana 업그레이드 직전 pg_dump를 받고, 롤백 시 이전 image와 그 덤프를 복원한다.
- PDB: Prometheus, Alertmanager, Grafana, Loki 각각 maxUnavailable=1.
- 백업: PostgreSQL PITR(RPO 24h, RTO 4h), Loki bucket versioning, 대시보드와 알림 규칙의 원본은 Git. Prometheus TSDB는 백업하지 않음(HA 2개로 대체, 위험 수용).

## 7. 장애와 테스트

| 이벤트 | 결과 | 손실·시간 | 테스트 | 통과 기준 |
|---|---|---|---|---|
| Prometheus Pod 1개 정지 | 남은 1개가 수집·알림 | 손실 없음 | Pod 삭제 | 알림 지연 5분 이하 |
| AZ 1개 장애 | Prometheus 1개 재배치, Alertmanager 2/3 정족수 유지 | 해당 replica 메트릭 공백 수 분 | 노드 cordon+drain | Watchdog 계속 수신 |
| 노드풀 전체 장애 | 내부 알림 정지 | 알림 경로 중단 | Alertmanager scale 0 | 5분 내 외부 호출 발생 |
| PostgreSQL 유실 | Grafana 로그인 불가 | RPO 24h, RTO 4h | PITR 복원 리허설 | 4h 내 복원, 대시보드 확인 |
| S3 장애 | 로그 쓰기 실패, Alloy 버퍼링 | 버퍼 초과분 로그 | S3 egress 차단 30분 | 복구 후 적재 재개 |
| chart 업그레이드 실패 | sync 실패 | 없음 | 스테이징에서 업그레이드 후 롤백 | 롤백 후 모든 타깃 up |

| 검증 항목 | 수집·시험 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | chart의 K8s·CRD 지원 범위 문서 대조 | v1.31 지원 명시 |
| 데이터 유실 방지 및 복구 가능성 (G03) | PITR 복원 리허설 | 4h 내 복원 |
| 핵심 기술 주장별 근거 (G07) | 1M series 부하 시험 | memory 24Gi 미만 |
| 외부 시스템 변경 및 승인 이력 (G08) | DNS, OIDC client, S3 bucket, webhook 생성 | 변경 티켓 승인 기록 |
| 버전 스큐와 CNI/CSI 지원 (P-K8S-01) | CNI·CSI 지원 매트릭스 | 지원 범위 내 |
| 격리와 Pod 보안 실제 적용 (P-K8S-02) | 임의 Pod에서 9090/3100 접속 시도 | 차단 |
| 드레인과 업그레이드 순서 (P-K8S-03) | 노드 drain과 업그레이드 리허설 | 알림 공백 없음 |

## 8. 구축 순서

1. 전제 확인(CNI, StorageClass, IdP, S3, PostgreSQL): 9절 질문에 답이 있을 때 완료.
2. 노드풀, namespace, PSA, NetworkPolicy: 금지 흐름 차단을 확인하면 완료.
3. ESO와 비밀: 모든 Secret이 동기화되면 완료.
4. CRD Application 후 kube-prometheus-stack: 모든 타깃이 up이면 완료.
5. Loki와 Alloy: 전 노드 로그가 조회되면 완료.
6. Grafana, Ingress, OIDC: SSO 로그인과 역할 매핑 확인 시 완료.
7. 알림 경로와 dead-man's switch: 시험 알림 수신 시 완료.
8. 7절 시험 전부 통과 시 운영 전환.

## 9. 사용자 확인 질문

- CNI 종류와 NetworkPolicy 강제 여부, egress proxy 사용 여부
- 메트릭 RPO/RTO와 알림 가용성 목표, 모니터링 스택의 on-call 담당
- Grafana 에디션(OSS/Enterprise)과 PostgreSQL 백업 담당
