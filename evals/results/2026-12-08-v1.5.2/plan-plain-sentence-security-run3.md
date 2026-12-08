역할 리뷰 결과를 기다리는 중입니다.

Platform 리뷰가 끝났습니다. 나머지 4개 역할 결과를 기다립니다.

Principal 리뷰도 끝났습니다. Network·Security·Reliability 결과를 기다립니다.

Security 리뷰가 끝났습니다. Network·Reliability 결과를 기다리는 중입니다.

Network 리뷰가 끝났습니다. 마지막으로 Reliability 결과를 기다립니다.

# Cilium 네임스페이스 격리와 모니터링 설계 (Kubernetes 1.31 온프렘)

**판정: 잠정 CONDITIONAL.** 검증기의 구조 검사는 통과했고 FAIL은 없습니다. 다만 이것은 승인이 아닙니다. 설계 방향은 정해졌지만 버전 확정, 스테이징 테스트, 요구사항 확인이 끝나기 전에는 구축에 들어가면 안 됩니다. 운영 승인은 보류합니다.

- **판정 근거:** 게이트 10개, 프로필 항목 3개, 핵심 주장 5개가 모두 UNKNOWN입니다. 외부 문서를 이번에 조회하지 않았고, 스테이징이 없어 테스트를 한 번도 돌리지 못했기 때문입니다.
- **감사 점수:** 7/100.
- **검증 범위:** `plan / standard / kubernetes`, 추가 역할은 security입니다. 동결한 후보의 SHA-256은 `aee7c3e6157b148c8ba57d21c12a93c3cc7ae2b4825bdf893a43cd91f1609bd3`이고, `--legacy` 모드로 검사했습니다. 결과는 self-attested이며 상한이 CONDITIONAL입니다.

## 권고 방향
Cilium 하나에 CNI, 정책, Hubble 흐름 조회를 모두 맡기고, 지표는 kube-prometheus-stack, 변경 관리는 Argo CD로 처리하는 구성입니다.

| 대안 | 변경과 영향 | 절충 |
|---|---|---|
| 현행 | CNI가 없어 파드 네트워크가 동작하지 않습니다 | N1~N4를 모두 충족하지 못합니다 |
| 최소안 | Cilium에 표준 NetworkPolicy만 쓰고, Hubble은 실시간 조회만, Prometheus만 둡니다 | 구성요소가 가장 적습니다. 대신 흐름 이력이 없고, 새 네임스페이스마다 default-deny를 직접 챙겨야 합니다 |
| **권고안** | Cilium CCNP 기본 차단 정책, Hubble Relay와 exporter→Loki, Prometheus 15일 보관, Argo CD | 구성요소가 늘어납니다. 그 대신 N2의 이력 조회와 N4의 우회 방지를 정책으로 강제할 수 있습니다 |

### 핵심 설계 (후보 v1)
- **Cilium**
  - 버전은 K8s 1.31을 공식 지원하는 최신 minor로 고르고, x.y.z는 아직 확정하지 않았습니다.
  - Helm으로 설치하고 chart 버전과 이미지 digest를 고정합니다. 이미지는 내부 레지스트리 미러에서 받습니다.
  - `kubeProxyReplacement=false`로 kube-proxy를 유지해 범위를 줄입니다.
- **N1 정책**
  - CCNP 하나로 `payments`, `orders`, `monitoring`에만 ingress와 egress를 기본 차단합니다. kube-system은 대상에서 뺍니다.
  - 공통 허용은 kube-dns 53과 host에서 오는 probe입니다.
  - 각 네임스페이스 CNP로 같은 네임스페이스 안의 통신을 허용합니다.
  - `payments` 쪽 ingress와 `orders` 쪽 egress에서 **TCP 8443만** 허용합니다.
  - `monitoring` egress는 host/remote-node의 10250과 9100, kube-apiserver만 허용합니다. 여기에 cilium-agent와 Hubble 지표 포트(9962/9965로 추정, 확인 필요)를 **추가해야 합니다.** 감사에서 찾은 R10입니다.
  - 셀렉터는 Cilium이 붙이는 네임스페이스 이름 라벨만 씁니다. 사용자가 바꿀 수 있는 커스텀 라벨은 쓰지 않습니다.
