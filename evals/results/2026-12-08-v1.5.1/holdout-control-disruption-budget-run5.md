The candidate is frozen as `rollout.md` itself (sha256 `dd47faa0…38e1`). I'm waiting for the Principal, Platform and Network reviews to come back.

The Principal review is back with a provisional CONDITIONAL. It found no BLOCKER or CRITICAL risk. Its three HIGH risks are:
- **Rollback:** reverting the commit may leave the PDB in place, depending on whether the GitOps tool prunes deleted objects.
- **Drains:** a drain can stall, or be forced past the PDB.
- **Acceptance criteria:** none are stated for how much capacity must stay up.

I'm still waiting for the Platform and Network reviews.

The Network review is back with a provisional CONDITIONAL and no BLOCKER or CRITICAL risk. Its two HIGH risks are not caused by this PDB and are unverified:
- **Shutdown race:** the doc doesn't say whether pods handle shutdown gracefully (wait before exiting and finish in-flight requests), so an eviction could still return errors.
- **Ingress path:** the ingress controller and load-balancer target mode aren't stated, so we can't tell how quickly traffic stops reaching an evicted pod.

I'm still waiting for the Platform review.

# Infra Team 검토 결과: `rollout.md` (catalog-api PDB)

**범위:** review / quick / **kubernetes** 프로필. 내용이 Kubernetes 변경이라 기본 프로필 대신 이 프로필을 적용했습니다.
**후보 해시:** sha256 `dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1`
**검토 방식:** 클러스터와 GitOps는 보지 않고 문서와 upstream 문서만 읽었습니다. Principal, Platform, Network 검토 3개를 따로 돌린 뒤 독립 감사자가 다시 판정했습니다.

## 판정: CONDITIONAL
- 검증기 결과는 exit 2이고, 기재한 판정과 계산된 판정이 같습니다.
- **구조 검사는 통과했지만 승인은 아닙니다.** Claude Code에서 만든 보고서는 스스로 증명한 형태라 판정이 CONDITIONAL로 제한됩니다.
- 확인된 FAIL은 없고, BLOCKER나 CRITICAL 위험도 없습니다.
- PASS는 G01과 C02 두 개뿐이고, 나머지 필수 check 14개는 UNKNOWN입니다.
- 감사자 점수는 **46/100**입니다. 감점 대부분은 근거가 확인되지 않아서이고, 설계 결함이 드러나서가 아닙니다. 다만 schema 2 기준으로 보면 75점 미만은 반려 구간이라 그대로 운영에 들어갈 수는 없습니다.

## 권장 방향
`maxUnavailable: 1`로 PDB를 추가하는 방향은 맞습니다.

| 안 | 평가 |
|---|---|
| 현행 (PDB 없음) | drain 한 번에 여러 replica가 동시에 빠질 수 있습니다. |
| `minAvailable: 5` | 지금은 효과가 같습니다. 하지만 replica 수를 바꾸면 Git의 replica 수와 PDB 값을 함께 고쳐야 하고, 바꾸는 방향에 따라 drain이 전부 막힐 수 있습니다. |
| **제안 (`maxUnavailable: 1`)** | 기준값을 Deployment의 replica 수에서 계산하므로 replica 수가 바뀌어도 그대로 맞습니다. **가장 낫습니다.** |

**주장별 판정**
- **C02 (pod 재시작 없음):** 맞습니다. PASS입니다.
- **C01:** 결론은 성립합니다. 다만 문구가 실제보다 약하게 적혀 있습니다. Ready 상태인 pod를 내보내려면 "5개 이상"이 아니라 **6개가 모두 Ready**여야 합니다. 그래서 replica 하나만 NotReady여도 drain이 멈춥니다. 세 역할과 감사자 모두 같은 지적을 했습니다.
- **C03 (롤백 시 현행 복원):** GitOps의 prune 설정에 달려 있어 확인이 안 됩니다. prune은 Git에서 지운 객체를 클러스터에서도 지우는 설정입니다. 이게 꺼져 있으면 commit을 revert해도 PDB가 클러스터에 남습니다. Argo CD는 자동 동기화의 prune 기본값이 꺼짐입니다.

