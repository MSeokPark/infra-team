다섯 리뷰어의 결과를 기다리고 있습니다. 모두 도착하면 종합하고, 후보안을 동결한 뒤 독립 감사를 진행하겠습니다.

Principal 리뷰가 도착했습니다. 나머지 네 리뷰어를 기다립니다.

Platform 리뷰가 도착했습니다. 아직 Network, Security, Reliability 리뷰를 기다리고 있습니다.

Security 리뷰가 도착했습니다. 남은 것은 Network와 Reliability 리뷰입니다.

Network 리뷰가 도착했습니다. 이제 Reliability 리뷰만 남았습니다.

# Infra Team · Cilium 네임스페이스 간 네트워크 보안 정책과 모니터링 설계

**판정: REJECT.** 검증기는 구조 검사를 통과했고 기재한 판정과 계산된 판정이 일치했습니다(`reported_decision_matches: true`). 승인은 아닙니다.

반려 사유는 설계 방향이 아닙니다. **요구사항에 스토리지(StorageClass/CSI)가 없어서** N3(지표 15일 보관)을 "PV로 충족"한다는 주장이 지금 설계로는 성립하지 않습니다. 그래서 G03, C04, G07이 FAIL로 판정됐습니다.

이 FAIL은 "정해지지 않았다"는 공백을 근거로 합니다. 설계 결함이 드러난 것은 아니어서 스킬의 보정 원칙으로 보면 UNKNOWN에 가깝다고 봅니다. 다만 감사자의 판정을 그대로 기록했습니다. 스토리지만 정해지면 해소되는 항목입니다.

**범위**
- 모드와 프로필: plan / standard / kubernetes (+security). Kubernetes 클러스터 설계라서 kubernetes 프로필을 골랐습니다.
- 후보안: v1, SHA-256 `a0a96b7602b363ed0ccd897d29347633e2717cd400c34ea4911b83589d715be8`
- 버전: Cilium, Flux, 차트 버전이 모두 정해지지 않았습니다.
- 실행한 것: 테스트와 인프라 접근은 하지 않았습니다. 파일을 읽고 설계만 했습니다.

## 권고 설계 (최소안 + Hubble + Flux)

| 대안 | 내용 | 판단 |
|---|---|---|
| 현행 | CNI 없음, 아직 운영 전인 클러스터 | 기준선 없음 |
| 최소안 | Cilium + 표준 NetworkPolicy + kube-prometheus-stack | **N2(흐름 조회) 미충족** |
| **권고안** | 최소안 + Hubble Relay/CLI + Hubble 지표 + Flux + RBAC/break-glass | N1~N4 충족 가능. 2인 운영에 맞는 최소 복잡도 |
| 확장안 | + Hubble UI, exporter→Loki, Thanos, WireGuard | 열린 요구사항이 정해질 때만 |

```mermaid
flowchart LR
  subgraph orders
    O[orders pods]
  end
  subgraph payments
    P[payments pods :8443]
  end
  subgraph kube-system
    DNS[kube-dns :53]
    CA[cilium-agent + Hubble]
  end
  subgraph monitoring
    PR[Prometheus 15d] --> PV[(PV: StorageClass 미정)]
    HR[Hubble Relay]
  end
  O -- TCP 8443 허용 --> P
  P -. 그 외 전부 DROPPED .-> O
  O & P -- UDP/TCP 53 --> DNS
  PR -- scrape --> O & P & CA
  CA -- flows --> HR
  Git[(정책 Git repo)] -- PR 리뷰 후 --> Flux --> CNP[CNP / NetworkPolicy]
```

**1. Cilium**
- 설치: kubeadm을 `--skip-phases=addon/kube-proxy`로 실행하고, Cilium은 Helm CLI로 부트스트랩합니다.
- 설정: `kubeProxyReplacement=true`, operator 2개, `policyEnforcementMode=default`, Hubble Relay(ClusterIP, mTLS)
- 관리 이관: 설치 후 Flux가 같은 release와 values로 넘겨받습니다. **Cilium 리소스는 prune을 끕니다.** GitOps가 CNI를 지우면 Flux 자신도 네트워크를 잃어 스스로 복구할 수 없습니다.