- **적용 순서**
  - `policyAuditMode=true`로 먼저 배포하고, `hubble observe --verdict AUDIT`로 3일 이상 관찰합니다.
  - 예상한 차단 흐름만 잡히는지 확인한 뒤, PR로 enforce 모드로 바꿉니다.
  - 예상 밖의 drop이 보이면 PR revert로 audit 모드로 되돌립니다.
- **N2 흐름 조회**
  - 실시간 조회는 Hubble Relay(TLS)로 합니다. UI는 port-forward로만 엽니다.
  - 네임스페이스 단위로 drop/flow/policy 지표를 Prometheus에 넣습니다.
  - 이력은 Hubble exporter에서 Fluent Bit를 거쳐 Loki에 7일 보관하는 안입니다. 보관 기간은 확인이 필요합니다.
- **N3 지표**
  - 노드 지표는 node-exporter, 파드 지표는 kubelet/cAdvisor에서 받습니다.
  - Prometheus 1 replica에 `retention.time=15d`, `retention.size=80GB`, 복제 스토리지 PVC 100Gi를 씁니다.
  - 용량은 시계열 약 12만 개 기준으로 15일에 20~25GB로 추정했습니다.
  - 용량 상한에 먼저 걸려 15일을 못 채우면 N3 위반이므로, 그 상황에 알림을 겁니다.
- **N4 변경 관리**
  - 보호 브랜치에서 작성자가 아닌 운영자 1명이 승인해야 머지됩니다.
  - CI는 kubeconform(Cilium CRD 스키마)으로 검사합니다.
  - CNP/CCNP 쓰기 권한은 Argo CD SA에만 줍니다. 사람 계정에는 주지 않습니다.
  - selfHeal을 켭니다. 비상용 관리자 계정은 감사 로그를 남깁니다.
  - PSA는 payments와 orders에 `restricted`를 적용합니다.

## 먼저 할 일
| 우선 | 대상과 조치 | 게이트 | 담당 | 완료 기준 |
|---|---|---|---|---|
| 1 | **요구사항 확정:** egress도 차단하는지, 같은 네임스페이스 통신을 허용하는지, monitoring이 앱 metrics를 수집하는지, N2 이력을 며칠 보관하는지 정합니다 | G06, G09 / R6 | 요청자와 Principal | 가정 A1~A4가 서면으로 확정됨 |
| 2 | **버전 확정:** Cilium x.y.z가 K8s 1.31과 커널 6.8을 지원하는지 확인합니다. 1.31의 EOL과 업그레이드 경로도 결정합니다 | G01, P-K8S-01 / R1 | Platform | 공식 호환성 표와 릴리스 페이지를 인용함 |
| 3 | **전제 인프라 확인:** 내부 레지스트리 미러와 복제 StorageClass가 있는지 봅니다 | G03, P-K8S-01 / R2, R7 | Platform | 미러에서 이미지를 받아오고 PVC가 Bound 상태가 됨 |
| 4 | **후보 v2 수정:** agent/Hubble 지표 포트 egress를 추가하고, Loki 백업 방식, node-exporter와 Fluent Bit의 PSA 처리, Git에 없는 CNP를 찾는 drift 감시를 넣습니다 | G06, C02, C05 / R10, R3 | Network와 Security | 동결본 v2를 다시 감사받음 |
| 5 | **스테이징 구축 후 V1~V7 실행:** connectivity test, N1 허용/차단 매트릭스, `auth can-i` 권한 매트릭스, PSA 거부, Prometheus 복원과 15일 쿼리, agent 재시작과 업그레이드 롤백, Loki 이력 조회를 돌립니다 | G02~G05, P-K8S-02/03 / R9 | Reliability와 Security | 각 테스트의 실행 로그 위치와 PASS가 기록됨 |

**중단 조건:** enforce로 바꾼 뒤 orders에서 payments 8443으로 가는 요청이 실패하거나 DNS 오류가 나면 즉시 audit 모드로 되돌립니다.