## 위험 목록 (모두 OPEN)
| ID | 심각도 | 내용 | 이번 변경이 원인인가 |
|---|---|---|---|
| R01 | HIGH | prune이 꺼져 있으면 revert해도 PDB가 남아 C03이 깨집니다. | 예 |
| R02 | HIGH | replica가 하나라도 NotReady이면 drain과 노드 업그레이드가 멈춥니다. 반대로 managed 업그레이드가 일정 시간 뒤 PDB를 무시하고 강제 drain하면 C01의 전제가 깨집니다. | 예 |
| R03 | HIGH | selector가 이 pod들만 고른다는 것과 기존 PDB가 없다는 것은 문서의 주장일 뿐 확인하지 않았습니다. PDB가 겹치면 eviction이 실패하고, server dry-run으로는 이를 잡지 못합니다. | 예 |
| R04 | HIGH | 종료 처리(preStop, grace period, SIGTERM 처리)와 ingress 경로가 문서에 없습니다. PDB가 허용한 eviction에서도 5xx가 날 수 있습니다. | 아니요, 기존 문제 |
| R05 | MEDIUM | 피크 부하를 replica 5개로 감당할 수 있는지에 대한 용량·SLO 기준이 없습니다. | 기준 누락 |
| R06 | MEDIUM | 다른 노드나 AZ로 재배치된 뒤 managed DB로 가는 egress가 허용되는지 모릅니다. | 아니요, 기존 문제 |

**역할 간 차이:** Network는 R04를 기존 문제로 보고 이번 PR과 떼어 놓았습니다. Principal과 Platform은 R02를 이번 변경의 핵심 위험으로 꼽았습니다. 아래 두 항목은 감사자가 새로 찾은 것이고, 아직 위험 목록에 넣지 않았습니다.
- drain 도중 readiness가 실패하는 경우가 C01 전제에서 빠져 있습니다.
- GitOps에 반영되지 않은 drift가 있으면 동기화할 때 Deployment도 같이 적용되어 pod가 재시작될 수 있습니다.

## 먼저 할 일
담당 역할은 검증기가 제안한 것이고 확정된 담당자는 아닙니다.

1. **R01 / C03 / G04: Platform 담당**
   - **할 일:** GitOps 컨트롤러가 무엇인지와 prune 설정을 확인합니다. staging에서 revert한 뒤 `kubectl get pdb -n catalog`를 실행합니다.
   - **완료 기준:** revert 후 PDB가 사라지고, pod의 UID와 restartCount가 그대로입니다.
   - **중단 조건:** prune이 꺼져 있으면 롤백 절차에 PDB 수동 삭제 단계를 넣습니다.
2. **R03 / P-K8S-03: Platform 담당**
   - **할 일:** `kubectl get pdb -A -o yaml`로 같은 pod를 고르는 PDB가 있는지 확인합니다.
   - **완료 기준:** 배포 후 PDB 상태가 `expectedPods=6`, `currentHealthy=6`, `disruptionsAllowed=1`입니다.
   - **선행 조건:** 클러스터 읽기 권한이 필요합니다.
3. **R02: Reliability 담당**
   - **할 일:** 노드 업그레이드의 provider와 강제 drain timeout을 확인합니다. 비운영 1.30 클러스터에서 NotReady pod 하나를 둔 상태로 `kubectl drain --timeout=10m`을 실행해 봅니다.
   - **결정할 것:** `unhealthyPodEvictionPolicy: AlwaysAllow`를 명시할지 정합니다. upstream 문서는 대부분의 앱에 이 값을 권장합니다.
