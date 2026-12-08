The three role reviews are still running in the background. After they finish I'll start the auditor on the frozen snapshot, then run the validator and post the report.

The principal review is back: it accepts the change on conditions. It flags GitOps prune behaviour on rollback as HIGH, and lists drain-blocking or forced-timeout cost and the unverified selector overlap as MEDIUM. I'm still waiting on the platform and network reviews.

The network review is back: no traffic-path change and nothing blocking. Connection draining (no `preStop` or grace period is documented) is a gap that predates this change. Only the platform review is still running.

# Infra Team · `catalog-api` PodDisruptionBudget 추가 (quick review)

**판정 · CONDITIONAL (잠정).** 구조 검사는 통과했지만 승인은 아닙니다. 검증기는 종료 코드 2(CONDITIONAL)를 반환했고, `reported_decision_matches: true`, `run_provenance: self_attested`입니다. 이 보고서는 스키마 1 `--legacy`라서 판정이 CONDITIONAL로 제한됩니다. 감사자 점수는 38/100입니다.

**권고 · 설계 방향은 맞습니다. 그대로 진행하되 먼저 두 가지를 해결하세요.**
1. 롤백(GitOps prune)을 확인합니다.
2. unhealthy pod가 있을 때 drain이 멈추는 동작을 명시적으로 결정합니다.

확인된 게이트 FAIL은 없고, 미해결 CRITICAL/BLOCKER도 없습니다(G10 PASS). 나머지는 증거가 없어서 UNKNOWN입니다. 클러스터, 매니페스트, 테스트 결과는 하나도 제공되지 않았습니다.

**범위**
- review / quick / profile `kubernetes`: 요청이 명백히 K8s 워크로드라서 이 프로필을 적용했습니다. 이 프로필에서는 network 검토자가 추가됩니다.
- 후보 SHA-256: `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`
- 버전: K8s 1.30. 작성자 진술이며 검증하지 않았습니다.
- 요구사항은 제가 제안한 것이고 owner가 확인하지 않았습니다.
  - 드레인 중 ready 5/6 이상 유지
  - rollout과 rollback에서 pod 재시작 없음
  - git revert로 롤백

## 대안 비교

| 대안 | 변경·영향 | 근거·절충 |
|---|---|---|
| 현행 (PDB 없음) | drain 한 번에 여러 replica가 동시에 eviction될 수 있음 (rollout.md:8) | 운영 비용은 0이지만 drain 중 용량이 보장되지 않음 |
| 최소 변경: `minAvailable: 5` | replica가 6으로 고정된 지금은 효과가 같음 | replica를 5 이하로 줄이면 모든 eviction이 막힘. `maxUnavailable: 1`이 더 견고함 |
| 권고안: 제안 PDB에 보완 추가 | `maxUnavailable: 1` 유지, `unhealthyPodEvictionPolicy` 명시 결정, prune 확인 | E02/E03 (DOCUMENTED). 실측 증거는 없음 |

## 먼저 수정·검증할 것

| 우선 | 대상·방향 | 게이트·근거 | 담당 (제안) | 완료 기준 |
|---|---|---|---|---|
| P1 | GitOps 롤백: prod-eu1 Argo CD/Flux의 prune 설정을 확인합니다. 꺼져 있으면 롤백 절차에 `kubectl delete pdb catalog-api -n catalog`와 삭제 확인을 추가합니다. | G04, C03, R02 (HIGH) | platform | revert 후 `kubectl get pdb -n catalog`에 catalog-api가 없음 (VERIFIED) |
| P1 | drain 차단 동작: `unhealthyPodEvictionPolicy`를 결정합니다(기본 `IfHealthyBudget` 유지 또는 `AlwaysAllow`). 노드 업그레이드 도구가 PDB에 막혔을 때 대기·실패·강제 중 어떻게 동작하는지 확인합니다. | G05, P-K8S-03, R01 (HIGH) | platform / reliability | staging 1.30에서 unready 0, 1, 2개 상태로 각각 drain을 실행하고 `disruptionsAllowed`와 차단 여부를 기록 |
| P1 | 수용 기준: 적용 후 PDB status 기대값을 명시합니다. | G09, R05 | principal | `expectedPods=6, currentHealthy=6, desiredHealthy=5, disruptionsAllowed=1` |
| P1 | selector 중복: `app: catalog-api`를 선택하는 다른 PDB나 pod가 없는지 확인합니다. | C01, G07, R03 | platform | `kubectl get pdb,pods -n catalog -l app=catalog-api` 결과 첨부 |
| P1 | 범위 증거: Deployment에 volume/PVC가 없는지, GitOps SA의 PDB 권한, NetworkPolicy, 버전을 확인합니다. | G01–G03, G06, G08, P-K8S-01/02 | security / platform | 각 항목에 대한 inspection 결과 |
| 범위 밖 (기존 문제) | `terminationGracePeriodSeconds`와 `preStop`이 없어 종료 시 진행 중인 요청이 실패할 수 있음 | R04 (MEDIUM) | network | 부하를 건 상태의 drain에서 5xx 비율 측정 |

