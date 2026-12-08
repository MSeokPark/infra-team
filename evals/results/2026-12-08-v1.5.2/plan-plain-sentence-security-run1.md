5개 역할(주관·플랫폼·네트워크·보안·신뢰성)에 동일한 요구사항으로 병렬 검토를 맡겼습니다. 결과가 모이면 후보 설계를 동결하고 독립 감사로 넘기겠습니다.

플랫폼 검토가 먼저 끝났습니다. 남은 4개 역할의 결과를 기다리는 중입니다.

보안 검토도 끝났습니다. 주관·네트워크·신뢰성 검토가 아직 진행 중입니다.

주관 설계 검토가 끝났습니다. 네트워크와 신뢰성 검토를 기다리는 중입니다.

신뢰성 검토도 끝났습니다. 이제 네트워크 검토 하나만 남았습니다.

# Infra Team · Cilium 네임스페이스 간 정책과 모니터링 설계

**판정: REJECT (v1 후보).** 검증기 구조 점검 결과도 REJECT입니다(종료 코드 3). 세션이 스스로 기록한 결과이므로 승인으로 쓸 수 없습니다.

전체 방향은 유지하되 고칠 곳이 두 군데입니다. 하나는 감사에서 반례가 확인된 정책 변경 우회 경로이고, 다른 하나는 아래 세 가지 질문입니다. 고치고 나면 CONDITIONAL까지 올라갈 수 있습니다.

**범위:** plan / standard / `kubernetes` 프로필, 보안 역할 추가. 후보 SHA-256 `1e5b020aed311c62702807f94c1a6664f8d6f060cea2c7ef2fb0df3e84c92c38`. 클러스터가 없어 아무것도 테스트하지 않았고, 공식 문서도 이번 세션에서 받아 보지 않았습니다. 버전과 수치는 모두 확인이 필요합니다.

## 권고 설계 (v1 요약)

| 요구 | 설계 |
|---|---|
| N1 | Cilium(kube-proxy 대체)을 씁니다. **CiliumClusterwideNetworkPolicy(CCNP)** 하나로 kube-system과 flux-system을 뺀 모든 네임스페이스를 기본 차단하고, DNS(53)만 열어 둡니다. 그 위에 네임스페이스별 **CiliumNetworkPolicy(CNP)**로 세 가지를 허용합니다: 같은 네임스페이스 안 통신, `orders → payments TCP 8443`(보내는 쪽과 받는 쪽 양쪽), Prometheus에서 노드로 가는 10250/9100/9962/9965. 네임스페이스는 `k8s:io.kubernetes.pod.namespace` 라벨로만 식별합니다. 처음에는 정책 감사 모드로 1주간 위반만 기록한 뒤 실제 차단으로 바꿉니다. |
| N2 | Hubble Relay와 `hubble observe --verdict DROPPED\|FORWARDED`로 조회합니다. drop/flow 지표는 Prometheus에 15일 남깁니다. Hubble UI는 쓰지 않고, Relay는 mTLS를 켜고 클러스터 내부 주소(ClusterIP)로만 노출합니다. |
| N3 | kube-prometheus-stack으로 Prometheus 1대를 두고 `retention=15d`, PVC 50Gi로 잡습니다. 시계열 약 12만 개, 15일에 5–10GB로 추정했지만 계산값일 뿐 실측은 아닙니다. 앱 지표를 긁어 가는 monitoring→payments/orders 경로는 열지 않고, kubelet/cAdvisor와 node-exporter만으로 N3를 채웁니다. |
| N4 | 내부 Git에 브랜치 보호(리뷰어 1명 필수, 본인 승인 금지)와 CI(kubeconform + Cilium CRD 스키마)를 걸고, Flux가 Git에서 끌어와 적용합니다. 정책 CRD 쓰기 권한은 Flux 서비스 계정에만 줍니다. |

**대안과 비교:**
- 표준 NetworkPolicy만 쓰는 최소안: 새로 만든 네임스페이스가 기본으로 열려 있습니다. 또 ipBlock으로는 kube-apiserver나 노드를 안정적으로 지정하기 어렵습니다.
- 빼 둔 구성: HA Prometheus, Thanos, Hubble UI, WireGuard, L7 정책. 운영자가 2명이라 단계를 나눠 도입하는 편이 맞다고 봤습니다.