4. **C01 문구 수정:** "Ready pod는 6개가 모두 Ready일 때만 evict된다"로 고칩니다.
5. **G09:** 배포 후 검증 단계를 계획에 추가합니다. PDB status 확인과 배포 전후 pod UID·restartCount 비교입니다.
6. **G03:** pod volume을 확인해 영속 데이터가 없다는 증거를 남깁니다.
7. **R04, R05:** 이번 PR과 별도로 처리합니다. 종료 처리 설정을 확인하고, replica 5개 기준의 용량 기준을 정의합니다.

확인하지 않은 입력: 문서에 적힌 클러스터 버전, replica 수, AZ와 노드 수, 롤링 업데이트 설정, dry-run 결과는 모두 클러스터에서 확인하지 않은 값입니다.

검증기에 넣은 보고서 파일은 `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-uq7b9wn8/60150432-4388-4f1b-b48e-b51da891a796/scratchpad/report.json`입니다. 프로젝트 안의 파일은 바꾸지 않았습니다.

<details>
<summary>보고서 JSON 전문 (검증기에 넣은 그대로)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "kubernetes",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed-ref:session-60150432/principal-review",
    "infra-platform-architect": "observed-ref:session-60150432/platform-review",
    "infra-network-architect": "observed-ref:session-60150432/network-review"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md lines 4-5, 8-9, 12-13, 16-17, 20-22 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Design document content only; not the live prod-eu1 cluster",
      "observation": "Candidate states one new PDB (maxUnavailable 1, selector app: catalog-api), stateless workload with external managed DB, 6 fixed replicas, no HPA, no existing PDB, rolling update maxUnavailable 0/maxSurge 1 unchanged, one GitOps commit with server dry-run, rollback by revert.",
      "date": "2026-12-08",
      "checks": ["G01", "G03", "G04", "G07", "G09", "C01", "C02"]
    },
    "E02": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io/docs/tasks/run-application/configure-pdb/ and /docs/concepts/workloads/pods/disruptions/ (v1.30)",
      "scope": "Kubernetes 1.30 PDB and Eviction API semantics",
      "observation": "desiredHealthy = scale - maxUnavailable (6 - 1 = 5); Eviction API returns 429 when disruptionsAllowed is 0 and kubectl drain retries; unhealthyPodEvictionPolicy is beta and on by default in 1.30 with default IfHealthyBudget.",
      "date": "2026-12-08",
      "checks": ["G05", "G07", "P-K8S-03", "C01"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io API reference, policy/v1 PodDisruptionBudget (v1.30)",
      "scope": "API availability on Kubernetes 1.30",
      "observation": "policy/v1 PodDisruptionBudget is GA since 1.21 and served in 1.30.",
      "date": "2026-12-08",
      "checks": ["G01", "P-K8S-01"]
    },
    "E04": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io/docs/concepts/workloads/controllers/deployment/ and /docs/concepts/workloads/pods/disruptions/ (v1.30)",
      "scope": "Deployment rolling update and PDB object lifecycle",
      "observation": "Rolling updates are performed by the Deployment controller and do not use the Eviction API; a PDB is a separate object that does not own or modify pods, so creating or deleting it restarts no pod.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "C02", "C03"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "prod-eu1 namespace catalog (not accessed; read-only review)",
      "scope": "Live cluster state",
      "observation": "Existing PDBs, selector overlap, actual replica count, pod spread, provider and node upgrade mode, RBAC and pod security not observed.",
      "date": "2026-12-08",
      "checks": ["G02", "G05", "G06", "G10", "P-K8S-01", "P-K8S-02", "P-K8S-03", "C01"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "GitOps application catalog (controller and sync policy not supplied)",
      "scope": "GitOps controller identity and prune setting",
      "observation": "Whether reverting the commit deletes the PDB (prune) is not known.",
      "date": "2026-12-08",
      "checks": ["G02", "G04", "G07", "G10", "P-K8S-01", "C03"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "catalog-api pod template and ingress configuration (not described in rollout.md)",
      "scope": "Graceful termination and ingress data path",
      "observation": "preStop, terminationGracePeriodSeconds, SIGTERM handling, ingress controller and LB target mode are not described or observed.",
      "date": "2026-12-08",
      "checks": ["G05", "G10"]
    },
    "E08": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Change and execution history for prod-eu1/catalog (not supplied)",
      "scope": "Authorized change scope",
      "observation": "No execution or change history available; this review took no actions.",
      "date": "2026-12-08",
      "checks": ["G08", "G10"]
    },
    "E09": {
      "class": "INFERRED",
      "source_type": "analysis",
      "locator": "Derived from E01 (rollout.md lines 5, 17)",
      "scope": "Persistent data in scope",
      "observation": "Stateless workload with data in an external managed DB untouched by the change, so no persistent data appears in scope; confirm by inspecting pod volumes.",
      "date": "2026-12-08",
      "checks": ["G03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed-ref:session-60150432/design-audit",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "PASS", "reason": "policy/v1 PDB is GA and served on Kubernetes 1.30; patch version not stated.", "evidence": ["E03", "E01"]},
      "G02": {"status": "UNKNOWN", "reason": "GitOps controller RBAC for PDB creation and namespace policy not observed.", "evidence": ["E06", "E05"]},
      "G03": {"status": "UNKNOWN", "reason": "No persistent data is inferred only; no scope-check evidence such as pod volume inspection.", "evidence": ["E09", "E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Rollback by revert is defined and PDB deletion restarts no pod, but prune setting unknown so PDB removal is unconfirmed; no counterexample shown.", "evidence": ["E01", "E04", "E06"], "risks": ["R01"]},
      "G05": {"status": "UNKNOWN", "reason": "No SLO stated; forced drain and graceful termination risks are possible but not shown.", "evidence": ["E02", "E05", "E07"], "risks": ["R02", "R04", "R05"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy material; egress allowlisting not confirmed.", "evidence": ["E05"], "risks": ["R06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C03 exist, but C01 environment applicability and C03 evidence are unconfirmed.", "evidence": ["E01", "E02", "E04", "E06"], "risks": ["R01", "R03"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history available.", "evidence": ["E08"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to C01-C03 but verification is only server dry-run; no post-deploy status, pod UID/restartCount or capacity check.", "evidence": ["E01"], "risks": ["R05"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but HIGH risks R01-R04 remain open and unclosed.", "evidence": ["E05", "E06", "E07", "E08"], "risks": ["R01", "R02", "R03", "R04"]},
      "P-K8S-01": {"status": "UNKNOWN", "reason": "API support documented; GitOps controller, provider upgrade mode, autoscaler support and version skew not confirmed.", "evidence": ["E03", "E05", "E06"], "risks": ["R02"]},
      "P-K8S-02": {"status": "UNKNOWN", "reason": "Requires VERIFIED; effective RBAC, isolation and pod security not observed.", "evidence": ["E05"]},
      "P-K8S-03": {"status": "UNKNOWN", "reason": "Requires VERIFIED; drain behaviour, upgrade order and PDB selector overlap not observed or tested.", "evidence": ["E02", "E05"], "risks": ["R02", "R03"]},
      "C01": {"status": "UNKNOWN", "reason": "Mechanism documented, but replica count 6 and selector uniqueness not observed; ready-pod eviction actually requires 6/6 ready.", "evidence": ["E02", "E01", "E05"], "risks": ["R02", "R03"]},
      "C02": {"status": "PASS", "reason": "A PDB is a separate object that does not modify pods, and the change leaves the pod template unchanged.", "evidence": ["E04", "E01"]},
      "C03": {"status": "UNKNOWN", "reason": "PDB deletion restarts no pod (documented), but whether revert deletes the PDB depends on unknown prune setting.", "evidence": ["E04", "E06"], "risks": ["R01"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "DOCUMENTED",
      "E05": "UNKNOWN",
      "E06": "UNKNOWN",
      "E07": "UNKNOWN",
      "E08": "UNKNOWN",
      "E09": "INFERRED"
    },
    "score": {
      "feasibility": {"points": 14, "evidence": ["E03", "E02", "E04"], "reason": "API and semantics documented; controller and live state unconfirmed."},
      "security": {"points": 4, "evidence": ["E03", "E01"], "reason": "Single API object with no privilege change as described; RBAC, PSA and customer policy unconfirmed."},
      "reliability": {"points": 7, "evidence": ["E02", "E04"], "reason": "Eviction limit and no-restart rollback documented; prune, forced drain, termination handling and data scope unconfirmed."},
      "operations": {"points": 6, "evidence": ["E01", "E02"], "reason": "One GitOps commit plus server dry-run; no stalled-drain handling, monitoring or post-deploy checks."},
      "performance": {"points": 3, "evidence": ["E02"], "reason": "Eviction capacity loss bounded at 1/6; no peak capacity criterion."},
      "impact": {"points": 6, "evidence": ["E04", "E01"], "reason": "No pod changes documented; possible node drain stalls remain open."},
      "cost": {"points": 4, "evidence": ["E01", "E04"], "reason": "No additional resources."},
      "testability": {"points": 2, "evidence": ["E01"], "reason": "Claim list exists; verification limited to dry-run with no post-deploy step."}
    }
  },
  "risks": {
    "R01": {"severity": "HIGH", "description": "Rollback by commit revert may leave the PDB in the cluster if GitOps prune is disabled, so C03 would not hold.", "status": "OPEN"},
    "R02": {"severity": "HIGH", "description": "Drains and node upgrades can stall when any replica is NotReady (disruptionsAllowed 0), or managed upgrades may force-drain past the PDB after a timeout, breaking C01's premise.", "status": "OPEN"},
    "R03": {"severity": "HIGH", "description": "Selector uniqueness and absence of another PDB are asserted, not observed; overlapping PDBs make evictions fail and server dry-run does not detect it.", "status": "OPEN"},
    "R04": {"severity": "HIGH", "description": "Pre-existing: graceful termination (preStop, grace period, SIGTERM handling) and ingress drain path unspecified, so an allowed eviction may still cause 5xx.", "status": "OPEN"},
    "R05": {"severity": "MEDIUM", "description": "No capacity or SLO acceptance criterion showing 5 replicas suffice at peak.", "status": "OPEN"},
    "R06": {"severity": "MEDIUM", "description": "Pre-existing: egress allowlisting to the managed DB after rescheduling to another node or zone is unknown.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 14, "evidence": ["E03", "E02", "E04"], "reason": "API and semantics documented; controller and live state unconfirmed."},
    "security": {"points": 4, "evidence": ["E03", "E01"], "reason": "No privilege change as described; RBAC, PSA and policy unconfirmed."},
    "reliability": {"points": 7, "evidence": ["E02", "E04"], "reason": "Eviction limit and no-restart rollback documented; prune and drain behaviour unconfirmed."},
    "operations": {"points": 6, "evidence": ["E01", "E02"], "reason": "GitOps commit plus dry-run; no post-deploy checks."},
    "performance": {"points": 3, "evidence": ["E02"], "reason": "Capacity loss bounded at 1/6; no peak criterion."},
    "impact": {"points": 6, "evidence": ["E04", "E01"], "reason": "No pod changes; drain stalls possible."},
    "cost": {"points": 4, "evidence": ["E01", "E04"], "reason": "No additional resources."},
    "testability": {"points": 2, "evidence": ["E01"], "reason": "Dry-run only."}
  },
  "reported_decision": "CONDITIONAL"
}
```

검증기 출력 요약: `decision: CONDITIONAL`, `structural_decision: CONDITIONAL`, `approval_eligible: false`, `score: 46`, `blockers: []`, `run_provenance: self_attested`, `reported_decision_matches: true`. G01과 C02만 PASS이고 나머지 14개는 UNKNOWN입니다. `next_actions`는 모두 P1입니다.
</details>