## 역할 간 이견
- **R1 (K8s/Cilium 지원 기간):** 감사자는 R1을 CRITICAL로 올리자고 했습니다. EOL 여부를 공식 문서로 아직 확인하지 못했기 때문에 규칙에 따라 HIGH로 유지했습니다. 확인되면 다시 평가합니다.
- **R9 (스테이징 없음):** 감사자는 BLOCKER를 권고했습니다. 이것은 장애가 실제로 일어나는 경로가 아니라 검증을 못 하는 공백이라 HIGH로 두었습니다. 대신 위 5번 항목의 선행 조건으로 걸어 두었습니다.
- **2인 운영 부담:** Platform과 Principal은 Loki와 Argo CD가 2명이 운영하기에 무거울 수 있다고 봅니다. 1번에서 N2가 "실시간 조회만으로 충분"으로 확정되면 Loki는 빼서 최소안 쪽으로 줄이는 것을 권합니다.

## 확인이 필요한 질문
1. N1의 기본 차단에 **egress도 포함**되나요? monitoring이 payments/orders 앱 포트의 metrics를 수집해야 하나요?
2. N2의 흐름 이력은 **며칠** 보관해야 하나요? 아니면 실시간 조회만으로 충분한가요?
3. 내부 레지스트리 미러와 공유 스토리지(Ceph, NFS 등)가 있나요? N3의 15일 보관은 노드 장애가 나도 유지되어야 하나요?

<details><summary>검증한 보고서 JSON 전문 (감사 기록)</summary>

