저장소가 비어 있어서 기존 환경 정보 없이 일반적인 전제로 설계했습니다. 아래 "확인할 것"에 답을 주시면 규모와 구성을 맞춰 다듬겠습니다.

# K8s 모니터링 플랫폼 설계안

## 1. 목표 범위
| 영역 | 무엇을 보나 | 도구 |
|---|---|---|
| 메트릭 | 노드, 파드, K8s 오브젝트 상태, 애플리케이션 지표 | Prometheus (Operator) |
| 장기 보관 | 메트릭 수개월~1년 보관, 여러 클러스터 한 번에 조회 | Thanos (또는 VictoriaMetrics) |
| 로그 | 컨테이너 로그, K8s 이벤트 | Loki + Grafana Alloy |
| 트레이스 (2단계) | 서비스 간 호출 지연 | Tempo + OpenTelemetry |
| 시각화 | 대시보드 | Grafana |
| 알림 | 장애 감지 및 통보 | Alertmanager → Slack/메일/PagerDuty |

여러 도구가 섞이지 않도록 Grafana 계열(LGTM 스택)로 통일했습니다. Promtail은 지원이 종료되는 중이라 로그 수집기는 **Alloy**로 정했습니다.

## 2. 아키텍처

```
┌──────────────────────── K8s Cluster ─────────────────────────┐
│                                                              │
│  [DaemonSet]  node-exporter ──┐      Alloy ──(logs)──┐       │
│  [Deploy]     kube-state-metrics ┤                    │       │
│  [App Pods]   /metrics ─────────┤                    ▼       │
│                                 ▼                  Loki      │
│        ServiceMonitor/PodMonitor → Prometheus x2 (HA)   │     │
│                                     │ + Thanos Sidecar  │     │
│                                     ▼                   │     │
│                              Alertmanager x3            │     │
│                                     │                   │     │
│  Grafana ◀── Thanos Query ◀── Thanos Store ◀────┐       │     │
│     ▲                                            │       │     │
│     └──────────────── Loki Query ◀───────────────┼───────┘     │
│                                                  │             │
└──────────────────────────────────────────────────┼─────────────┘
                                                    ▼
                                 Object Storage (S3 / MinIO / GCS)
                                 - Thanos 블록, Loki 청크
```

**핵심 결정**
- **Prometheus는 2개 레플리카로 HA**를 구성합니다. Thanos Query가 두 레플리카의 중복 데이터를 제거합니다.
- **Prometheus 로컬 보관은 짧게(6h~2d)** 잡고, 오래된 데이터는 Object Storage에 둡니다. 이렇게 하면 PV 크기를 작게 유지할 수 있습니다.
- **Loki는 Simple Scalable 모드**(read/write/backend)로 둡니다. 하루 로그가 수백 GB를 넘으면 Distributed 모드로 바꿉니다.
- **Alertmanager는 3개 레플리카**로 클러스터링해 알림이 중복되거나 누락되지 않게 합니다.

## 3. 네임스페이스와 배포 방식

```
monitoring/        prometheus, alertmanager, grafana, exporters, thanos
logging/           loki, alloy
tracing/           tempo, otel-collector   (2단계)
```

GitOps(Argo CD 또는 Flux)와 Helm 차트로 관리합니다.

| 컴포넌트 | Helm 차트 |
|---|---|
| Prometheus / Alertmanager / Grafana / exporters | `prometheus-community/kube-prometheus-stack` |
| Thanos | `bitnami/thanos` (또는 Operator의 thanos 설정) |
| Loki | `grafana/loki` |
| Alloy | `grafana/alloy` |
| Tempo | `grafana/tempo-distributed` |

저장소 구조 제안:
```
monitoring-infra/
├── argocd/                    # Application 정의 (app-of-apps)
├── charts-values/
│   ├── base/                  # 공통 values
│   │   ├── kube-prometheus-stack.yaml
│   │   ├── thanos.yaml
│   │   ├── loki.yaml
│   │   └── alloy.yaml
│   └── overlays/
│       ├── dev/
│       └── prod/
├── rules/                     # PrometheusRule (알림 규칙)
├── dashboards/                # Grafana 대시보드 JSON (ConfigMap sidecar)
└── secrets/                   # SealedSecret / ExternalSecret만 둠 (평문 금지)
```

## 4. 리소스와 스토리지 (시작값, 노드 약 20대와 파드 약 500개 기준)

| 컴포넌트 | 레플리카 | CPU/Mem request | 스토리지 |
|---|---|---|---|
| Prometheus | 2 | 1 core / 4Gi | PV 50Gi (보관 2d) |
| Alertmanager | 3 | 50m / 128Mi | PV 1Gi |
| Grafana | 2 | 200m / 512Mi | 외부 DB(Postgres) 권장 |
| Thanos Query | 2 | 500m / 1Gi | - |
| Thanos Store | 2 | 500m / 2Gi | 캐시 PV 20Gi |
| Thanos Compactor | 1 | 500m / 2Gi | PV 50Gi |
| Loki (write/read/backend) | 3/3/3 | 500m / 1~2Gi | write PV 20Gi |
| Alloy | DaemonSet | 100m / 256Mi | - |

