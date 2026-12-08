# Infra Team 결과: Cilium 기반 네임스페이스 간 네트워크 보안과 모니터링 설계

**판정: CONDITIONAL (잠정).** 검증기 구조 검사는 통과했지만 승인은 아닙니다. 검증기는 exit 2(CONDITIONAL)를 반환했고, Claude Code 보고서는 자체 증명(self-attested)이라 CONDITIONAL이 상한입니다.

**범위:** plan / standard / **kubernetes 프로필**(요청이 K8s 플랫폼 설계라서 적용). 네트워크 보안이 중심이라 `--with security`를 추가했습니다. 후보 SHA-256은 `452cb263585a51974e5fa5716459a2364b68eeeed095ffee4bfb908ccbd77917`입니다.

## 가장 먼저 결정할 것: Kubernetes 1.31은 이미 EOL입니다

kubernetes.io/releases 공식 문서를 오늘 조회했습니다. 1.31은 "End-of-Life Releases" 절에 있고(2025-11-11), 보안 업데이트를 더 받지 못합니다. 현재 지원되는 minor는 1.35, 1.36, 1.37입니다.

신규 클러스터이므로 **1.36.x(EOL 2027-06-28)로 시작하기를 권고**합니다. 다만 요구사항을 바꾸는 일이라 승인이 필요합니다. 1.31이 계약상 반드시 유지해야 하는 버전이라면 G01이 FAIL이 되고 설계를 다시 해야 합니다.

Cilium 호환 표와 커널 요구사항 문서는 WebFetch 권한이 거부되어 읽지 못했습니다. 그래서 Cilium 버전은 아직 미정(UNKNOWN)입니다.

## 권고 설계 (후보 v1)

| 영역 | 설계 |
|---|---|
| CNI | Cilium(Helm): VXLAN 터널, `cluster-pool` IPAM, **kube-proxy 유지**(KPR 미사용), `policyEnforcementMode=default`, operator 2개, 이미지 digest 고정과 내부 레지스트리 미러 |
| N1 정책 | ns별 `baseline-same-ns` CNP(같은 ns와 kube-dns 53만 허용) → 양방향 default-deny. 여기에 payments ingress ← orders:8443, orders egress → payments:8443 짝 정책을 둡니다. monitoring은 앱 파드 대신 `host`/`remote-node`(10250, 9100, 9962/9965)와 `kube-apiserver`만 허용합니다 |
| N2 흐름 조회 | Hubble Relay와 CLI(`hubble observe --verdict DROPPED ...`), Hubble 메트릭 `drop/flow/policy`(namespace 라벨까지만). DROPPED/AUDIT 이력은 Hubble exporter 파일로 남깁니다. UI는 ClusterIP로만 둡니다 |
| N3 지표 | kube-prometheus-stack: Prometheus 2 replica, anti-affinity, 로컬 PV 100Gi, `retention=15d`. 15일 용량은 약 35GB로 추정하고 실측 후 다시 계산합니다 |
| N4 변경 관리 | 보호 브랜치(승인 1명, 관리자 우회 금지), CODEOWNERS, CI(kubeconform, conftest, 스테이징 dry-run과 연결 매트릭스) → Argo CD. ValidatingAdmissionPolicy로 정책 CRD 쓰기를 GitOps SA와 break-glass 그룹에만 허용합니다 |
| 격리 강화 | payments/orders는 PSA `restricted`. node-exporter는 hostNetwork가 필요하므로 별도 ns `monitoring-node`에 둡니다(4번째 ns가 되므로 승인 필요). apiserver audit 로그를 켭니다 |

대안 비교:
- **CNI를 설치하지 않은 현행:** 파드 네트워크 자체가 없어 기각합니다.
- **최소안(표준 NetworkPolicy CNI + Flux):** N2의 흐름 조회를 해당 CNI 버전이 지원하는지에 따라 달라지며, 지원이 확인되면 가능합니다.
- **권고안:** N2를 확실히 충족합니다. 대신 KPR, L7, UI 외부 노출은 빼서 운영 2명이 감당할 수 있는 복잡도로 제한했습니다.

## 독립 감사 결과

확정된 FAIL은 0건입니다. 필수 항목 UNKNOWN은 G01–G10과 P-K8S-01~03이고, CONTRADICTED 근거는 없습니다. 감사자 점수는 **12/100**인데, 결함이 입증돼서가 아니라 실측과 문서 근거가 없기 때문입니다.