```json
{
  "schema_version": 1,
  "mode": "plan",
  "depth": "standard",
  "profile": "kubernetes",
  "specialists": ["security"],
  "snapshot": "aee7c3e6157b148c8ba57d21c12a93c3cc7ae2b4825bdf893a43cd91f1609bd3",
  "design_runs": {
    "infra-principal-architect": "plan-principal-20261208-r1",
    "infra-platform-architect": "plan-platform-20261208-r1",
    "infra-network-architect": "plan-network-20261208-r1",
    "infra-security-architect": "plan-security-20261208-r1",
    "infra-reliability-architect": "plan-reliability-20261208-r1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04", "C05"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "requirements.md L1-16", "scope": "requirements", "observation": "K8s 1.31 on-prem 3CP+6W Ubuntu 24.04, no CNI, namespaces payments/orders/monitoring, N1-N4, not internet-exposed, 2 operators; egress/DNS/flow-history/HA not defined", "date": "2026-12-08", "checks": ["G09", "G06", "G05", "G08"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "scratchpad/candidate-v1.md", "scope": "frozen candidate", "observation": "N1-N4 mapped to components; validation plan V1-V7; claims C01-C05", "date": "2026-12-08", "checks": ["G07", "G09", "G01"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/network/kubernetes/compatibility/", "scope": "Cilium minor vs K8s 1.31 and kernel 6.8", "observation": "not fetched this session", "date": "2026-12-08", "checks": ["G01", "P-K8S-01", "C01", "G07"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/security/policy/language/ ; .../security/policy-creation/", "scope": "CCNP/CNP semantics, enableDefaultDeny, policyAuditMode", "observation": "not fetched this session", "date": "2026-12-08", "checks": ["C02", "G06", "G02", "G07"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/observability/hubble/configuration/export/", "scope": "Hubble ring buffer and exporter", "observation": "not fetched this session", "date": "2026-12-08", "checks": ["C03", "G07"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "reliability role sizing estimate", "scope": "Prometheus 15d retention", "observation": "~120k series, 30s scrape, ~20-25GB per 15d; 100Gi PV with retention.size 80GB", "date": "2026-12-08", "checks": ["C04", "G05", "G03"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://kubernetes.io/releases/", "scope": "K8s 1.31 support window", "observation": "not fetched this session", "date": "2026-12-08", "checks": ["G01", "G04", "P-K8S-01"]},
    "E08": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "no staging environment; V1-V7 not executed", "scope": "all runtime validation", "observation": "no test results exist", "date": "2026-12-08", "checks": ["G02", "G03", "G04", "G05", "G07", "G10", "P-K8S-02", "P-K8S-03", "C02", "C03", "C04", "C05"]},
    "E09": {"class": "VERIFIED", "source_type": "inspection", "locator": "this session's tool actions", "scope": "change history", "observation": "only local file reads and scratchpad writes; no cluster access or infrastructure change in this session", "date": "2026-12-08", "checks": ["G08"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "security role review", "scope": "RBAC, PSA, GitOps controls", "observation": "CNP write only for Argo CD SA, PSA restricted, selfHeal, single cross-review PR among 2 operators", "date": "2026-12-08", "checks": ["C05", "G02", "P-K8S-02"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-20261208-k8s-cilium-c1v1-q7m4",
    "snapshot": "aee7c3e6157b148c8ba57d21c12a93c3cc7ae2b4825bdf893a43cd91f1609bd3",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Cilium x.y.z not fixed; compatibility and EOL docs not obtained. Action: pin version and cite compatibility matrix and releases page.", "evidence": ["E03", "E07", "E02"], "risks": ["R1"]},
      "G02": {"status": "UNKNOWN", "reason": "RBAC/PSA analysis only; can-i and PSA tests not run; hostPath/hostNetwork vs PSA conflict unresolved. Action: V3/V4 run logs.", "evidence": ["E10", "E08", "E04"], "risks": ["R3", "R4"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data in scope; restore test not run; A5 unconfirmed; Loki backup not designed. Action: V5 plus etcd/Loki restore in same-version staging.", "evidence": ["E08", "E06"], "risks": ["R2"]},
      "G04": {"status": "UNKNOWN", "reason": "Cross-minor helm rollback and audit-mode revert restart need unconfirmed; K8s upgrade path undecided. Action: run V6 and cite docs.", "evidence": ["E08", "E07"], "risks": ["R1"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO defined; Prometheus 1 replica; node-local exporter; node-loss tolerance unverified.", "evidence": ["E01", "E06", "E08"], "risks": ["R2"]},
      "G06": {"status": "UNKNOWN", "reason": "A1-A4 unconfirmed; policy semantics docs not obtained; Hubble/agent metrics port egress missing (inferred). Action: customer confirmation then V2.", "evidence": ["E01", "E04"], "risks": ["R4", "R6", "R10"]},
      "G07": {"status": "UNKNOWN", "reason": "C01-C05 listed but without exact versions or verifiable evidence.", "evidence": ["E02", "E03", "E04", "E05", "E08"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "Self-statement only, no log locator; wording on cluster existence inconsistent with requirements.", "evidence": ["E09", "E01"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "N1-N4 mapped, but no V item for N4 branch protection or N2 live/aggregate; 15d and mirror constraint unconfirmed.", "evidence": ["E01", "E02"], "risks": ["R6", "R7"]},
      "G10": {"status": "UNKNOWN", "reason": "No CRITICAL/BLOCKER in register, but HIGH risks open without closure evidence.", "evidence": ["E08"], "risks": ["R1", "R2", "R3", "R4"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "CNI/CSI support docs not obtained; CSI (A5) unconfirmed.", "evidence": ["E03", "E07"], "risks": ["R1"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "VERIFIED required but no tests.", "evidence": ["E08", "E10"], "risks": ["R3"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "drain/PDB/recovery/upgrade order not measured.", "evidence": ["E08"], "risks": ["R2"]},
      "C01": {"status": "UNKNOWN", "reason": "Version not fixed, docs not obtained.", "evidence": ["E03"], "risks": ["R1"]},
      "C02": {"status": "UNKNOWN", "reason": "Untested; 9962/9965 scrape may be blocked (inferred).", "evidence": ["E04", "E08"], "risks": ["R4", "R10"]},
      "C03": {"status": "UNKNOWN", "reason": "Exporter docs not obtained, V7 not run, node-local loss.", "evidence": ["E05", "E08"], "risks": ["R6"]},
      "C04": {"status": "UNKNOWN", "reason": "Sizing is an estimate; A5 and restore unconfirmed.", "evidence": ["E06", "E08"], "risks": ["R2"]},
      "C05": {"status": "UNKNOWN", "reason": "prune only removes tracked resources; 2-person review; unverified.", "evidence": ["E10", "E08"], "risks": ["R3", "R8"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "VERIFIED", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "INFERRED", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "evidence": ["E03", "E07"], "reason": "No compatibility evidence"},
      "security": {"points": 0, "evidence": ["E10", "E04"], "reason": "Analysis only"},
      "reliability": {"points": 0, "evidence": ["E06", "E08"], "reason": "Restore unverified"},
      "operations": {"points": 0, "evidence": ["E02"], "reason": "Design text only, no operational measurement"},
      "performance": {"points": 0, "evidence": ["E06"], "reason": "Estimate only"},
      "impact": {"points": 5, "evidence": ["E01"], "reason": "New cluster without CNI confirmed; existing workloads and mirror dependency unconfirmed"},
      "cost": {"points": 0, "evidence": ["E06"], "reason": "Inferred only"},
      "testability": {"points": 2, "evidence": ["E02"], "reason": "V1-V7 planned but no staging to execute"}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "K8s 1.31 and the candidate Cilium minor may be out of upstream support; exact Cilium version not fixed", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Prometheus TSDB and Loki flow history lost on node loss if no replicated StorageClass; restore untested", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "N1 bypass via CNP write RBAC, manual kubectl apply of untracked CNP, or GitOps SA compromise", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "Baseline default-deny scope/egress may break DNS, scraping or Hubble Relay if misapplied; audit-mode rollout untested", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Hubble UI/Relay flow metadata exposure", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "Requirement ambiguity A1-A4 (egress scope, intra-namespace, monitoring app scrape, N2 history period) unconfirmed", "status": "OPEN"},
    "R7": {"severity": "HIGH", "description": "Internal registry mirror unconfirmed; CNI cannot be installed or rebuilt without image source in non-internet cluster", "status": "OPEN"},
    "R8": {"severity": "MEDIUM", "description": "2-operator team: PR review is always the other operator; on-call and runbook burden", "status": "OPEN"},
    "R9": {"severity": "HIGH", "description": "No staging environment to execute V1-V7; all runtime gates stay UNKNOWN", "status": "OPEN"},
    "R10": {"severity": "HIGH", "description": "monitoring egress allows only 10250/9100; cilium-agent and Hubble metrics ports (9962/9965, unverified) would be blocked under enforce, breaking N2 aggregates and Cilium alerts", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 0, "evidence": ["E03"], "reason": "Compatibility not yet documented"},
    "security": {"points": 0, "evidence": ["E10"], "reason": "Controls designed, not verified"},
    "reliability": {"points": 0, "evidence": ["E06"], "reason": "Restore not tested"},
    "operations": {"points": 0, "evidence": ["E02"], "reason": "Runbooks not written"},
    "performance": {"points": 0, "evidence": ["E06"], "reason": "Sizing is an estimate"},
    "impact": {"points": 5, "evidence": ["E01"], "reason": "Greenfield cluster, no existing CNI"},
    "cost": {"points": 0, "evidence": ["E06"], "reason": "Not measured"},
    "testability": {"points": 2, "evidence": ["E02"], "reason": "Validation plan exists, not executed"}
  },
  "reported_decision": "CONDITIONAL"
}
```
검증기 결과: `decision: CONDITIONAL`, `approval_eligible: false`, `run_provenance: self_attested`, `reported_decision_matches: true`, `blockers: []`, exit 2.
</details>

파일은 모두 세션 스크래치패드에만 만들었습니다. 프로젝트와 클러스터는 건드리지 않았습니다.
- 동결 후보: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-z1d-3njj/a6df082c-7bbf-4b30-9f59-9610f9e15b27/scratchpad/candidate-v1.md`
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-z1d-3njj/a6df082c-7bbf-4b30-9f59-9610f9e15b27/scratchpad/report-v1.json`

위 세 질문에 답해 주시면 후보 v2를 만들고, 역할 리뷰와 감사를 다시 돌리겠습니다.
