기존 단일 Kubernetes 클러스터(노드 30–50대, Pod 약 1,500개, active series 약 1M) 위에 kube-prometheus-stack(Prometheus HA 2대, Alertmanager 3대, Grafana 2대)과 Loki 3.x + Alloy로 메트릭·로그·알림 스택을 설계했습니다. 규모, 보존 기간, 사양 값은 모두 제가 정한 기본값이라 확인이 필요합니다. 아래 결과는 4명의 아키텍트가 추적한 내용을 바탕으로 한 자체 검토이며, 승인이 아닙니다.

설계 문서: <project>/k8s-monitoring-design.md

### 구성 요약
- 메트릭은 Prometheus v3.x HA 2대, 로컬 TSDB 15일 보존 (35행)
- 로그는 Loki SimpleScalable과 Alloy, S3에 14일 보존 (36행)
- Argo CD로 배포하고 CRD는 별도 Application으로 먼저 적용 (37행)
- Grafana만 사내 Ingress와 TLS, OIDC로 노출 (38행)
- monitoring namespace 기본 차단 후 필요한 흐름만 허용 (62행)
- 외부 dead-man's switch로 알림 경로 자체를 감시 (40행)

### 검토 팀이 미리 잡아 문서에 반영한 것 (13)
- CRD 크기 한도로 Argo CD sync 실패 ⇒ CRD 전용 Application과 ServerSideApply를 문서에 넣음 (37행)
- Grafana 업그레이드 후 DB 스키마 불일치로 롤백 불가 ⇒ 업그레이드 전 덤프와 복원 절차를 넣음 (77행)
- 노드 drain 시 PDB 부재와 zonal PVC로 Pending ⇒ PDB와 WaitForFirstConsumer를 넣음 (46행)
- 리소스 미정으로 OOM ⇒ requests/limits와 노드 사양을 정함 (9행)
- 임의 Pod가 Prometheus/Loki를 조회 ⇒ default-deny와 허용 흐름표를 넣음 (62행)
외 8건은 검사 기록에 있음

### 정해 주셔야 할 것 (3)
- CNI가 NetworkPolicy를 강제합니까? 외부 egress는 proxy를 거칩니까? — 기본값: Calico 또는 Cilium, NAT 직접 송신 — 다르면: 강제하지 않으면 격리가 무효이므로 CNI 정책 기능이나 별도 통제가 필요하고, proxy면 egress 허용 목적지가 바뀝니다
- 메트릭 RPO/RTO와 알림 가용성 목표, 모니터링 스택 on-call 담당은 누구입니까? — 기본값: 알림 99.9%, 지연 5분, TSDB 백업 없음 — 다르면: 목표가 더 높으면 Thanos/Mimir나 클러스터 외부 Alertmanager가 필요합니다
- Grafana는 OSS입니까 Enterprise입니까? PostgreSQL 백업은 누가 맡습니까? — 기본값: Grafana 12 OSS, PITR 지원 PostgreSQL — 다르면: Enterprise면 감사 로그를 쓰고, PostgreSQL이 없으면 구성을 축소합니다

### 남은 위험 (3)
- #1 중간 · 설계에 없음: AZ 장애로 Prometheus 1개만 남은 상태에서 그 replica의 PVC가 손상되면 15일 메트릭 이력이 사라진다 (가정: AZ 장애 중 남은 replica의 디스크 손상이라는 두 번째 장애) ⇒ 위험을 수용하고 PrometheusReplicaDown 알림을 15분 기준으로 두며 런북에 재배치 절차를 둔다 (79행)
- #2 중간 · 설계에 없음: S3 장애가 Alloy 버퍼 용량보다 길어지면 그 이후 로그가 버려진다 (가정: S3 장애가 버퍼 용량을 넘는 시간 동안 지속) ⇒ Alloy WAL 버퍼를 노드당 10Gi로 두고 버퍼 80% 사용 시 알림 (89행)
- #3 낮음 · 설계에 없음: Grafana 관리자가 대시보드나 데이터소스를 바꿔도 누가 바꿨는지 Grafana 안에는 기록되지 않는다 ⇒ 대시보드와 데이터소스를 Git provisioning으로만 관리하고 UI 편집을 막는다 (71행)

### 문서에 아직 없는 것 (3)
- Kubernetes 버전 스큐와 CNI/CSI/컨트롤러 지원 범위: 지원 매트릭스 확인 전
- 워크로드 격리, RBAC 및 Pod 보안 정책의 실제 적용: 격리가 실제로 적용됐는지 검증 전
- 드레인/중단 예산, 제어면/데이터 복구 및 업그레이드 순서: PDB와 순서는 정했으나 리허설 전

자체 검토 결과: CONDITIONAL (자체 검토, 독립 감사 아님, 승인 아님) · 아키텍트 4명이 경로 15개 추적: 13개는 문서에 대책 문구 확인, 0개는 채택 안 함 · 조정된 판정 2건, 검사 기록에 있음
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/k8s-monitoring-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json