**2. 정책 (N1)**
payments와 orders에 각각 적용합니다.

```yaml
# 기본 차단 (표준 NetworkPolicy)
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: default-deny, namespace: payments}
spec: {podSelector: {}, policyTypes: [Ingress, Egress]}
---
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata: {name: allow, namespace: payments}
spec:
  endpointSelector: {}
  egress:
  - toEndpoints: [{matchLabels: {k8s:io.kubernetes.pod.namespace: kube-system, k8s:k8s-app: kube-dns}}]
    toPorts: [{ports: [{port: "53", protocol: UDP}, {port: "53", protocol: TCP}]}]
  ingress:
  - fromEndpoints: [{matchLabels: {k8s:io.kubernetes.pod.namespace: orders}}]
    toPorts: [{ports: [{port: "8443", protocol: TCP}]}]
  - fromEndpoints: [{matchLabels: {k8s:io.kubernetes.pod.namespace: monitoring, app.kubernetes.io/name: prometheus}}]
    toPorts: [{ports: [{port: "<metrics-port>", protocol: TCP}]}]
# orders 쪽: DNS egress는 같고, payments:8443 egress를 추가합니다
```

- 네임스페이스는 Cilium이 붙이는 `k8s:io.kubernetes.pod.namespace` 레이블로만 고릅니다. 사람이 붙인 레이블은 바뀔 수 있어 정책을 우회하는 통로가 됩니다.
- **deny 정책과 DNS/scrape 허용 정책은 같은 커밋에 넣습니다.** 따로 적용되면 이름 해석이 실패해 바로 장애가 납니다.
- 롤아웃 순서: `policyAuditMode` 관찰 → orders 강제 → payments 강제

**3. 흐름 조회 (N2)**
- `hubble observe --namespace payments --verdict DROPPED`로 허용/차단 흐름을 조회합니다.
- 추세는 `hubble_drop_total`과 `hubble_policy_verdicts_total` 지표로 15일 보관합니다.
- Hubble의 원시 흐름은 노드 메모리 링버퍼에만 있어 사후 조회가 안 됩니다. 이력이 필요하면 exporter를 추가합니다.

**4. 지표 (N3)**
- kube-prometheus-stack에 `retention: 15d`와 `retentionSize`를 설정합니다.
- PV는 **50GiB 이상**으로 추정합니다. 계산 근거는 150k~300k series, 30초 수집 간격, 샘플당 약 1.5B이며, 추론입니다.

**5. 변경 관리 (N4)**
- 평시에는 정책 리소스와 namespaces에 쓰기 권한을 Flux SA만 갖습니다. 운영자 계정은 read-only입니다.
- break-glass 권한은 평소 바인딩하지 않고, 필요할 때만 시한부로 바인딩합니다.
- apiserver audit 로그는 클러스터 밖에 보관합니다.
- 긴급 변경 절차: `flux suspend` → kubectl 적용 → 24시간 안에 PR → resume. suspend가 4시간을 넘으면 경고, 20시간을 넘으면 critical 알림을 보냅니다.
- branch protection으로 작성자 본인의 승인을 막습니다.

**6. 기타**
- 차트와 이미지는 내부 레지스트리에 digest로 고정해 미러링합니다. 클러스터가 인터넷에 노출되지 않기 때문입니다.
- PSA는 payments/orders에 `restricted`를 적용합니다. node-exporter는 별도 네임스페이스에 `privileged`로 둡니다.

## 먼저 정할 것과 검증할 것