- 모니터링 컴포넌트는 **전용 노드풀**(taint `monitoring=true:NoSchedule`)에 둡니다. 서비스 워크로드와 자원을 다투지 않게 하기 위해서입니다.
- 보관 기간 기본값은 원본 30일, 5분 다운샘플 90일, 1시간 다운샘플 1년이고, Loki 로그는 30일입니다.

## 5. 알림 설계
- **기본 규칙**은 kube-prometheus-stack에 들어 있는 규칙을 씁니다(노드 다운, 디스크, OOM, CrashLoop 등). 소음이 많은 규칙은 끕니다.
- **심각도 3단계**:
  - `critical`: 즉시 대응. 온콜 호출과 Slack `#alert-critical`로 보냅니다.
  - `warning`: 업무 시간에 대응. Slack `#alert-warning`로 보냅니다.
  - `info`: 대시보드에서만 봅니다.
- **라우팅 기준**은 `team` 라벨입니다. 각 팀이 자기 네임스페이스에 PrometheusRule을 직접 만들 수 있게 합니다.
- **Watchdog(Dead man's switch)**: 항상 발생하는 알림을 외부 서비스로 보내, 모니터링 시스템 자체가 죽은 것을 감지합니다.
- **inhibit 규칙**: 노드가 다운되면 그 노드의 파드 알림은 억제합니다.

## 6. 접근 제어와 보안
- Grafana는 Ingress와 TLS(cert-manager)로 노출하고, **OIDC SSO**(Google Workspace, Keycloak 등)로 로그인합니다. 팀별로 Org나 Folder 권한을 나눕니다.
- Prometheus, Alertmanager, Thanos UI는 외부에 노출하지 않습니다. 필요하면 oauth2-proxy를 앞에 둡니다.
- Object Storage 인증은 IRSA나 Workload Identity로 하고, 정적 키는 쓰지 않습니다.
- NetworkPolicy는 monitoring 네임스페이스로 들어오는 접근을 Grafana와 Ingress로만 제한합니다.

## 7. 애플리케이션 연동 규약 (개발팀용)
1. 앱은 `/metrics` 엔드포인트를 노출합니다(Prometheus client 라이브러리 사용).
2. 앱 Helm 차트에 `ServiceMonitor`를 넣고 `release: kube-prometheus-stack` 라벨을 붙입니다.
3. 로그는 stdout에 JSON으로 출력합니다. Alloy가 자동으로 수집합니다.
4. 라벨 카디널리티를 지킵니다. user_id, request_id 같은 값은 **라벨로 쓰지 않습니다**.

## 8. 단계별 진행
| 단계 | 내용 | 기간(예상) |
|---|---|---|
| 1 | kube-prometheus-stack 설치, Grafana SSO, 기본 알림 → Slack | 1주 |
| 2 | Thanos와 Object Storage 연결, 장기 보관, HA 검증 | 1주 |
| 3 | Loki와 Alloy, 로그-메트릭 연계 대시보드 | 1주 |
| 4 | 알림 규칙 튜닝, 팀별 라우팅, Runbook 링크 | 지속 |
| 5 | (선택) Tempo, OTel, SLO 대시보드 (Sloth/Pyrra) | 2주 |

## 확인할 것
설계를 확정하려면 다음 정보가 필요합니다.
1. **환경**: EKS, GKE, AKS, 온프레미스 중 어디인가요? 온프레미스라면 S3 대신 MinIO나 Ceph를 따로 구성해야 합니다.
2. **규모**: 노드와 파드는 몇 개인가요? 클러스터는 몇 개이고, 멀티 클러스터를 한 화면에서 봐야 하나요?
3. **범위**: 메트릭만 필요한가요, 로그와 트레이스까지 필요한가요?
4. **알림 채널**: Slack, 메일, PagerDuty/Opsgenie 중 무엇을 쓰나요? 온콜 체계가 있나요?
5. **SSO**: Grafana 로그인에 쓸 IdP가 있나요?
6. **보관 요구사항**: 규제나 고객 요구로 정해진 보관 기간이 있나요?
7. **현장 장비 데이터**: 공장이나 장비에서 나오는 시계열 데이터도 이 시스템에 넣을 계획인가요? 그렇다면 고카디널리티 데이터에 강한 VictoriaMetrics나 Mimir가 Thanos보다 나을 수 있습니다.

답을 주시면 그 조건에 맞춰 이 저장소에 Helm values, Argo CD Application, 기본 알림 규칙을 바로 작성하겠습니다. 팀에 공유할 설계 문서가 필요하면 문서로도 정리해 드리겠습니다.