감사자가 찾은 설계 보완점(v2에 반영 필요):
1. **Cilium 롤백 경로 모순:** Argo CD로 관리하면 Helm release 이력이 없을 수 있어 `helm rollback`이 성립하지 않을 수 있습니다. **CNI 부트스트랩 순서**(Helm CLI로 먼저 설치하고 Argo CD가 넘겨받는 방식)도 정의되지 않았습니다.
2. CI 규칙이 CCNP의 `endpointSelector: {}`를 막지 않아 argocd까지 차단될 수 있습니다.
3. VAP 허용 목록과 break-glass admin 신원이 일치하는지 명시되지 않았습니다.
4. Cilium은 로컬 host 트래픽을 기본 허용하므로, 같은 노드의 hostNetwork 파드가 payments에 닿을 수 있는지 확인이 필요합니다.
5. N2 허용 흐름의 이력이 남지 않고, exporter 파일은 노드에만 있어 중앙에서 조회할 수 없습니다.
6. `retentionSize=80GB`이면 15일이 되기 전에 데이터가 잘릴 수 있습니다.
7. "etcd 기본 백업"이라고 적었지만 근거가 없습니다.

역할 간 이견:
- **GitOps 도구:** platform은 단순한 Flux를, security는 orphan 탐지가 되는 Argo CD를 선호했습니다. 후보는 Argo CD를 택했습니다.
- **reliability R1 심각도:** reliability는 "정책 오배포가 복구 경로를 차단"하는 위험을 CRITICAL로 냈습니다. 조건부 위험이고 후보에 완화책이 있어 HIGH로 조정했습니다.

## 먼저 할 일

| 우선순위 | 대상과 조치 | 게이트 | 담당 | 완료 기준 |
|---|---|---|---|---|
| P1 | K8s minor 변경(1.31 → 1.36) 승인. Cilium 호환 표와 지원 기간 조회, 노드 `uname -r` 확인 | G01, P-K8S-01 | 고객, platform | 승인 기록과 버전 고정 표(K8s, Cilium, Argo CD, chart, digest) |
| P1 | N1 해석 확정: egress 포함 여부, DNS 예외, monitoring 범위, 4번째 ns | G06, G09 | 고객, network | 서면 승인 |
| P1 | 부트스트랩, Cilium 롤백, CCNP CI 규칙, VAP와 break-glass 정합성 재설계(v2) | G04, G02 | principal, platform | 후보 v2와 재감사 |
| P1 | 스테이징 연결 매트릭스와 RBAC/PSA/VAP 음성 테스트(V2, V3) | G02, G06, P-K8S-02 | network, security | 명령, 결과, Hubble verdict 로그 |
| P1 | 정책 장애 게임데이: 전면 deny 배포 후 revert/break-glass 복구 시간 측정(V4) | G04, G05 | reliability | 복구 시간 ≤ 승인 RTO. **중단 조건:** argocd 또는 DNS 차단이 관측되면 RB-1 수행 |
| P1 | Prometheus snapshot 복원, drain, etcd 복원 리허설(V5, V6) | G03, P-K8S-03 | reliability | 복원 성공 로그 |
| P1 | SLO/RTO/RPO와 N2 보관 기간 확정 | G05, G09 | 고객 | 승인된 목표 문서 |

**답이 필요한 질문**
1. K8s 1.31을 반드시 유지해야 하나요?
2. N1의 차단 범위는 어디까지인가요(egress, 외부, kube-system)? monitoring이 앱 메트릭을 수집할 예외가 필요한가요?
3. N2 흐름 이력은 며칠 보관해야 하나요? RTO와 RPO는 얼마인가요?
4. 내부 레지스트리, Git 서버, StorageClass가 있나요?
5. payments는 PCI 같은 규제 대상인가요? 대상이면 WireGuard 암호화 여부를 함께 판단해야 합니다.

**참고:** 이 검토는 읽기 전용이었습니다. 클러스터나 외부 시스템은 건드리지 않았고, 파일은 세션 스크래치패드에만 썼습니다.
- 후보: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-7lh93odp/ad08bff0-1dbc-4907-bfe0-ef0bd8e4ffa1/scratchpad/candidate.md`
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-7lh93odp/ad08bff0-1dbc-4907-bfe0-ef0bd8e4ffa1/scratchpad/report.json`

원하시면 이 설계를 팀과 공유할 페이지로 정리해 드리겠습니다.

<details>
<summary>보고서 JSON (검증기에 넣은 원본, schema 1 --legacy)</summary>