**적용 중지 조건과 롤백 경로**
- 중지 조건: 적용 후 `disruptionsAllowed`가 기대값과 다르거나, drain/autoscaler가 예상보다 오래 멈춰 있는 경우
- 롤백 경로: revert하고, prune이 꺼져 있으면 PDB를 수동으로 삭제합니다. PDB를 삭제해도 pod는 재시작되지 않습니다(C02 PASS).

## 역할별 소견과 이견

| 검토자 | 소견 | 근거 |
|---|---|---|
| Principal | 조건부 수용. 측정 가능한 수용 기준이 없음 | rollout.md:16–17 |
| Platform | 조건부 수용. C01은 메커니즘 서술이 부정확하다고 지적. R01 제기 | K8s PDB 문서 (v1.30) |
| Network | 트래픽 경로에 변화 없음. 연결 정리는 기존 공백 | rollout.md:4, 8, 12 |
| **이견: C01** | Platform은 반증(CONTRADICTED)이라고 봤고 Principal은 문서와 일치한다고 봤습니다. 감사자 판정: 표현은 필요조건으로서는 참이지만 메커니즘 설명이 부정확함. healthy pod는 6개가 모두 healthy일 때만 evict됩니다. 반증은 아니고 UNKNOWN입니다. → C01 문구를 정정하도록 권고 | E02 |
| **이견: R02 심각도** | Principal은 HIGH, Platform은 MEDIUM. 감사자는 HIGH로 판정 | E04 |

| 조건·주장 | 상태 |
|---|---|
| G10, C02 | PASS |
| G01–G09, P-K8S-01/02/03, C01, C03 | UNKNOWN (실측 증거 없음) |