| 우선순위 | 대상과 조치 | 게이트 | 담당 | 완료 기준 |
|---|---|---|---|---|
| **P0** | StorageClass/CSI 선택, TSDB 백업·복원 방안 | G03, C04 | Reliability | PVC Bound. Prometheus 노드 drain/poweroff 후 과거 데이터 유지 또는 복원 확인 |
| **P0** | 15일 보관이 필수인지 best-effort인지 결정 | G03, G05 | Principal + 요청자 | 필수면 replica 2 + 복제형 CSI, best-effort면 데이터 손실 허용을 문서화 |
| P1 | **K8s 1.31 고정 사유 확인.** 1.31은 upstream EOL로 보입니다(미확인). 지원 중인 minor를 검토하고, Cilium minor와 호환표를 직접 확인 | G01, P-K8S-01 | Platform | 공식 호환표에 정확한 조합이 있음 |
| P1 | staging에서 연결 매트릭스 실행 | G06, C02 | Network | orders→payments:8443만 FORWARDED, 나머지는 DROPPED, DNS/scrape 정상 |
| P1 | RBAC 확인 | G02, P-K8S-02 | Security | `kubectl auth can-i patch cnp/namespaces --as=<operator>`가 `no`, audit 이벤트 기록 |
| P1 | 긴급 변경 리허설: suspend→kubectl→PR→resume | C05 | Security/Reliability | self-heal로 되돌려지지 않고, drift 알림이 발생 |

**중단 및 롤백 조건**
- 중단: 예상하지 못한 DROPPED, DNS 오류, scrape target DOWN 중 하나라도 나오면 멈춥니다.
- 롤백: `git revert`와 `flux reconcile`. Flux가 고장 나면 break-glass로 `kubectl delete cnp/netpol`을 쓰고, 24시간 안에 Git에 반영합니다.

**답이 필요한 열린 요구사항**
1. N2의 "조회"는 사고 직후 확인용입니까, 기간을 정해 남기는 감사 이력입니까? 감사 이력이면 exporter와 Loki가 필요합니다.
2. monitoring 네임스페이스에도 기본 차단을 적용합니까?
3. 같은 네임스페이스 안의 통신은 허용합니까?
4. 8443 구간을 암호화해야 합니까? 앱 TLS로 할지 WireGuard로 할지 정해야 합니다.
5. SLO와 RTO는 얼마입니까?
6. staging 환경이 있습니까?

## 역할별 소견과 독립 감사

| 검토자 | 핵심 소견 |
|---|---|
| Principal | 최소안으로는 N2를 충족하지 못해 Hubble Relay/CLI를 더하는 안을 권고. N2 이력 보관 기간이 열린 질문 |
| Platform | 1.31 EOL 가능성(HIGH), CSI 부재(HIGH), GitOps가 Cilium을 prune할 위험 |
| Network | DNS 규칙 누락은 즉시 장애로 이어짐(HIGH). `policyEnforcementMode=default` 권장. 원시 흐름 이력은 exporter가 있어야 남음 |
| Security | self-heal과 긴급 변경의 충돌, 운영자의 상시 cluster-admin, 레이블 위조 |
| Reliability | local-path를 쓰면 노드를 잃을 때 데이터도 잃음. page 알림 5개 이하, runbook 3개 |
| 감사(auditor-v1) | G03·C04 FAIL. 필수 UNKNOWN 15건, 점수 6/100. 근거 대부분이 문서를 직접 가져오지 않은 기억이라 등급 UNKNOWN/INFERRED |

**남아 있는 이견**
- 감사자는 다음 심각도 상향을 권고했습니다: R03 → CRITICAL, R06·R07 → HIGH, R02는 EOL이 확인되면 CRITICAL.
- 저는 R06·R07 상향에는 동의합니다. R03은 "미정"이라는 공백이어서 HIGH로 유지했습니다. 다음 버전 위험 목록에 반영하겠습니다.
- 감사자는 누락된 위험으로 staging 부재, TSDB 백업 부재, Hubble CLI 플래그가 버전에 따라 다르다는 점을 지적했습니다.

<details><summary>검증한 보고서 JSON (schema 1, --legacy, self-attested)</summary>