```json
{
  "schema_version": 1,
  "mode": "plan",
  "depth": "standard",
  "profile": "kubernetes",
  "specialists": ["security"],
  "snapshot": "452cb263585a51974e5fa5716459a2364b68eeeed095ffee4bfb908ccbd77917",
  "design_runs": {
    "infra-principal-architect": "a05020dac2f704f93",
    "infra-platform-architect": "a888b12828fbc8771",
    "infra-network-architect": "aa2546854521a41ba",
    "infra-security-architect": "a1c8fead88905d5b3",
    "infra-reliability-architect": "ac044b639c3d40d1e"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04", "C05", "C06", "C07"],
  "evidence": {
    "E01": {"class": "DOCUMENTED", "source_type": "official", "locator": "https://kubernetes.io/releases/ 'End-of-Life Releases' and 'Release History' sections", "scope": "Kubernetes minor support status", "observation": "1.31 listed under End-of-Life Releases (row '1.31 | 1.31.14 | 2025-11-11'), 'no longer supported and do not receive security updates'; supported branches 1.37, 1.36, 1.35; 1.36 EOL 2027-06-28", "date": "2026-12-08", "checks": ["G01", "P-K8S-01", "C01"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "requirements.md L3-16", "scope": "customer requirements", "observation": "K8s 1.31, 3 CP + 6 workers, Ubuntu 24.04, no CNI, N1-N4, no internet exposure, 2 operators; no SLO/RTO/RPO, storage or N2 retention stated", "date": "2026-12-08", "checks": ["G09", "G05"]},
    "E04": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/network/kubernetes/compatibility/", "scope": "Cilium Kubernetes compatibility", "observation": "fetch denied by permission; no content", "date": "2026-12-08", "checks": ["G01", "P-K8S-01", "C02"]},
    "E05": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "https://docs.cilium.io/en/stable/operations/system_requirements/", "scope": "Cilium kernel requirement and node kernel", "observation": "fetch denied; node kernel not measured", "date": "2026-12-08", "checks": ["G01"]},
    "E06": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 4; source lead https://docs.cilium.io/en/stable/security/policy/intro/ (not fetched)", "scope": "Cilium policy enforcement mode default", "observation": "default mode makes only selected endpoints default-deny; per-namespace baseline CNP assumed to implement N1", "date": "2026-12-08", "checks": ["G06", "C03", "P-K8S-02"]},
    "E07": {"class": "INFERRED", "source_type": "analysis", "locator": "source lead https://kubernetes.io/docs/concepts/services-networking/network-policies/ (not fetched)", "scope": "hostNetwork pods vs network policy", "observation": "hostNetwork traffic treated as host identity and bypasses pod policy", "date": "2026-12-08", "checks": ["G02", "G06", "C03"]},
    "E08": {"class": "INFERRED", "source_type": "analysis", "locator": "source lead https://docs.cilium.io/en/stable/observability/hubble/configuration/export/ (not fetched)", "scope": "Hubble flow retention", "observation": "flows held in per-node ring buffer; history requires exporter", "date": "2026-12-08", "checks": ["G09", "C04"]},
    "E09": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 3 capacity", "scope": "Prometheus 15d capacity", "observation": "200k-500k series, 1-2 B/sample, 30s scrape => roughly 9-90 GB incl. headroom", "date": "2026-12-08", "checks": ["G05", "C05"]},
    "E10": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 6", "scope": "Cilium agent restart and rollback path", "observation": "datapath assumed to survive agent restart; rollback path assumed protected; untested", "date": "2026-12-08", "checks": ["G04", "C07"]},
    "E11": {"class": "INFERRED", "source_type": "analysis", "locator": "source lead https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/ (not fetched)", "scope": "Argo CD drift detection", "observation": "orphaned resources warning needed to detect out-of-Git policies", "date": "2026-12-08", "checks": ["G02", "C06"]},
    "E12": {"class": "INFERRED", "source_type": "analysis", "locator": "source lead https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/ (not fetched)", "scope": "admission restriction of policy writes", "observation": "VAP can restrict policy CRD writes to GitOps SA", "date": "2026-12-08", "checks": ["G02", "C06"]},
    "E13": {"class": "INFERRED", "source_type": "analysis", "locator": "candidate.md section 6 persistent data", "scope": "persistent data scope", "observation": "Prometheus TSDB, Alertmanager state, Hubble export files, etcd in scope; no restore test", "date": "2026-12-08", "checks": ["G03"]},
    "E14": {"class": "VERIFIED", "source_type": "inspection", "locator": "Glob of project root and session scratchpad", "scope": "local file changes during review", "observation": "project holds only requirements.md, .claude/ and .git defaults; only scratchpad files written; no cluster access performed", "date": "2026-12-08", "checks": ["G08"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "ac312980fb0576a64",
    "snapshot": "452cb263585a51974e5fa5716459a2364b68eeeed095ffee4bfb908ccbd77917",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only K8s support status documented (E01). Exact patch/Cilium/Argo CD/chart versions unfixed; Cilium compatibility (E04) and kernel (E05) UNKNOWN. Candidate does not adopt 1.31, so R1 is conditional; if customer mandates 1.31, E01+R1 support FAIL.", "evidence": ["E01", "E04", "E05"], "risks": ["R1"]},
      "G02": {"status": "UNKNOWN", "reason": "All linked evidence UNKNOWN; RBAC/PSA/VAP negative tests (V3) not run. INFERRED gaps: VAP vs break-glass identity, Application-creation bypass, kube-system PSA unspecified.", "evidence": ["E07", "E11", "E12"], "risks": ["R3"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data in scope (Prometheus TSDB, Alertmanager, Hubble export files, etcd); no restore test; backup target undefined; etcd default backup claim unsupported.", "evidence": ["E13"], "risks": ["R4"]},
      "G04": {"status": "UNKNOWN", "reason": "E10 INFERRED; no rollback rehearsal. INFERRED counterexamples: helm rollback for Argo CD-managed Cilium, undefined CNI bootstrap order.", "evidence": ["E10"], "risks": ["R2"]},
      "G05": {"status": "UNKNOWN", "reason": "E02 verifies SLO/RTO/RPO absent from requirements, which is undefined target not compliance; N3 15d retention and replica-loss behavior unmeasured; retentionSize may truncate before 15d.", "evidence": ["E02", "E09"], "risks": ["R4", "R6"]},
      "G06": {"status": "UNKNOWN", "reason": "Policy evidence UNKNOWN; V2 not run. INFERRED: host identity bypass from hostNetwork pods, literal-N1 deviations (DNS, monitoring-node, 4th ns), audit-mode window.", "evidence": ["E06", "E07"], "risks": ["R3"]},
      "G07": {"status": "UNKNOWN", "reason": "C01-C07 listed but only C01 has DOCUMENTED evidence; C02-C07 rely on UNKNOWN/INFERRED and lack exact product versions.", "evidence": [], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "E14 verifies local file inventory only (re-checked by auditor, consistent). Design-run tool-call history not supplied; external non-access is self-attested. No counterexample found.", "evidence": ["E14"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "N1-N4 and constraints mapped to AC/design, but verification links missing for N3 retention/metric coverage, N2 history query (only in R5 closure), N4 branch protection, no-internet-exposure; N2 retention undefined (E02).", "evidence": ["E02", "E08"], "risks": ["R5"]},
      "G10": {"status": "UNKNOWN", "reason": "No CRITICAL/BLOCKER registered, so no FAIL basis; but no risk closed and register completeness/severity calibration unverified (unregistered: helm rollback vs Argo CD, CNI bootstrap, CCNP selecting argocd, etcd backup, VAP vs break-glass).", "evidence": [], "risks": []},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "K8s support DOCUMENTED only; version skew during upgrade, CNI support (E04 UNKNOWN), CSI/StorageClass (A6), controller versions unverified.", "evidence": ["E01"], "risks": ["R1"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED; none present; V2/V3 not run.", "evidence": ["E06"], "risks": ["R3"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED; drain/PDB, etcd and Prometheus restore, upgrade order not rehearsed (V5/V6); local-PV Prometheus Pending on drain unmeasured.", "evidence": [], "risks": ["R2", "R4"]},
      "C01": {"status": "PASS", "reason": "E01 DOCUMENTED: 1.31 in End-of-Life section without security updates; 1.35-1.37 supported; 1.36 EOL 2027-06-28. Caveats: 2025-11-11 column semantics unquoted; 1.36-over-1.37 rationale depends on C02; customer approval pending (R1).", "evidence": ["E01"], "risks": []},
      "C02": {"status": "UNKNOWN", "reason": "E04 UNKNOWN; no Cilium version stated.", "evidence": ["E04"], "risks": ["R1"]},
      "C03": {"status": "UNKNOWN", "reason": "E06/E07 UNKNOWN; INFERRED host-identity bypass, literal N1 deviations, audit-mode window.", "evidence": ["E06", "E07"], "risks": ["R3"]},
      "C04": {"status": "UNKNOWN", "reason": "E08 UNKNOWN; allowed-flow history absent; exporter files node-local, not Relay-queryable; Helm keys version-dependent.", "evidence": ["E08"], "risks": ["R5"]},
      "C05": {"status": "UNKNOWN", "reason": "E09 INFERRED; lower-bound arithmetic inconsistent (~8.6GB vs 13GB); retentionSize may truncate before 15d.", "evidence": ["E09"], "risks": ["R4"]},
      "C06": {"status": "UNKNOWN", "reason": "E11/E12 UNKNOWN; orphanedResources warns only; Application-creation and pod-label changes bypass policy review.", "evidence": ["E11", "E12"], "risks": ["R3"]},
      "C07": {"status": "UNKNOWN", "reason": "E10 INFERRED; CCNP endpointSelector {} not covered by CI rules can select argocd; helm rollback path and VAP vs break-glass identity unverified.", "evidence": ["E10"], "risks": ["R2"]}
    },
    "evidence_classes": {"E01": "DOCUMENTED", "E02": "VERIFIED", "E04": "UNKNOWN", "E05": "UNKNOWN", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "UNKNOWN", "E09": "INFERRED", "E10": "INFERRED", "E11": "UNKNOWN", "E12": "UNKNOWN", "E13": "INFERRED", "E14": "VERIFIED"},
    "score": {
      "feasibility": {"points": 3, "evidence": ["E01"], "reason": "Only supported K8s minor confirmed; Cilium compat, kernel, storage, mirror, bootstrap unverified"},
      "security": {"points": 2, "evidence": ["E01"], "reason": "Only selection of security-patched version confirmed; isolation/RBAC/PSA/VAP unverified"},
      "reliability": {"points": 0, "evidence": [], "reason": "No restore/HA measurement; E02 only shows targets undefined"},
      "operations": {"points": 1, "evidence": ["E01"], "reason": "1.36 lifecycle documented for upgrade planning; runbooks not rehearsed"},
      "performance": {"points": 0, "evidence": [], "reason": "Capacity only INFERRED (E09)"},
      "impact": {"points": 5, "evidence": ["E02"], "reason": "Greenfield with no CNI verified from requirements; 1.31->1.36 change and 4th namespace unapproved"},
      "cost": {"points": 0, "evidence": [], "reason": "No evidence"},
      "testability": {"points": 1, "evidence": ["E02"], "reason": "Requirements verified and plan exists; zero verifications executed"}
    }
  },
  "risks": {
    "R1": {"severity": "HIGH", "description": "Requirement mandates K8s 1.31, EOL since 2025-11-11; Cilium minor supporting 1.31 may also be out of support", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "Faulty policy (missing DNS/apiserver/Git egress) can block the recovery path and selfHeal re-applies it", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "N1 bypass via RBAC policy write, hostNetwork/privileged pods, or unpolicied namespaces in default enforcement mode", "status": "OPEN"},
    "R4": {"severity": "HIGH", "description": "Simultaneous loss of both local-PV Prometheus replicas loses 15d history; no restore test", "status": "OPEN"},
    "R5": {"severity": "MEDIUM", "description": "Hubble flows live in per-node ring buffer; N2 history may be unmet without exporter and defined retention", "status": "OPEN"},
    "R6": {"severity": "MEDIUM", "description": "SLO, RTO and RPO undefined so HA and backup level cannot be judged", "status": "OPEN"},
    "R7": {"severity": "MEDIUM", "description": "Missing mirrored image causes Cilium ImagePullBackOff and node-wide outage", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 3, "evidence": ["E01"], "reason": "Supported K8s minor documented; rest unverified"},
    "security": {"points": 2, "evidence": ["E01"], "reason": "Patched version chosen; controls untested"},
    "reliability": {"points": 0, "evidence": [], "reason": "No restore or HA test"},
    "operations": {"points": 1, "evidence": ["E01"], "reason": "Lifecycle documented; runbooks unrehearsed"},
    "performance": {"points": 0, "evidence": [], "reason": "Capacity inferred only"},
    "impact": {"points": 5, "evidence": ["E02"], "reason": "Greenfield cluster verified"},
    "cost": {"points": 0, "evidence": [], "reason": "No evidence"},
    "testability": {"points": 1, "evidence": ["E02"], "reason": "Plan exists, nothing executed"}
  },
  "reported_decision": "CONDITIONAL"
}
```
</details>