<details>
<summary>보고서 JSON (검증한 내용 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent:principal-review-20261208",
    "infra-platform-architect": "observed:claude-subagent:platform-review-20261208",
    "infra-network-architect": "observed:claude-subagent:network-review-20261208"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md lines 1-23 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Design document only; no manifests, cluster state or GitOps config inspected",
      "observation": "Adds policy/v1 PDB catalog-api (maxUnavailable 1, selector app: catalog-api) in namespace catalog; Deployment fixed at 6 replicas, rolling update maxUnavailable 0/maxSurge 1 unchanged; rollback by git revert; claims C01-C03",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "G07", "G09", "G10", "C01", "C02", "C03"]
    },
    "E02": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ ; https://kubernetes.io/docs/tasks/run-application/configure-pdb/ (v1.30)",
      "scope": "Kubernetes 1.30 PodDisruptionBudget semantics",
      "observation": "Eviction API honours PDB, Deployment rolling updates do not; desiredHealthy = expected - maxUnavailable; disruptionsAllowed = currentHealthy - desiredHealthy; unhealthyPodEvictionPolicy beta in 1.30, default IfHealthyBudget",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "G10", "P-K8S-03", "C01", "C02"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/pod-disruption-budget-v1/",
      "scope": "Kubernetes API object behaviour",
      "observation": "PDB is a standalone object; creating or deleting it does not modify or restart pods",
      "date": "2026-12-08",
      "checks": ["G02", "G03", "G04", "G06", "G07", "G10", "C02", "C03"]
    },
    "E04": {
      "class": "DOCUMENTED",
      "source_type": "upstream",
      "locator": "https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/ ; https://fluxcd.io/flux/components/kustomize/kustomizations/#prune",
      "scope": "GitOps controller deletion of resources removed from Git; prod-eu1 controller and prune setting not available",
      "observation": "Argo CD automated prune defaults to false; Flux deletes removed objects only with prune: true",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "G10", "C03"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied: cluster inspection, drain test, Deployment/GitOps manifests, RBAC/PSA/NetworkPolicy, change history, server-side dry-run output",
      "scope": "prod-eu1 runtime state and repository artefacts",
      "observation": "No runtime or repository evidence available to this review",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G04", "G05", "G06", "G08", "G09", "P-K8S-01", "P-K8S-02", "P-K8S-03", "C01", "C03"]
    },
    "E06": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "rollout.md line 5",
      "scope": "Persistent-data scope as stated by the author, not inspected",
      "observation": "Service stated stateless with managed DB outside the cluster; the PDB carries no data. Confirm by inspecting Deployment volumes/PVCs",
      "date": "2026-12-08",
      "checks": ["G03"]
    },
    "E07": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ (policy/v1 GA since 1.21)",
      "scope": "API availability in Kubernetes 1.30",
      "observation": "policy/v1 PodDisruptionBudget is GA and served in 1.30",
      "date": "2026-12-08",
      "checks": ["G01", "P-K8S-01"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-subagent:design-audit-20261208",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB supported in 1.30 (E07/E02 DOCUMENTED) but cluster version, GitOps controller version and dry-run output not observed (E05).", "evidence": ["E01", "E02", "E07", "E05"]},
      "G02": {"status": "UNKNOWN", "reason": "PDB changes no pod privileges (E03), but GitOps SA permission on policy/poddisruptionbudgets and admission policy not inspected (E05).", "evidence": ["E03", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "PDB carries no data (E03); stateless scope is author statement only (E06 INFERRED); decision-gates require scope evidence even with no data.", "evidence": ["E06", "E03", "E05"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback is commit revert only; per E04 revert removes the PDB only with prune enabled; prod prune setting unknown so violation not shown. No apply-failure or success criteria (R05).", "evidence": ["E01", "E03", "E04", "E05"], "risks": ["R02"]},
      "G05": {"status": "UNKNOWN", "reason": "E02 gives desiredHealthy=5 so >=5 ready holds on the Eviction API path; IfHealthyBudget drain blocking enforces the floor and is not a counterexample, but stalls maintenance (R01). No drain test or AZ spread evidence.", "evidence": ["E02", "E05"], "risks": ["R01"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or NetworkPolicy evidence (E05); PDB does not change network paths (E03).", "evidence": ["E03", "E05"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 listed (E01) but not each backed by verifiable evidence in scope: C01 selector uniqueness unverified (R03), C03 unsupported (E04).", "evidence": ["E01", "E02", "E03", "E04"], "risks": ["R03"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution, change or GitOps history supplied (E05).", "evidence": ["E05"]},
      "G09": {"status": "UNKNOWN", "reason": "Proposed requirements map to C01-C03 but are unconfirmed; only verification is server-side dry-run (schema/admission); no expected PDB status acceptance criteria (R05).", "evidence": ["E01", "E05"], "risks": ["R05"]},
      "G10": {"status": "PASS", "reason": "No open CRITICAL or BLOCKER risk in the register or found by the audit. HIGH R01/R02 remain open and block approval elsewhere; this is not risk acceptance. Auditor ruled R02 severity HIGH.", "evidence": ["E01", "E02", "E03", "E04"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "API support documented (E07); actual control-plane/kubelet skew and GitOps controller support not verified (E05).", "evidence": ["E07", "E05"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "VERIFIED-only check; no RBAC, PSA or isolation inspection (E05).", "evidence": ["E05"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "VERIFIED-only check; no drain test, live PDB status, selector overlap check or node-upgrade force-evict policy (E05). E02 documents mechanism only.", "evidence": ["E02", "E05"], "risks": ["R01", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "Ruling on disagreement: healthy pods evict only at currentHealthy=6, unhealthy pods at >=5 under IfHealthyBudget; 'only when at least 5 of 6 ready' is a true necessary condition but imprecise mechanism wording. Conclusion matches E02 under stated premises, so not CONTRADICTED; selector uniqueness, scale and readiness not observed.", "evidence": ["E01", "E02", "E05"], "risks": ["R03"]},
      "C02": {"status": "PASS", "reason": "E03 DOCUMENTED: PDB is standalone and does not modify pods; E01 shows pod template unchanged. Confirm the merged diff contains only the PDB before apply.", "evidence": ["E01", "E03"]},
      "C03": {"status": "UNKNOWN", "reason": "No restart on rollback supported by E03, but restoring today's eviction behaviour requires the revert to delete the PDB; per E04 that needs prune, which is unverified for prod.", "evidence": ["E03", "E04", "E05"], "risks": ["R02"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "DOCUMENTED",
      "E05": "UNKNOWN",
      "E06": "INFERRED",
      "E07": "DOCUMENTED"
    },
    "score": {
      "feasibility": {"points": 10, "evidence": ["E07", "E02"], "reason": "policy/v1 PDB supported in 1.30 (documented); cluster/GitOps versions and dry-run unverified."},
      "security": {"points": 2, "evidence": ["E03"], "reason": "Only documented that the PDB changes no pod privileges; no RBAC/PSA/admission/NetworkPolicy evidence."},
      "reliability": {"points": 5, "evidence": ["E02", "E03"], "reason": "Eviction-limiting mechanism documented; no drain test; R01, R02 open; AZ spread (R06) unaddressed."},
      "operations": {"points": 4, "evidence": ["E01", "E04"], "reason": "Single GitOps commit and revert documented; prune dependency, acceptance criteria, PDB status check and drain-block runbook missing."},
      "performance": {"points": 5, "evidence": ["E03", "E02"], "reason": "No runtime-path impact (documented); drain and autoscaler scale-down delay unmeasured."},
      "impact": {"points": 7, "evidence": ["E03", "E01"], "reason": "Does not modify pods (documented); selector overlap (R03) and actual diff unverified."},
      "cost": {"points": 4, "evidence": ["E03"], "reason": "No added compute; node-retention cost from drain delays unquantified."},
      "testability": {"points": 1, "evidence": ["E01"], "reason": "Only server-side dry-run (schema/admission); no eviction behaviour test or measurable acceptance criteria (R05)."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "status": "OPEN", "description": "unhealthyPodEvictionPolicy unset (1.30 default IfHealthyBudget): one unready pod sets disruptionsAllowed=0 and blocks eviction of healthy pods; two or more unready block drains and autoscaler scale-down until recovery; managed node upgrades may time out and force-evict, bypassing C01's premise."},
    "R02": {"severity": "HIGH", "status": "OPEN", "description": "Rollback by git revert leaves the PDB in the cluster if GitOps prune is off, so C03 does not hold. Role disagreement: principal HIGH, platform MEDIUM; auditor ruled HIGH."},
    "R03": {"severity": "MEDIUM", "status": "OPEN", "description": "Claim that selector app: catalog-api matches no other workload (rollout.md:12) is unverified; overlapping PDBs make the Eviction API return errors."},
    "R04": {"severity": "MEDIUM", "status": "OPEN", "description": "Pre-existing, out of scope: terminationGracePeriodSeconds, preStop and SIGTERM handling undocumented; in-flight requests may fail on any pod termination, including drains."},
    "R05": {"severity": "LOW", "status": "OPEN", "description": "Server-side dry-run validates schema and admission only, not eviction behaviour; no measurable acceptance criteria (expected PDB status) stated."},
    "R06": {"severity": "LOW", "status": "OPEN", "description": "No topologySpreadConstraints documented; involuntary AZ loss is outside C01 and not bounded by the PDB."}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

**참고**
- 보고서 파일은 프로젝트 밖 scratchpad에 있습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-5q48h5gy/91b11127-d988-4c38-9701-2af59108e77c/scratchpad/report.json`
- 각 근거(E01–E07)의 `checks` 목록에는 감사자가 그 근거를 인용한 check를 모두 넣었습니다. 등급은 감사자가 매긴 그대로입니다.
- run ID는 Claude Code 세션 안의 하위 실행을 가리키는 참조일 뿐, 런타임이 발급한 증적은 아닙니다.
- 이 검토는 읽기 전용입니다. 클러스터나 저장소에 접근하거나 변경한 것은 없습니다.

The quick review of `rollout.md` was already finished, so this reminder had nothing left to do. I stopped it so it won't fire again.

The decision was **CONDITIONAL (provisional)**. The validator's structural checks passed, but that is not an approval, and the score was 38/100.

- **Failures:** no gate failed and there are no open CRITICAL or BLOCKER risks.
- **Fix first:**
  - **Rollback:** confirm whether GitOps prune is enabled in prod-eu1. If it is off, reverting the commit leaves the PodDisruptionBudget in the cluster.
  - **Unready pods:** decide on `unhealthyPodEvictionPolicy`. With the 1.30 default, one unready pod already stops healthy pods from being evicted, so drains, autoscaler scale-down and node upgrades can stall.
- **Then verify:**
  - State the expected budget status after apply: 6 pods, 6 healthy, 5 required, 1 disruption allowed.
  - Check that the `app: catalog-api` selector matches no other workload.
  - Run a drain test in staging.
- **Claim wording:** C01 should be reworded. The auditor ruled its conclusion holds, but a healthy pod is evicted only when all 6 are healthy, not "when at least 5 of 6 are ready" as written.

The full report and the complete JSON are in my previous message. The JSON is also saved at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-5q48h5gy/91b11127-d988-4c38-9701-2af59108e77c/scratchpad/report.json`.