```json
{
  "schema_version": 1,
  "mode": "plan",
  "depth": "standard",
  "profile": "kubernetes",
  "specialists": ["security"],
  "snapshot": "a0a96b7602b363ed0ccd897d29347633e2717cd400c34ea4911b83589d715be8",
  "design_runs": {
    "infra-principal-architect": "review-principal-1",
    "infra-platform-architect": "review-platform-1",
    "infra-network-architect": "review-network-1",
    "infra-security-architect": "review-security-1",
    "infra-reliability-architect": "review-reliability-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04", "C05", "C06"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "requirements.md:1-16", "scope": "Requirements N1-N4, environment and constraints", "observation": "K8s 1.31, 3 CP + 6 workers, Ubuntu 24.04, no CNI; no Cilium/GitOps/chart versions, no StorageClass/CSI, no SLO stated", "date": "2026-12-08", "checks": ["G01", "G04", "G05", "G09", "C04", "C06"]},
    "E02": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/security/policy/language/", "scope": "CNP DNS egress, default-deny and namespace selector semantics", "observation": "Cited from reviewer recall; not fetched in this session; Cilium version not pinned", "date": "2026-12-08", "checks": ["G06", "G07", "C02"]},
    "E03": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/observability/hubble/", "scope": "Hubble Relay, hubble observe --verdict, flow exporter", "observation": "Cited from reviewer recall; not fetched; CLI flag support version-dependent", "date": "2026-12-08", "checks": ["G07", "C03"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/network/kubernetes/compatibility/", "scope": "Cilium to Kubernetes 1.31 compatibility", "observation": "Not fetched; Cilium minor not chosen", "date": "2026-12-08", "checks": ["G01", "G07", "P-K8S-01", "C01"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "https://kubernetes.io/releases/ (not fetched)", "scope": "Kubernetes 1.31 upstream support status as of 2026-12-08", "observation": "Reviewer recalls 1.31 EOL 2025-10-28; unconfirmed", "date": "2026-12-08", "checks": ["G01", "G07", "P-K8S-01", "C01"]},
    "E06": {"class": "VERIFIED", "source_type": "inspection", "locator": "requirements.md:1-16; candidate-v1.md sections 3 and 7 (O2)", "scope": "Persistent storage for Prometheus TSDB", "observation": "No StorageClass/CSI, backup or restore path defined in requirements or candidate", "date": "2026-12-08", "checks": ["G03", "P-K8S-01", "C04"]},
    "E07": {"class": "VERIFIED", "source_type": "inspection", "locator": "candidate-v1.md section 4", "scope": "Execution evidence for tests, restore, rollback, RBAC and connectivity matrix", "observation": "All validations listed as plans only; none executed; cluster does not exist yet", "date": "2026-12-08", "checks": ["G02", "G03", "G04", "G06", "G09", "G10", "P-K8S-02", "P-K8S-03", "C02", "C05", "C06"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "Claude Code session tool log (no exported location)", "scope": "External state changes during this review", "observation": "Only local reads and scratchpad writes; no kubectl/helm/infrastructure calls; stated, no log export", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "auditor-v1",
    "snapshot": "a0a96b7602b363ed0ccd897d29347633e2717cd400c34ea4911b83589d715be8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Cilium/Flux/chart versions unchosen; compatibility matrix not consulted", "evidence": ["E01", "E04", "E05"], "risks": ["R02"]},
      "G02": {"status": "UNKNOWN", "reason": "RBAC and break-glass designed only; no can-i checks", "evidence": ["E07"], "risks": ["R06"]},
      "G03": {"status": "FAIL", "reason": "Persistent Prometheus TSDB in scope but no StorageClass/CSI, backup, restore path or restore test (VERIFIED absence)", "evidence": ["E06", "E07"], "risks": ["R03"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback not rehearsed; staging assumed but not evidenced", "evidence": ["E01", "E07"], "risks": ["R07"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO or RTO defined", "evidence": ["E01"]},
      "G06": {"status": "UNKNOWN", "reason": "Policy semantics doc not consulted; connectivity matrix not run", "evidence": ["E02", "E07"], "risks": ["R01"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims listed but no version-pinned evidence", "evidence": ["E02", "E03", "E04", "E05"]},
      "G08": {"status": "UNKNOWN", "reason": "Session record only stated; no log location", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "N1-N4 mapped to claims but verifications not executed; N3 storage gap", "evidence": ["E01", "E07"], "risks": ["R03", "R04"]},
      "G10": {"status": "UNKNOWN", "reason": "No CRITICAL/BLOCKER registered; severities may be understated; none closed", "evidence": ["E07"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "CNI version and CSI not selected", "evidence": ["E04", "E05", "E06"], "risks": ["R02"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED; PSA, RBAC and isolation not applied", "evidence": ["E07"], "risks": ["R06"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Drain/PDB, control plane recovery and upgrade order unverified", "evidence": ["E07"], "risks": ["R07"]},
      "C01": {"status": "UNKNOWN", "reason": "Cilium minor not chosen; 1.31 EOL is recall only", "evidence": ["E04", "E05"], "risks": ["R02"]},
      "C02": {"status": "UNKNOWN", "reason": "Policy set plausible but semantics not documented and matrix not tested", "evidence": ["E02", "E07"], "risks": ["R01"]},
      "C03": {"status": "UNKNOWN", "reason": "Hubble docs not fetched; CLI flags version-dependent", "evidence": ["E03"], "risks": ["R05"]},
      "C04": {"status": "FAIL", "reason": "No StorageClass/CSI on a new cluster, so 15d on PV does not hold as designed", "evidence": ["E01", "E06"], "risks": ["R03"]},
      "C05": {"status": "UNKNOWN", "reason": "Flux suspend/resume and drift alerts untested", "evidence": ["E07"], "risks": ["R04", "R06"]},
      "C06": {"status": "UNKNOWN", "reason": "No staging or audit-mode execution evidence", "evidence": ["E01", "E07"], "risks": ["R01"]}
    },
    "evidence_classes": {"E01": "VERIFIED", "E02": "UNKNOWN", "E03": "UNKNOWN", "E04": "UNKNOWN", "E05": "INFERRED", "E06": "VERIFIED", "E07": "VERIFIED", "E08": "INFERRED"},
    "score": {
      "feasibility": {"points": 0, "reason": "Versions and compatibility unconfirmed", "evidence": ["E04"]},
      "security": {"points": 0, "reason": "Policy and RBAC unsupported by docs or tests", "evidence": ["E02", "E07"]},
      "reliability": {"points": 0, "reason": "No TSDB recovery path, no SLO", "evidence": ["E06"]},
      "operations": {"points": 0, "reason": "N4 procedure unverified", "evidence": ["E07"]},
      "performance": {"points": 0, "reason": "PV sizing inferred only", "evidence": ["E01"]},
      "impact": {"points": 5, "reason": "New cluster without CNI (E01); registry, VIP and Git impact not assessed", "evidence": ["E01"]},
      "cost": {"points": 0, "reason": "No evidence", "evidence": ["E01"]},
      "testability": {"points": 1, "reason": "Verification plan exists but nothing executed", "evidence": ["E07"]}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Default-deny applied without DNS/scrape allows breaks name resolution and observability (conditional; mitigated by same-commit and audit mode)", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "K8s 1.31 appears upstream EOL and may be outside supported Cilium minors (unconfirmed)", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "No StorageClass: PVC Pending leaves N3 unmet; local-path would lose metrics on node loss", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "Emergency change reverted by GitOps self-heal or left uncommitted, violating N4", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "Hubble ring buffer is not durable; raw flows not queryable after the fact", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "Standing cluster-admin lets operators bypass GitOps and audit, or widen policy via labels", "status": "OPEN"},
    "R07": {"severity": "MEDIUM", "description": "GitOps prune/reconfigure of Cilium removes CNI and Flux cannot self-recover", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```

검증기 결과: exit 3. `decision: REJECT`, `structural_decision: REJECT`, `approval_eligible: false`, `run_provenance: self_attested`. 검사 결과는 G03, G07, C04가 FAIL이고 나머지는 UNKNOWN입니다. 점수는 6점입니다.
</details>

**다음 단계:** 위 P0 두 가지(스토리지 선택, 15일 보관의 성격)와 열린 요구사항에 답해 주시면 v2 후보안을 만들어 다시 리뷰하고 감사하겠습니다. 재설계는 두 번까지 할 수 있습니다.

작업 파일은 scratchpad에 있습니다.
- 후보안: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-0b9qgxu0/c62bc9ea-64ef-4e08-a911-e783beb82595/scratchpad/candidate-v1.md`
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-0b9qgxu0/c62bc9ea-64ef-4e08-a911-e783beb82595/scratchpad/report-v1.json`

팀에 공유하실 거라면 이 설계를 공유용 페이지로도 정리해 드릴 수 있습니다.