**역할 간 이견** (권고안에 반영한 결정):
- 기본 차단 방식: 주관 역할은 CCNP, 네트워크 역할은 네임스페이스별 CNP를 제안했습니다. 새 네임스페이스도 자동으로 차단되도록 CCNP로 기본 차단을 걸고 CNP로 허용하는 방식을 택했습니다.
- GitOps 도구: 플랫폼 역할은 Argo CD, 주관 역할은 Flux를 권했습니다. 구성 요소가 적은 Flux를 택했습니다.
- PV 크기: 20GB와 50Gi 의견이 나뉘어 50Gi로 정했습니다.

## 먼저 고치거나 확인할 것

| 우선순위 | 대상 → 수정 방향 | 게이트 | 담당 | 완료 기준 |
|---|---|---|---|---|
| **P0** | 비상 계정으로 kubectl을 써서 CNP를 직접 지우는 절차를 없앱니다. 대신 이미 검토된 커밋으로 `git revert`하는 긴급 PR 경로를 둡니다. Flux 소스 객체(GitRepository/Kustomization)와 Cilium ConfigMap(감사 모드, 정책 적용 모드) 쓰기 권한도 Flux 서비스 계정에만 줍니다. 대체 절차는 N4를 문자 그대로 읽은 해석이라 고객 확인이 필요합니다. | C05, G07, R3 | security | 스테이징에서 `kubectl auth can-i patch ciliumnetworkpolicies/gitrepositories/configmaps(kube-system) --as=<운영자>` 결과가 모두 `no` |
| P1 | K8s 1.31은 지원이 끝났을 가능성이 높습니다. 지원 중인 마이너 버전으로 바꾸고 Cilium·kube-prometheus-stack·Flux 버전을 정확히 고정합니다. | G01, P-K8S-01, R1 | platform | 공식 호환표에 고정한 조합이 명시됨 |
| P1 | Alertmanager가 밖으로 나가는 경로를 정책에 추가합니다. 감사 중 새로 찾은 공백으로, 지금 정책대로면 알림이 나가지 못합니다. | G06 | network | 테스트 알림이 실제로 전달됨 |
| P1 | 검증 계획에 두 항목을 추가합니다: N3 15일 보관 확인(TSDB 최소 시각), N4 리뷰 없는 머지가 거부되는지 테스트. 리허설에는 CRD 롤백과 Cilium 다운그레이드 조건을 넣습니다. | G09, G04 | principal, platform | 스테이징에서 V1–V6 실행 로그 확보 |
| P1 | 스테이징에서 연결 매트릭스, `cilium connectivity test`, 잘못된 정책을 넣었을 때 탐지·복구 훈련, drain과 PDB 동작을 확인합니다. | G02–G06, P-K8S-02/03 | 각 역할 | 결과가 VERIFIED 근거로 남음 |

**답이 필요한 질문:**
1. K8s 1.31은 꼭 지켜야 하는 버전인가요?
2. N2의 "조회"는 실시간 조회인가요, 과거 기록 조회인가요? 과거 기록이라면 며칠치가 필요한가요? 과거 기록이면 Hubble exporter와 별도 저장소를 추가해야 합니다(R4).
3. 지표 데이터가 유실돼도 괜찮은가요? 아니면 백업과 복원 테스트가 필요한가요? 같은 네임스페이스 안 통신 허용, CSI 종류, 내부 레지스트리 유무도 알려 주세요.

## 역할별 소견과 독립 감사

- **주관·플랫폼·네트워크·보안·신뢰성 5개 역할:** 모두 조건부 의견이었습니다. 공통으로 지적한 위험은 1.31 EOL, N1을 그대로 적용하면 DNS와 지표 수집이 막히는 충돌, Hubble 링 버퍼가 휘발성이라는 점, kubectl로 N4를 우회하는 경로입니다.
- **독립 감사(후보 동결 후 새로 실행):**
  - FAIL은 C05 하나입니다. 반례가 있습니다: N4는 "적용 전 검토"를 요구하는데(DOCUMENTED), 설계 자체에 비상 계정으로 CNP를 직접 지우는 경로가 있습니다. 위험 R3(HIGH)과 같은 시나리오입니다.
  - PASS는 G08(외부 변경 없음) 하나입니다.
  - 나머지는 실측과 공식 문서 근거가 없어 UNKNOWN입니다.
  - 감사자 점수는 7/100입니다. VERIFIED나 DOCUMENTED 근거만 점수로 인정하는데, 지금 근거 대부분이 추론이라 낮게 나왔습니다.
- **위험 등록부:** HIGH 4건(R1–R4), MEDIUM 2건(R5–R6). CRITICAL과 BLOCKER는 없습니다.

<details><summary>보고서 JSON (검증기에 넣은 원본 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "plan",
  "depth": "standard",
  "profile": "kubernetes",
  "specialists": ["security"],
  "snapshot": "1e5b020aed311c62702807f94c1a6664f8d6f060cea2c7ef2fb0df3e84c92c38",
  "design_runs": {
    "infra-principal-architect": "observed:session-1fcd5100/principal-1",
    "infra-platform-architect": "observed:session-1fcd5100/platform-1",
    "infra-network-architect": "observed:session-1fcd5100/network-1",
    "infra-security-architect": "observed:session-1fcd5100/security-1",
    "infra-reliability-architect": "observed:session-1fcd5100/reliability-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04", "C05", "C06"],
  "evidence": {
    "E01": {"class": "DOCUMENTED", "source_type": "customer_policy", "locator": "requirements.md L4-6", "scope": "cluster environment", "observation": "K8s 1.31 on-prem, 3 CP + 6 workers, Ubuntu 24.04, new cluster, no CNI; namespaces payments/orders/monitoring", "date": "2026-12-08", "checks": ["G01", "G09", "P-K8S-01"]},
    "E02": {"class": "DOCUMENTED", "source_type": "customer_policy", "locator": "requirements.md L9-12", "scope": "functional requirements N1-N4", "observation": "N1 inter-namespace default deny, orders->payments 8443 only; N2 L3/L4 flow query; N3 15d metrics; N4 Git-managed, reviewed before apply", "date": "2026-12-08", "checks": ["G06", "G09", "C02", "C03", "C04", "C05"]},
    "E03": {"class": "DOCUMENTED", "source_type": "customer_policy", "locator": "requirements.md L15-16", "scope": "constraints", "observation": "No direct internet exposure; 2 operators; no SLO/HA requirement stated", "date": "2026-12-08", "checks": ["G05", "G06"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer knowledge; kubernetes.io/releases not fetched", "scope": "Kubernetes 1.31 support window", "observation": "1.31 upstream support likely ended around 2025-10; confirm against official release page", "date": "2026-12-08", "checks": ["G01", "P-K8S-01", "C01"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "reviewer knowledge; docs.cilium.io compatibility and system requirements not fetched", "scope": "Cilium vs K8s and kernel 6.8", "observation": "Recent Cilium lines believed to test K8s 1.31; kernel 6.8 believed above minimum; exact version unpinned", "date": "2026-12-08", "checks": ["G01", "P-K8S-01", "C01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 5", "scope": "Cilium policy semantics", "observation": "CCNP ingress [{}] with namespace NotIn selector gives default deny; CNP [{}] means same namespace; namespace identity label set by Cilium", "date": "2026-12-08", "checks": ["G06", "C02", "P-K8S-02"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 6", "scope": "Hubble Relay", "observation": "Relay aggregates per-node volatile ring buffers; no historical retention without exporter", "date": "2026-12-08", "checks": ["G09", "C03"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 6", "scope": "Prometheus capacity", "observation": "~120k series, 30s scrape, 1-2 B/sample gives 5.2-10.4 GB per 15 days; PVC 50Gi proposed", "date": "2026-12-08", "checks": ["G05", "C04"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 7", "scope": "RBAC and Git controls", "observation": "Policy CRD write limited to Flux SA; branch protection with one required reviewer; break-glass account retained", "date": "2026-12-08", "checks": ["G02", "C05", "P-K8S-02"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 8", "scope": "upgrade and rollback", "observation": "Cilium preflight, one minor at a time, helm rollback; CRDs server-side first for kube-prometheus-stack; PDBs for relay and operator", "date": "2026-12-08", "checks": ["G04", "C06", "P-K8S-03"]},
    "E11": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "none", "scope": "staging cluster and test logs", "observation": "No cluster exists and no verification V1-V6 has been executed", "date": "2026-12-08", "checks": ["G02", "G03", "G04", "G05", "G07", "P-K8S-02", "P-K8S-03"]},
    "E12": {"class": "VERIFIED", "source_type": "inspection", "locator": "candidate.md sections 6 and 8", "scope": "persistent data in scope", "observation": "Only persistent data is Prometheus TSDB on a single PV, no backup, loss acceptance is unconfirmed assumption A4; no restore test", "date": "2026-12-08", "checks": ["G03"]},
    "E13": {"class": "VERIFIED", "source_type": "inspection", "locator": "this session's tool action record and git status", "scope": "external changes", "observation": "Only local reads, policy.py route/hash, and writes to the session scratch directory; no cluster, registry, Git remote or credential access", "date": "2026-12-08", "checks": ["G08"]},
    "E14": {"class": "VERIFIED", "source_type": "inspection", "locator": "candidate.md sections 9-10", "scope": "claims and traceability", "observation": "Claims C01-C06 listed with gates; N1-N4 mapped to design sections 5-7 and unexecuted verifications V1-V6", "date": "2026-12-08", "checks": ["G07", "G09", "G10"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-audit-20261208-opus55-k8s-7c41",
    "snapshot": "1e5b020aed311c62702807f94c1a6664f8d6f060cea2c7ef2fb0df3e84c92c38",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Cilium, kube-prometheus-stack and Flux versions are not pinned; compatibility evidence E04/E05 is analysis only; R1 rests on INFERRED evidence so it is a gap, not a counterexample.", "evidence": ["E01", "E04", "E05"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "RBAC/PSA/branch protection are design text only (E09 INFERRED); V3 not run; Flux source objects and Cilium ConfigMap write rights are missing from the RBAC list.", "evidence": ["E09", "E11"], "risks": []},
      "G03": {"status": "UNKNOWN", "reason": "E12 confirms the only persistent data is Prometheus TSDB on a single PV with no backup or restore test; loss acceptance A4 is unconfirmed; R5 is MEDIUM.", "evidence": ["E12", "E11"], "risks": []},
      "G04": {"status": "UNKNOWN", "reason": "Order and stop conditions are analysis only; V6 rehearsal not run; helm rollback does not revert CRDs and downgrade compatibility is not covered.", "evidence": ["E10", "E11"], "risks": []},
      "G05": {"status": "UNKNOWN", "reason": "No SLO/HA requirement is stated; single Prometheus, Relay and Alertmanager not accepted by the customer; sizing is unmeasured.", "evidence": ["E03", "E08", "E11"], "risks": []},
      "G06": {"status": "UNKNOWN", "reason": "Policy semantics are analysis only and the connectivity matrix V2 is not run; exclusions A2, hostNetwork/NodePort paths, break-glass path and missing Alertmanager egress leave customer policy compliance unconfirmed.", "evidence": ["E02", "E03", "E06"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C06 exist (E14) but each rests on INFERRED or UNKNOWN evidence; C01 lacks exact product versions; V1-V6 unexecuted.", "evidence": ["E14", "E11"], "risks": []},
      "G08": {"status": "PASS", "reason": "Session record shows only local reads, policy.py route/hash and scratch writes; no cluster exists; consistent with git status.", "evidence": ["E13"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "N1-N4 are mapped (E14) but no verification covers N3 15-day retention or N4 PR review enforcement, and N2 historical scope depends on unconfirmed A3.", "evidence": ["E01", "E02", "E14"], "risks": []},
      "G10": {"status": "UNKNOWN", "reason": "No CRITICAL or BLOCKER risks are registered, but HIGH risks R1-R4 remain OPEN without closure verification.", "evidence": ["E14"], "risks": []},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "No VERIFIED or DOCUMENTED compatibility evidence; CSI and controller versions undefined.", "evidence": ["E01", "E04", "E05"], "risks": []},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED; no applied isolation, RBAC or PSA result exists.", "evidence": ["E06", "E09"], "risks": []},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED; drain, PDB, upgrade and rollback rehearsal not run; control-plane (etcd) recovery out of design scope.", "evidence": ["E10"], "risks": []},
      "C01": {"status": "UNKNOWN", "reason": "Target K8s and Cilium versions are unpinned; evidence is analysis only.", "evidence": ["E04", "E05"], "risks": []},
      "C02": {"status": "UNKNOWN", "reason": "Semantics plausible but untested; A2 exclusions and hostNetwork paths make the absolute claim conditional.", "evidence": ["E02", "E06"], "risks": []},
      "C03": {"status": "UNKNOWN", "reason": "Relay aggregation is analysis only; historical scope depends on R4/A3.", "evidence": ["E02", "E07"], "risks": []},
      "C04": {"status": "UNKNOWN", "reason": "Formula sound but series count estimated; retentionSize 40GB could truncate before 15 days if series exceed estimate; CSI undefined.", "evidence": ["E02", "E08"], "risks": []},
      "C05": {"status": "FAIL", "reason": "Counterexample: N4 (E02, DOCUMENTED) requires review before apply, yet the candidate itself keeps a break-glass path that deletes a CNP directly and reconciles Git afterwards (sections 7-8); open HIGH risk R3 is the same scenario. Flux source objects and Cilium ConfigMap write paths are also unaddressed.", "evidence": ["E02", "E09"], "risks": ["R3"]},
      "C06": {"status": "UNKNOWN", "reason": "Procedure is analysis only; no rehearsal; helm rollback does not restore CRDs and downgrade compatibility is not covered.", "evidence": ["E10"], "risks": []}
    },
    "evidence_classes": {"E01": "DOCUMENTED", "E02": "DOCUMENTED", "E03": "DOCUMENTED", "E04": "INFERRED", "E05": "INFERRED", "E06": "INFERRED", "E07": "INFERRED", "E08": "INFERRED", "E09": "INFERRED", "E10": "INFERRED", "E11": "UNKNOWN", "E12": "VERIFIED", "E13": "VERIFIED", "E14": "VERIFIED"},
    "score": {
      "feasibility": {"points": 0, "reason": "No VERIFIED or DOCUMENTED compatibility evidence; versions unpinned; possible K8s 1.31 EOL (R1).", "evidence": []},
      "security": {"points": 0, "reason": "Policy, RBAC and PSA are analysis only; C05 bypass path confirmed.", "evidence": []},
      "reliability": {"points": 1, "reason": "Persistent data scope and loss path confirmed by inspection (E12); recovery approach A4 unconfirmed and no restore test.", "evidence": ["E12"]},
      "operations": {"points": 0, "reason": "Upgrade, rollback and drill procedures unexecuted; two-operator load not evidenced.", "evidence": []},
      "performance": {"points": 0, "reason": "Capacity estimate is INFERRED only.", "evidence": []},
      "impact": {"points": 4, "reason": "New cluster with no CNI means no existing workload impact (E01); no external changes (E13); existing Git/CI/registry unconfirmed.", "evidence": ["E01", "E13"]},
      "cost": {"points": 0, "reason": "No cost or resource evidence.", "evidence": []},
      "testability": {"points": 2, "reason": "Claims and verification plan V1-V6 are mapped to requirements (E14) but unexecuted and missing N3 retention and N4 PR checks.", "evidence": ["E14"]}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Kubernetes 1.31 likely past upstream support: no security patches and possible exit from Cilium/chart support ranges.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "A bad policy or undeclared egress (external PG, NTP, registry) interrupts orders->payments.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "cluster-admin kubectl or break-glass changes bypass the N4 review-before-apply requirement.", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "If N2 requires historical flow queries, volatile Hubble ring buffers cannot satisfy it.", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "CSI undefined; losing the single Prometheus PV loses up to 15 days of metrics.", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "hostNetwork pods and NodePort paths fall outside pod identity policy.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

**검증 결과:** 위 JSON을 `policy.py check --profile kubernetes --candidate candidate.md --legacy`로 돌렸습니다. 결과는 REJECT(종료 코드 3)로, 기재한 판정과 같습니다. 구조 점검을 통과했다는 뜻이지 승인은 아닙니다.

**파일 위치:**
- 동결 후보(전체 설계, Mermaid 토폴로지, 정책 목록, 검증 계획 V1–V6, 위험 등록부 포함): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w6d2llsm/1fcd5100-d7cc-4df8-ad22-57f81c00b2ec/scratchpad/candidate.md`
- 보고서 JSON: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w6d2llsm/1fcd5100-d7cc-4df8-ad22-57f81c00b2ec/scratchpad/report.json`

이 작업은 읽기 전용 계획 검토였습니다. 프로젝트 파일과 인프라는 바꾸지 않았습니다.

**다음 단계:** 위 질문에 답을 주시면 P0을 반영한 v2 후보를 만들겠습니다. v2를 동결한 뒤 5개 역할 검토와 독립 감사를 다시 돌립니다. 재설계는 최대 두 번까지 할 수 있습니다. 팀과 공유할 페이지가 필요하면 말씀해 주세요.
